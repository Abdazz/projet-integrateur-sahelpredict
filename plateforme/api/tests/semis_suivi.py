"""Semis de mois de suivi partagé par les tests (suivi, surveillance)."""
from datetime import datetime, timezone

from sahelapi.modeles import Marche, Prevision, Prix, Publication

UTC = timezone.utc
PUBLIEE = datetime(2026, 12, 3, tzinfo=UTC)
ARRIVEE = datetime(2027, 1, 10, tzinfo=UTC)
# (marché, céréale, dernier prix, prévision, basse, haute, alerte, naïve corrigée, réalisé)
LIGNES = [
    (1, "mil", 200, 210, 190, 230, False, 205, 220),
    (1, "sorgho", 100, 130, 110, 150, True, 105, 125),
    (2, "mil", 100, 105, 95, 115, False, 100, 130),
    (2, "mais", 150, 170, 150, 190, True, 160, 150),
]


def semer_suivi(bd, publiee_le=PUBLIEE, mois_cible="2026-11", statut="publiee", arrivee=ARRIVEE, horizon=3):
    """Deux marchés (1 « Centre », 2 « Nord »), une publication « modele » d'origine 2026-08 visant
    ``mois_cible`` à ``horizon`` et les prix de ce mois chargés à ``arrivee``."""
    for market_id, nom, region in ((1, "Marché A", "Centre"), (2, "Marché B", "Nord")):
        if bd.get(Marche, market_id) is None:
            bd.add(Marche(market_id=market_id, nom=nom, region=region, latitude=12.0, longitude=-1.0))
    publication = Publication(statut=statut, publiee_le=publiee_le if statut == "publiee" else None,
                              source="calcul", methode="modele", mois_origine="2026-08")
    bd.add(publication)
    bd.flush()
    for m, c, dernier, prev, bas, haut, alerte, naive_c, realise in LIGNES:
        bd.add(Prevision(publication_id=publication.id, market_id=m, cereale=c, horizon=horizon,
                         mois_cible=mois_cible, dernier_prix=dernier, prevision=prev, borne_basse=bas,
                         borne_haute=haut, alerte=alerte, naive_corrigee=naive_c, naive=dernier,
                         variation_prevue=prev / dernier - 1))
        bd.merge(Prix(market_id=m, cereale=c, mois=mois_cible, prix_brut=realise, prix=realise, charge_le=arrivee))
    bd.commit()
    return publication
