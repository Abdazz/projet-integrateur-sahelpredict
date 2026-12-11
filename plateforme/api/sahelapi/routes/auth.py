"""Connexion, déconnexions, demande d'accès et réinitialisation du mot de passe."""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from .. import courriel as courriels
from .. import securite
from ..confiance import NBSP
from ..config import reglages
from ..db import session
from ..modeles import Compte, JetonReinitialisation, SessionCompte
from ..schemas import (
    CompteSortie, ConnexionEntree, DemandeAccesEntree, MessageSortie, OubliEntree,
    ReinitialisationEntree,
)

routeur = APIRouter(prefix="/auth")

_ERREUR_IDENTIFIANTS = "Courriel ou mot de passe incorrect."


def _poser_cookie(reponse: Response, jeton: str) -> None:
    reglages_ = reglages()
    reponse.set_cookie(
        securite.NOM_COOKIE, jeton, max_age=reglages_.duree_session_heures * 3600,
        httponly=True, samesite="lax", secure=reglages_.cookie_securise, path="/",
    )


def _effacer_cookie(reponse: Response) -> None:
    reponse.delete_cookie(
        securite.NOM_COOKIE, path="/", httponly=True, samesite="lax",
        secure=reglages().cookie_securise,
    )


def _courriel_journalisable(courriel: str) -> str:
    """Courriel à conserver dans le journal : seulement s'il en a la forme (un seul « @ », sans
    espace, 254 caractères au plus) ; sinon le champ a pu recevoir un mot de passe saisi par erreur."""
    if courriel.count("@") == 1 and not any(c.isspace() for c in courriel) and len(courriel) <= 254:
        return courriel
    return "(invalide)"


def _echec_connexion(bd: Session, compte: Compte | None, courriel: str, motif: str, ip: str) -> None:
    """Journalise et valide un échec de connexion (jamais le mot de passe saisi).

    Choix d'équipe (fail-closed) : l'entrée est validée avant la réponse d'erreur ; pas de point de
    sauvegarde. Si l'insertion au journal échoue, la requête échoue (500) plutôt que de laisser
    passer un événement sans trace. Il en va de même pour la connexion réussie, dont l'entrée est
    validée atomiquement avec la session ouverte.
    """
    audit.journaliser(
        bd, "connexion_echouee", acteur_id=compte.id if compte else None,
        details={"courriel": _courriel_journalisable(courriel), "motif": motif}, ip=ip,
    )
    bd.commit()


@routeur.post("/connexion", response_model=CompteSortie)
def connexion(
    entree: ConnexionEntree, reponse: Response, bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> Compte:
    courriel = securite.normaliser_courriel(entree.courriel)
    # La tentative est enregistrée (échec) et validée AVANT le calcul Argon2 : voir securite.limiter.
    tentative_id = securite.limiter(bd, "connexion", ip, courriel)

    compte = bd.execute(select(Compte).where(Compte.courriel == courriel)).scalar_one_or_none()
    if compte is None:
        securite.verifier_factice(entree.mot_de_passe)
        ok = False
    else:
        ok = securite.verifier(compte.hash_mdp, entree.mot_de_passe)
    if not ok:
        _echec_connexion(bd, compte, courriel, "identifiants", ip)
        raise HTTPException(401, _ERREUR_IDENTIFIANTS)
    # Mot de passe correct : ce n'est pas un échec de devinette (même si le compte est inactif).
    securite.marquer_reussie(bd, tentative_id)

    if compte.statut == "en_attente":
        _echec_connexion(bd, compte, courriel, "en_attente", ip)
        raise HTTPException(403, "Votre demande d'accès est en cours d'examen.")
    if compte.statut != "actif":
        _echec_connexion(bd, compte, courriel, "inactif", ip)
        raise HTTPException(403, "Ce compte n'est pas actif.")

    # Fail-closed : si cette insertion échoue, la connexion échoue (pas de session sans trace).
    audit.journaliser(bd, "connexion_reussie", acteur_id=compte.id, details={}, ip=ip)
    jeton = securite.ouvrir_session(bd, compte)  # valide la transaction, entrée de journal comprise
    _poser_cookie(reponse, jeton)
    return compte


@routeur.post("/deconnexion", status_code=204)
def deconnexion(request: Request, bd: Session = Depends(session)) -> Response:
    jeton = request.cookies.get(securite.NOM_COOKIE)
    if jeton:
        bd.execute(
            delete(SessionCompte).where(
                SessionCompte.empreinte_jeton == securite.empreinte(jeton)
            )
        )
        bd.commit()
    reponse = Response(status_code=204)
    _effacer_cookie(reponse)
    return reponse


@routeur.post("/deconnexion-partout", status_code=204)
def deconnexion_partout(
    compte: Compte = Depends(securite.compte_courant), bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> Response:
    securite.fermer_sessions(bd, compte.id)
    audit.journaliser(bd, "deconnexion_partout", acteur_id=compte.id, ip=ip)
    bd.commit()
    reponse = Response(status_code=204)
    _effacer_cookie(reponse)
    return reponse


MESSAGE_DEMANDE = "Votre demande a été enregistrée. Vous recevrez un courriel après son examen."
MESSAGE_DEMANDE_FERMEE = (
    f"Les demandes d'accès en ligne sont fermées pour le moment{NBSP}: la plateforme est ouverte sur "
    "invitation de l'équipe SahelPredict. Pour toute question, contactez la personne qui vous a "
    "communiqué cette adresse."
)
MESSAGE_COURRIELS_DESACTIVES = (
    f"L'envoi de courriels n'est pas encore en service{NBSP}: pour recevoir un lien de réinitialisation, "
    "contactez l'administrateur de la plateforme."
)
MESSAGE_OUBLI = (
    "Si un compte actif correspond à cette adresse, un courriel contenant un lien "
    "de réinitialisation vient d'être envoyé."
)
DUREE_JETON_REINITIALISATION = timedelta(hours=1)


def _demande_ouverte() -> None:
    """Refuse la demande d'accès quand elle est fermée (``SAHELPREDICT_DEMANDE_ACCES_OUVERTE=false``).

    Dépendance de la route : elle est résolue avant la validation du corps, la limitation des tentatives
    et toute écriture ; un formulaire fermé ne laisse donc aucune trace en base."""
    if not reglages().demande_acces_ouverte:
        raise HTTPException(403, MESSAGE_DEMANDE_FERMEE)


@routeur.post("/demande-acces", status_code=202, response_model=MessageSortie,
              dependencies=[Depends(_demande_ouverte)])
def demande_acces(
    entree: DemandeAccesEntree, bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> dict:
    """Crée un compte « en attente ». La réponse est identique si le courriel existe déjà."""
    adresse = securite.normaliser_courriel(entree.courriel)
    securite.limiter(bd, "demande_acces", ip, adresse)
    # Le demandeur ne choisit aucun mot de passe (il prouvera qu'il possède la boîte en suivant le
    # lien reçu à la validation). Empreinte aléatoire inutilisable, calculée dans tous les cas :
    # le temps de réponse ne révèle pas l'existence du courriel.
    hash_mdp = securite.hacher(secrets.token_urlsafe(32))
    if bd.execute(select(Compte.id).where(Compte.courriel == adresse)).first() is None:
        nouveau = Compte(
            courriel=adresse, nom=entree.nom, organisation=entree.organisation,
            fonction=entree.fonction, motif=entree.motif, hash_mdp=hash_mdp,
            role="utilisateur", statut="en_attente",
        )
        bd.add(nouveau)
        try:
            bd.flush()
            audit.journaliser(bd, "demande_acces", cible=f"compte:{nouveau.id}", details={}, ip=ip)
            bd.commit()
        except IntegrityError:  # demande simultanée pour le même courriel : même réponse
            bd.rollback()
    return {"message": MESSAGE_DEMANDE}


def _courriel_reinitialisation(destinataire: str, jeton: str) -> None:
    lien = f"{reglages().url_web}/reinitialiser?jeton={jeton}"
    courriels.envoyer_sans_erreur(
        destinataire, "Réinitialisation de votre mot de passe SahelPredict",
        "Bonjour,\n\nUne réinitialisation du mot de passe de votre compte SahelPredict a été "
        f"demandée. Ouvrez ce lien dans l'heure qui suit{NBSP}:\n\n{lien}\n\n"
        f"Si vous n'êtes pas à l'origine de cette demande, ignorez ce message{NBSP}: "
        "votre mot de passe reste inchangé.\n\nL'équipe SahelPredict\n",
    )


@routeur.post("/mot-de-passe-oublie", status_code=202, response_model=MessageSortie)
def mot_de_passe_oublie(
    entree: OubliEntree, taches: BackgroundTasks, bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> dict:
    """Envoie un lien à usage unique si le compte est actif ; la réponse ne dépend pas du compte.

    L'envoi se fait après la réponse et ses erreurs sont absorbées : ni le contenu ni le délai
    de la réponse ne distinguent un courriel connu d'un courriel inconnu.

    Courriels désactivés : aucun jeton n'est créé ni supprimé (même réponse). Le lien qu'un
    administrateur vient de remettre (``python -m taches.comptes lien``) reste donc valable.
    """
    adresse = securite.normaliser_courriel(entree.courriel)
    securite.limiter(bd, "mot_de_passe_oublie", ip, adresse)
    compte = bd.execute(
        select(Compte).where(Compte.courriel == adresse, Compte.statut == "actif")
    ).scalar_one_or_none()
    if compte is not None and reglages().courriels_actifs:
        # un nouveau lien invalide les précédents
        jeton = securite.creer_jeton_reinitialisation(bd, compte.id, DUREE_JETON_REINITIALISATION)
        bd.commit()
        taches.add_task(_courriel_reinitialisation, compte.courriel, jeton)
    return {"message": MESSAGE_OUBLI}


@routeur.post("/reinitialiser", status_code=204)
def reinitialiser(
    entree: ReinitialisationEntree, bd: Session = Depends(session),
    ip: str = Depends(securite.adresse_ip),
) -> Response:
    """Change le mot de passe avec un jeton à usage unique et ferme toutes les sessions du compte."""
    # Consommation atomique : un seul de deux envois simultanés du même jeton peut réussir.
    compte_id = bd.execute(
        update(JetonReinitialisation)
        .where(
            JetonReinitialisation.empreinte == securite.empreinte(entree.jeton),
            JetonReinitialisation.utilise_le.is_(None),
            JetonReinitialisation.expire_le > datetime.now(timezone.utc),
        )
        .values(utilise_le=datetime.now(timezone.utc))
        .returning(JetonReinitialisation.compte_id)
    ).scalar_one_or_none()
    compte = bd.get(Compte, compte_id) if compte_id is not None else None
    if compte is None or compte.statut != "actif":
        bd.rollback()
        raise HTTPException(400, "Lien invalide ou expiré.")
    compte.hash_mdp = securite.hacher(entree.mot_de_passe)
    securite.fermer_sessions(bd, compte.id)
    securite.supprimer_jetons_inutilises(bd, compte.id)  # les autres liens en attente
    audit.journaliser(bd, "mot_de_passe_reinitialise", acteur_id=compte.id, ip=ip)
    bd.commit()
    return Response(status_code=204)
