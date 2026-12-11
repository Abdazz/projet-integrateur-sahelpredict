"""Télécharge les fichiers sources (HDX) dans data/raw et affiche leur empreinte SHA-256 :
prix du PAM (jalons J1 à J5), pluie CHIRPS par province et limites administratives (jalon J6).

Usage : python src/telecharger_donnees.py
Les fichiers de data/raw ne doivent jamais être modifiés à la main.

Limites administratives : le fichier publié sur HDX a changé après le jalon J6 (nouvelle ressource, propriété
adm2_pcode_old supprimée). Le script essaie la ressource actuelle ; si le téléchargement échoue ou si l'empreinte
de bfa_admin2.geojson diffère de celle du J6, il restitue la copie versionnée de data/reference/limites/.
"""
import datetime
import gzip
import hashlib
import io
import pathlib
import urllib.request
import zipfile

BASE = "https://data.humdata.org/dataset/bfd82e1f-0296-48a8-ac28-c11e028be5ed/resource"
FICHIERS = {
    "wfp_food_prices_bfa.csv": f"{BASE}/0eca67d6-e297-4f5e-9132-7dc42891b749/download/wfp_food_prices_bfa.csv",
    "wfp_markets_bfa.csv": f"{BASE}/1a7c613a-acf6-4c8d-a8ce-af5fdec82d13/download/wfp_markets_bfa.csv",
    # Jalon J6 : pluie par décade et par province (CHIRPS, Climate Hazards Center et PAM, CC BY)
    "pluie/bfa-rainfall-subnat-full.csv": "https://data.humdata.org/dataset/9bef48d0-a29f-4ce8-9b9d-e6ddaa5a7ad1/resource/"
                                          "3550ab16-5acf-460a-9853-f58e5b8ab12b/download/bfa-rainfall-subnat-full.csv",
}
# Limites des provinces (OCHA, COD-AB, CC BY-IGO), pour rattacher chaque marché à sa province (jalon J6).
# Ressource HDX actuelle (au 11/12/2026) ; celle du J6 (612520fc-1223-4dc2-bf60-a1e9a0e8c42c) renvoie 404.
URL_LIMITES = ("https://data.humdata.org/dataset/2940ed80-4b69-4b98-abaf-af79088852c5/resource/"
               "ba54ac5b-d7ec-442b-b4ba-93681605ba31/download/bfa_admin_boundaries.geojson.zip")
SHA256_LIMITES = "2987cb8bb6847d0d7a64a349d63e90c8112100e46d4844c6e36c6537a79c86f7"   # bfa_admin2.geojson du J6
RACINE = pathlib.Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "data" / "raw"
LIMITES = DOSSIER / "limites" / "bfa_admin2.geojson"
COPIE_LIMITES = RACINE / "data" / "reference" / "limites" / "bfa_admin2_cod-ab.geojson.gz"


def sha256(octets):
    return hashlib.sha256(octets).hexdigest()


def relatif(chemin):
    """Chemin affiché relativement à la racine du dépôt quand c'est possible."""
    try:
        return chemin.relative_to(RACINE)
    except ValueError:
        return chemin


def limites_administratives():
    """Écrit data/raw/limites/bfa_admin2.geojson avec l'empreinte du J6 ; renvoie True en cas de succès.

    Ne lève jamais d'exception : tout échec est signalé par un message clair."""
    try:
        with urllib.request.urlopen(URL_LIMITES, timeout=120) as r:
            archive = r.read()
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            contenu = z.read("bfa_admin2.geojson")
        if sha256(contenu) == SHA256_LIMITES:
            LIMITES.parent.mkdir(parents=True, exist_ok=True)
            LIMITES.write_bytes(contenu)   # une erreur d'écriture passe aussi par la copie versionnée
            print(f"limites/bfa_admin2.geojson : téléchargé depuis HDX, {len(contenu)} octets, "
                  f"sha256 {SHA256_LIMITES} (identique au J6)")
            return True
        print(f"limites : le fichier HDX actuel diffère de celui du J6 (sha256 {sha256(contenu)}) ; "
              "restitution de la copie versionnée.")
    except Exception as e:   # réseau, 404, archive illisible : on passe à la copie versionnée
        print(f"limites : téléchargement HDX impossible ({type(e).__name__} : {e}) ; restitution de la copie versionnée.")
    try:
        contenu = gzip.decompress(COPIE_LIMITES.read_bytes())
        if sha256(contenu) != SHA256_LIMITES:
            print(f"ÉCHEC limites : empreinte de la copie versionnée inattendue ({sha256(contenu)}) ; fichier non écrit. "
                  "Les étapes du J6 (src/amelioration.py, notebook 04) ne pourront pas s'exécuter.")
            return False
        LIMITES.parent.mkdir(parents=True, exist_ok=True)
        LIMITES.write_bytes(contenu)
    except Exception as e:
        print(f"ÉCHEC limites : copie versionnée inutilisable ({relatif(COPIE_LIMITES)} : {type(e).__name__} : {e}). "
              "Les étapes du J6 (src/amelioration.py, notebook 04) ne pourront pas s'exécuter.")
        return False
    print(f"limites/bfa_admin2.geojson : restitué depuis {relatif(COPIE_LIMITES)}, {len(contenu)} octets, "
          f"sha256 {SHA256_LIMITES} (vérifiée, identique au J6)")
    return True


def main():
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for nom, url in FICHIERS.items():
        cible = DOSSIER / nom
        with urllib.request.urlopen(url, timeout=120) as r:
            contenu = r.read()
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu)
        print(f"{nom} : {len(contenu)} octets, sha256 {sha256(contenu)}, "
              f"téléchargé le {datetime.date.today().isoformat()}")
    limites_administratives()


if __name__ == "__main__":
    main()
