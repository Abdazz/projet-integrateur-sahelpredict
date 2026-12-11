"""Tests des tâches de chargement des prix et d'import des prévisions archivées."""
import pandas as pd
import pytest

from sahelapi.config import reglages
from sahelapi.modeles import Prevision, Prix, Publication
from taches import charger_donnees, importer_archives


def nombre_de_lignes(chemin: str) -> int:
    """Lignes de données d'un CSV du dépôt (hors en-tête)."""
    return len(pd.read_csv(reglages().racine_depot / chemin))


def test_charger(bd):
    n = charger_donnees.charger(bd)
    assert n["marches"] == 40
    assert n["prix"] == nombre_de_lignes("data/processed/prix_cereales_mensuels.csv")
    assert charger_donnees.charger(bd) == n  # idempotent, aucune ligne en double
    assert bd.query(Prix).count() == n["prix"]
    assert bd.query(Prix).filter(Prix.prix_brut.is_(None)).count() > 0  # mois sans relevé


def test_charger_conserve_charge_le_si_inchange(bd):
    charger_donnees.charger(bd)
    avant = {(p.market_id, p.cereale, p.mois): p.charge_le for p in bd.query(Prix).order_by(Prix.market_id, Prix.cereale, Prix.mois).limit(50)}
    bd.expire_all()
    charger_donnees.charger(bd)
    for p in bd.query(Prix).order_by(Prix.market_id, Prix.cereale, Prix.mois).limit(50):
        assert p.charge_le == avant[(p.market_id, p.cereale, p.mois)]


def test_importer_archives(bd):
    charger_donnees.charger(bd)
    importer_archives.importer(bd)
    pubs = bd.query(Publication).all()
    assert sorted((p.methode, p.mois_origine) for p in pubs) == sorted(
        [(m, o) for m in ("modele", "naive") for o in ("2026-08", "2026-09", "2026-10")])
    assert all(p.source == "archive" for p in pubs)
    assert all(p.publiee_le.hour == 12 and p.publiee_le.tzinfo is not None for p in pubs)
    assert bd.query(Prevision).join(Publication).filter(Publication.methode == "modele").count() == 351
    # Namouno (CBM), sorgho, origine 2026-08 est absent de l'archive : 359 et non 360.
    assert bd.query(Prevision).join(Publication).filter(Publication.methode == "naive").count() == 359
    assert importer_archives.importer(bd) == []  # idempotent


def _naive(**surcharges) -> pd.DataFrame:
    ligne = {
        "date_enregistrement": "2026-11-24", "marche": "Banfora", "region": "CASCADES",
        "cereale": "Millet", "mois_origine": "2026-08", "prix_origine": 269,
        "mois_cible": "2026-11", "horizon_mois": 3, "prevision_naive": 269,
        "prevision_naive_saisonniere": 260.9,
    }
    ligne.update(surcharges)
    return pd.DataFrame([ligne])


IDS = {"banfora": 129, "ouagadougou (sankaryare)": 139}


def test_marche_inconnu_leve_valueerror():
    with pytest.raises(ValueError, match="Atlantis"):
        importer_archives.lignes_naive(_naive(marche="Atlantis"), IDS)


def test_cereale_inconnue_leve_valueerror():
    with pytest.raises(ValueError, match="Quinoa"):
        importer_archives.lignes_naive(_naive(cereale="Quinoa"), IDS)


def test_alias_ouagadougo():
    lignes = importer_archives.lignes_naive(_naive(marche="Ouagadougo (Sankaryare)"), IDS)
    assert lignes[0]["market_id"] == 139 and lignes[0]["cereale"] == "mil"


def test_rechargement_ne_modifie_aucun_prix_existant(bd):
    """Tâche 7 (décision du coordinateur) : le rechargement de data/processed est en insertion seule. Un prix
    déjà en base qui diverge de la source (par exemple chargé par une publication mensuelle) est conservé
    tel quel, avec son ``charge_le`` ; seule la publication contrôlée (``fusionner_prix``) modifie un prix."""
    charger_donnees.charger(bd)
    ordre = (Prix.market_id, Prix.cereale, Prix.mois)
    cible = bd.query(Prix).filter(Prix.prix.is_not(None)).order_by(*ordre).first()
    cle = (cible.market_id, cible.cereale, cible.mois)
    avant = {(p.market_id, p.cereale, p.mois): p.charge_le for p in bd.query(Prix)}
    prix_source = cible.prix
    cible.prix = prix_source + 100  # la base diverge de la source : le rechargement ne la touche pas
    bd.commit()
    bd.expire_all()
    charger_donnees.charger(bd)
    bd.expire_all()
    change = [(p.market_id, p.cereale, p.mois) for p in bd.query(Prix)
              if p.charge_le != avant[(p.market_id, p.cereale, p.mois)]]
    assert change == []
    assert bd.get(Prix, cle).prix == prix_source + 100


def _supprimer_mois(bd, mois):
    bd.query(Prix).filter(Prix.mois == mois).delete()
    bd.commit()


def test_rechargement_sans_publication_du_lot2_insere_tout(bd):
    """Sans publication préparée (liée à un travail), le rechargement complète la base (amorçage)."""
    charger_donnees.charger(bd)
    n = bd.query(Prix).filter_by(mois="2026-10").count()
    _supprimer_mois(bd, "2026-10")
    bd.add(Publication(statut="publiee", source="calcul", methode="modele", mois_origine="2026-09"))
    bd.commit()  # publication sans travail (amorçage par taches.publier) : aucune restriction
    charger_donnees.charger(bd)
    assert bd.query(Prix).filter_by(mois="2026-10").count() == n


def test_rechargement_apres_publication_du_lot2_ignore_les_mois_non_publies(bd):
    """Dès qu'une publication préparée (liée à un travail) est publiée, le rechargement de data/processed
    n'insère aucun mois postérieur au dernier mois publié : ces prix n'arrivent que par « Publier »."""
    from sahelapi.modeles import Travail

    charger_donnees.charger(bd)
    total = bd.query(Prix).count()
    n = bd.query(Prix).filter_by(mois="2026-10").count()
    _supprimer_mois(bd, "2026-10")
    pub = Publication(statut="publiee", source="calcul", methode="modele", mois_origine="2026-09")
    bd.add(pub)
    bd.flush()
    bd.add(Travail(type="preparation_publication", statut="termine", source="fichier", etapes=[],
                   publication_id=pub.id))
    bd.commit()
    r = charger_donnees.charger(bd)
    assert bd.query(Prix).filter_by(mois="2026-10").count() == 0
    assert bd.query(Prix).count() == total - n
    assert r["prix"] == total - n  # lignes traitées : les mois non publiés sont écartés
