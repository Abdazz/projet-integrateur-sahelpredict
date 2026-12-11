"""Tests du bandeau de confiance."""
from datetime import datetime, timezone

import pytest

from sahelapi.confiance import avantages_mensuels, etat_depuis_avantages, etat_reunion
from sahelapi.modeles import Prevision, Prix, Publication
from taches import charger_donnees, importer_archives


@pytest.mark.parametrize("avantages, etat, surveillance", [
    ([], "suivi_insuffisant", False),
    ([1.0, 2.0], "suivi_insuffisant", False),
    ([-1.0, -2.0, -0.5], "modele", False),
    ([-1.0, -2.0, 0.5], "modele", True),
    ([0.2, 0.3, 0.1], "reference", False),
    ([0.2, 0.3, 0.1, -1.0, -1.0], "reference", False),
    ([0.2, 0.3, 0.1, -1.0, -1.0, -1.0], "modele", False),
    ([0.2, 0.0, 0.3, 0.1], "modele", True),  # un avantage nul interrompt la série
])
def test_machine_a_etats(avantages, etat, surveillance):
    e = etat_depuis_avantages(avantages)
    assert (e.etat, e.sous_surveillance) == (etat, surveillance)


def test_grandeur_et_messages():
    assert etat_depuis_avantages([0.2, 0.3, 0.1]).grandeur == "reference"
    assert "la plateforme affiche la référence" in etat_depuis_avantages([1, 1, 1]).message
    e = etat_depuis_avantages([1.0])
    assert e.grandeur == "modele" and e.message.startswith("Fiabilité récente en cours de mesure.")


def test_message_modele_avec_nombres_et_surveillance():
    e = etat_depuis_avantages([-1.0, -2.0, 0.5], [20.0, 21.0, 22.5], [21.0, 23.0, 22.0])
    assert e.message == (
        "Prévisions du modèle SahelPredict. Erreur moyenne sur les 3 derniers mois\u00a0: 21,2\u00a0FCFA/kg "
        "(référence\u00a0: 22,0). Modèle sous surveillance."
    )
    assert (e.erreur_modele_3m, e.erreur_reference_3m) == pytest.approx((21.1666667, 22.0))
    calme = etat_depuis_avantages([-1.0, -2.0, -0.5], [20.0, 21.0, 22.0], [21.0, 23.0, 22.5])
    assert calme.message == (
        "Prévisions du modèle SahelPredict. Erreur moyenne sur les 3 derniers mois\u00a0: 21,0\u00a0FCFA/kg "
        "(référence\u00a0: 22,2)."
    )


def test_etat_initial_avec_les_archives(bd):
    charger_donnees.charger(bd)
    importer_archives.importer(bd)
    e = etat_reunion(bd, horizon=3)
    assert e.etat == "suivi_insuffisant" and e.grandeur == "modele" and e.mois_de_suivi == 0


def test_horizon_trop_ancien(bd):
    for h in (5, 7, None):
        e = etat_reunion(bd, horizon=h)
        assert (e.etat, e.grandeur) == ("donnees_trop_anciennes", "aucune")
        assert e.message == (
            "Les derniers prix publiés datent de trop longtemps\u00a0: aucune prévision n'est affichée."
        )


def _prix_de_novembre(bd, charge_le):
    """Insère deux prix réalisés de 2026-11 pour des couples ayant une prévision archivée du modèle."""
    pub = bd.query(Publication).filter_by(methode="modele", mois_origine="2026-08").one()
    prevs = bd.query(Prevision).filter_by(
        publication_id=pub.id, horizon=3, mois_cible="2026-11").limit(2).all()
    bd.query(Prix).filter_by(mois="2026-11").delete()
    for p, ecart in zip(prevs, (10.0, 20.0)):
        bd.add(Prix(market_id=p.market_id, cereale=p.cereale, mois="2026-11", prix_brut=p.prevision + ecart,
                    prix=p.prevision + ecart, charge_le=charge_le))
    bd.commit()
    return prevs, (10.0, 20.0)


def test_mois_de_suivi_compte_les_prix_arrives_apres(bd):
    charger_donnees.charger(bd)
    importer_archives.importer(bd)
    # Cas 1 : prix chargés après la publication du 03/12/2026 : un mois de suivi.
    prevs, ecarts = _prix_de_novembre(bd, datetime(2026, 12, 20, tzinfo=timezone.utc))
    mois = avantages_mensuels(bd)
    assert [m[0] for m in mois] == ["2026-11"]
    _, avantage, mae_m, mae_r = mois[0]
    assert mae_m == pytest.approx(sum(ecarts) / 2)
    attendu_r = sum(abs(p.naive_corrigee - (p.prevision + e)) for p, e in zip(prevs, ecarts)) / 2
    assert mae_r == pytest.approx(attendu_r) and avantage == pytest.approx(mae_m - mae_r)
    assert etat_reunion(bd, 3).mois_de_suivi == 1
    # Cas 2 : mêmes prix, mais chargés avant la publication : aucun mois de suivi.
    bd.query(Prix).filter_by(mois="2026-11").update(
        {"charge_le": datetime(2026, 12, 1, tzinfo=timezone.utc)})
    bd.commit()
    assert avantages_mensuels(bd) == []
    assert etat_reunion(bd, 3).mois_de_suivi == 0


def test_prix_nul_ignore(bd):
    charger_donnees.charger(bd)
    importer_archives.importer(bd)
    _prix_de_novembre(bd, datetime(2026, 12, 20, tzinfo=timezone.utc))
    bd.query(Prix).filter_by(mois="2026-11").update({"prix": None})
    bd.commit()
    assert avantages_mensuels(bd) == []
