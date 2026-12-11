"""Tests de la publication calculée et de la calibration de la référence."""
import pytest

import predire
from sahelapi.modeles import Prevision
from taches import calibrer_reference, charger_donnees, publier


def test_publier_reprend_predire(bd):
    charger_donnees.charger(bd)
    pid = publier.publier(bd, "2026-10")
    attendu = predire.tableau(h=3, mois_origine="2026-10")
    lignes = bd.query(Prevision).filter_by(publication_id=pid, horizon=3).all()
    assert len(lignes) == len(attendu)
    ligne = next(
        x for x in lignes
        if (x.market_id, x.cereale) == (int(attendu.market_id[0]), attendu.cereale[0])
    )
    assert ligne.prevision == pytest.approx(float(attendu.prevision[0]))
    assert bd.query(Prevision).filter_by(publication_id=pid, horizon=4).count() > 0


def test_publier_refuse_origine_future(bd):
    with pytest.raises(predire.EntreeInvalide):
        publier.publier(bd, "2099-01")


def test_calibration():
    c = calibrer_reference.calibrer()
    for h in ("h3", "h4"):
        assert -0.05 <= c[h]["seuil"] <= 0.30
        for cer in ("mil", "sorgho", "mais"):
            q10, q90 = c[h]["quantiles"][cer]
            assert q10 < 0 < q90
    assert calibrer_reference.lire()["h3"]["seuil"] == c["h3"]["seuil"]  # fichier versionné à jour


def test_commit_repli_variable_environnement(monkeypatch, tmp_path):
    def sans_git(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(publier.subprocess, "run", sans_git)
    monkeypatch.setenv("SAHELPREDICT_COMMIT", "abc1234")
    assert publier._commit(tmp_path) == "abc1234"
    monkeypatch.setenv("SAHELPREDICT_COMMIT", "inconnu")
    assert publier._commit(tmp_path) is None
    monkeypatch.delenv("SAHELPREDICT_COMMIT")
    assert publier._commit(tmp_path) is None
