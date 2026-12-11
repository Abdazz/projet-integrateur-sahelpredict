"""Serveur SMTP factice pour les tests d'envoi chiffré (aucun courriel ne quitte la machine).

``FauxSMTP`` écoute sur 127.0.0.1 (port choisi par le système), dans un fil ``socketserver`` :

- ``clair`` : SMTP en clair ; STARTTLS proposé seulement si ``starttls_annonce`` (chiffrement facultatif) ;
- ``starttls`` : STARTTLS proposé (si ``starttls_annonce``) et exigé : ``AUTH`` et ``MAIL`` reçoivent 530
  tant que la connexion n'est pas chiffrée ;
- ``tls`` : TLS implicite dès la connexion (port 465 en production).

Authentification ``AUTH PLAIN`` proposée sur une connexion chiffrée (ou en mode ``clair``) quand
``utilisateur`` est fourni. Chaque connexion est consignée dans ``connexions`` (``{"tls": bool, "auth":
utilisateur authentifié ou None}``) ; chaque message accepté est ajouté à ``messages`` (``EmailMessage``).
"""
from __future__ import annotations

import base64
import email
import email.policy
import shutil
import socketserver
import ssl
import subprocess
import threading
from email.message import EmailMessage
from pathlib import Path
from typing import Literal


def generer_certificat(dossier: Path) -> tuple[Path, Path]:
    """Certificat autosigné d'un jour pour localhost et 127.0.0.1 ; lève ``FileNotFoundError`` sans openssl."""
    if shutil.which("openssl") is None:
        raise FileNotFoundError("openssl")
    certificat, cle = dossier / "certificat.pem", dossier / "cle.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
         "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
         "-keyout", str(cle), "-out", str(certificat)],
        check=True, capture_output=True,
    )
    return certificat, cle


class _Serveur(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


class _Session(socketserver.BaseRequestHandler):
    """Une connexion SMTP (protocole réduit au nécessaire pour ``smtplib``)."""

    def setup(self):
        self.faux: FauxSMTP = self.server.faux
        self.etat = {"tls": False, "auth": None}
        with self.faux._verrou:
            self.faux.connexions.append(self.etat)
        self.sock = self.request
        self.sock.settimeout(10)

    def _ecrire(self, ligne: str) -> None:
        self.sock.sendall((ligne + "\r\n").encode("ascii"))

    def _lire(self) -> str | None:
        """Une ligne sans CRLF, ou None si le client a fermé la connexion."""
        ligne = self._lire_brute()
        return None if ligne is None else ligne.decode("utf-8", "replace")

    def _chiffrer(self) -> None:
        self.sock = self.faux._contexte.wrap_socket(self.sock, server_side=True)
        self.etat["tls"] = True

    def handle(self):
        try:
            if self.faux.mode == "tls":
                self._chiffrer()
            self._dialoguer()
        except (OSError, ssl.SSLError):
            return  # client parti (certificat refusé, délai) : rien à consigner de plus

    def _extensions(self) -> list[str]:
        ext = ["8BITMIME"]
        if self.faux.mode in ("clair", "starttls") and self.faux.starttls_annonce and not self.etat["tls"]:
            ext.append("STARTTLS")
        if self.faux.utilisateur is not None and (self.etat["tls"] or self.faux.mode == "clair"):
            ext.append("AUTH PLAIN")
        return ext

    def _chiffrement_exige(self) -> bool:
        return self.faux.mode == "starttls" and not self.etat["tls"]

    def _dialoguer(self) -> None:
        self._ecrire("220 localhost Faux SMTP")
        expediteur, destinataires = None, []
        while True:
            ligne = self._lire()
            if ligne is None:
                return
            commande, _, argument = ligne.partition(" ")
            commande = commande.upper()
            if commande in ("EHLO", "HELO"):
                ext = self._extensions() if commande == "EHLO" else []
                lignes = ["localhost", *ext]
                for i, texte in enumerate(lignes):
                    self._ecrire(f"250{'-' if i < len(lignes) - 1 else ' '}{texte}")
            elif commande == "STARTTLS":
                if self.etat["tls"] or not self.faux.starttls_annonce or self.faux.mode == "tls":
                    self._ecrire("502 STARTTLS indisponible")
                    continue
                self._ecrire("220 Pret pour TLS")
                self._chiffrer()
                expediteur, destinataires = None, []
            elif commande == "AUTH":
                if self._chiffrement_exige():
                    self._ecrire("530 STARTTLS exige d'abord")
                    continue
                self._authentifier(argument)
            elif commande == "MAIL":
                if self._chiffrement_exige():
                    self._ecrire("530 STARTTLS exige d'abord")
                    continue
                if self.faux.utilisateur is not None and self.etat["auth"] is None:
                    self._ecrire("530 Authentification exigee")
                    continue
                expediteur, destinataires = argument, []
                self._ecrire("250 OK")
            elif commande == "RCPT":
                if expediteur is None:
                    self._ecrire("503 MAIL d'abord")
                    continue
                destinataires.append(argument)
                self._ecrire("250 OK")
            elif commande == "DATA":
                if expediteur is None or not destinataires:
                    self._ecrire("503 MAIL et RCPT d'abord")
                    continue
                self._ecrire("354 Fin par <CRLF>.<CRLF>")
                corps = self._lire_donnees()
                if corps is None:
                    return
                message = email.message_from_bytes(corps, policy=email.policy.default)
                with self.faux._verrou:
                    self.faux.messages.append(message)
                expediteur, destinataires = None, []
                self._ecrire("250 Accepte")
            elif commande == "RSET":
                expediteur, destinataires = None, []
                self._ecrire("250 OK")
            elif commande == "NOOP":
                self._ecrire("250 OK")
            elif commande == "QUIT":
                self._ecrire("221 Au revoir")
                return
            else:
                self._ecrire("502 Commande inconnue")

    def _lire_donnees(self) -> bytes | None:
        lignes = []
        while True:
            ligne = self._lire_brute()
            if ligne is None:
                return None
            if ligne == b".":
                return b"\r\n".join(lignes) + b"\r\n"
            lignes.append(ligne[1:] if ligne.startswith(b".") else ligne)

    def _lire_brute(self) -> bytes | None:
        octets = bytearray()
        while not octets.endswith(b"\r\n"):
            morceau = self.sock.recv(1)
            if not morceau:
                return None
            octets += morceau
        return bytes(octets[:-2])

    def _authentifier(self, argument: str) -> None:
        mecanisme, _, initial = argument.partition(" ")
        if mecanisme.upper() != "PLAIN" or self.faux.utilisateur is None:
            self._ecrire("504 Mecanisme non pris en charge")
            return
        if not initial:
            self._ecrire("334 ")
            initial = self._lire() or ""
        try:
            _, utilisateur, mot_de_passe = base64.b64decode(initial).decode("utf-8").split("\0")
        except ValueError:
            self._ecrire("501 Reponse mal formee")
            return
        if (utilisateur, mot_de_passe) != (self.faux.utilisateur, self.faux.mot_de_passe):
            self._ecrire("535 Identifiants refuses")
            return
        self.etat["auth"] = utilisateur
        self._ecrire("235 Authentifie")


class FauxSMTP:
    """Serveur SMTP factice ; gestionnaire de contexte (démarrage et arrêt du fil d'écoute)."""

    def __init__(self, mode: Literal["clair", "starttls", "tls"], certificat: Path, cle: Path,
                 utilisateur: str | None = None, mot_de_passe: str | None = None,
                 starttls_annonce: bool = True):
        self.mode = mode
        self.utilisateur, self.mot_de_passe = utilisateur, mot_de_passe
        self.starttls_annonce = starttls_annonce
        self.messages: list[EmailMessage] = []
        self.connexions: list[dict] = []
        self._verrou = threading.Lock()
        self._contexte = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self._contexte.load_cert_chain(str(certificat), str(cle))
        self._serveur: _Serveur | None = None
        self._fil: threading.Thread | None = None
        self.port = 0

    def __enter__(self) -> "FauxSMTP":
        self._serveur = _Serveur(("127.0.0.1", 0), _Session)
        self._serveur.faux = self
        self.port = self._serveur.server_address[1]
        self._fil = threading.Thread(target=self._serveur.serve_forever, daemon=True)
        self._fil.start()
        return self

    def __exit__(self, *exc) -> bool:
        self._serveur.shutdown()
        self._serveur.server_close()
        self._fil.join(timeout=5)
        return False
