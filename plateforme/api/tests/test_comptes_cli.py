"""Tests de la gestion des comptes en ligne de commande."""
import pytest

from conftest import connecter, creer_compte_actif
from sahelapi.modeles import Compte, SessionCompte
from sahelapi.securite import verifier
from taches import comptes


def test_creer_compte_actif_et_admin(bd):
    c = comptes.creer(bd, " Admin@Ong.org ", "Ada", "ONG", "Cheffe", "mot-de-passe-12ch", admin=True)
    assert (c.courriel, c.role, c.statut) == ("admin@ong.org", "administrateur", "actif")
    assert c.hash_mdp != "mot-de-passe-12ch" and verifier(c.hash_mdp, "mot-de-passe-12ch")
    u = comptes.creer(bd, "u@ong.org", "U", "ONG", "Analyste", "mot-de-passe-12ch")
    assert u.role == "utilisateur"


def test_creer_mot_de_passe_trop_court(bd):
    with pytest.raises(comptes.ErreurCompte, match="12 caractères"):
        comptes.creer(bd, "u@ong.org", "U", "ONG", "A", "court")
    assert bd.query(Compte).count() == 0


def test_creer_doublon(bd):
    comptes.creer(bd, "u@ong.org", "U", "ONG", "A", "mot-de-passe-12ch")
    with pytest.raises(comptes.ErreurCompte, match="existe déjà"):
        comptes.creer(bd, "U@ONG.org", "U", "ONG", "A", "mot-de-passe-12ch")


def test_valider_refuser_lister(bd):
    creer_compte_actif(bd, "a@ong.org", statut="en_attente")
    creer_compte_actif(bd, "b@ong.org", statut="en_attente")
    creer_compte_actif(bd, "c@ong.org")
    assert {c.courriel for c in comptes.lister(bd, "en_attente")} == {"a@ong.org", "b@ong.org"}
    assert len(comptes.lister(bd)) == 3
    a = comptes.valider(bd, " A@ong.org")
    assert a.statut == "actif" and a.valide_le is not None
    assert comptes.refuser(bd, "b@ong.org").statut == "refuse"
    with pytest.raises(comptes.ErreurCompte, match="en attente"):
        comptes.valider(bd, "c@ong.org")
    with pytest.raises(comptes.ErreurCompte, match="Aucun compte"):
        comptes.valider(bd, "absent@ong.org")


def test_desactivation_ferme_les_sessions(client, bd):
    creer_compte_actif(bd, "ana@ong.org")
    connecter(client, "ana@ong.org")
    assert client.get("/api/v1/moi").status_code == 200
    comptes.desactiver(bd, "ana@ong.org")
    assert client.get("/api/v1/moi").status_code == 401
    assert bd.query(SessionCompte).count() == 0
    assert connecter(client, "ana@ong.org").status_code == 403


def test_cli_creer_puis_lister(bd, capsys):
    assert comptes.main(["creer", "x@ong.org", "--nom", "X", "--organisation", "O",
                         "--fonction", "F", "--mot-de-passe", "mot-de-passe-12ch", "--admin"]) == 0
    assert comptes.main(["lister"]) == 0
    sortie = capsys.readouterr().out
    assert "x@ong.org" in sortie and "administrateur" in sortie
    assert "mot-de-passe-12ch" not in sortie


def test_cli_mot_de_passe_court_code_non_nul(bd, capsys):
    code = comptes.main(["creer", "x@ong.org", "--nom", "X", "--organisation", "O",
                         "--fonction", "F", "--mot-de-passe", "court"])
    assert code == 1
    assert "12 caractères" in capsys.readouterr().err
    assert bd.query(Compte).count() == 0


def _fausse_saisie(monkeypatch, reponses):
    import getpass
    it = iter(reponses)
    monkeypatch.setattr(getpass, "getpass", lambda *a, **k: next(it))


ARGS = ["creer", "x@ong.org", "--nom", "X", "--organisation", "O", "--fonction", "F"]


def test_cli_creer_demande_le_mot_de_passe_deux_fois(bd, monkeypatch):
    _fausse_saisie(monkeypatch, ["mot-de-passe-12ch", "mot-de-passe-12ch"])
    assert comptes.main(ARGS) == 0
    assert verifier(bd.query(Compte).one().hash_mdp, "mot-de-passe-12ch")


def test_cli_creer_saisies_differentes_refusees(bd, monkeypatch, capsys):
    _fausse_saisie(monkeypatch, ["mot-de-passe-12ch", "autre-mot-de-passe"])
    assert comptes.main(ARGS) == 1
    assert "ne correspondent pas" in capsys.readouterr().err
    assert bd.query(Compte).count() == 0


def test_cli_creer_saisie_trop_courte_refusee(bd, monkeypatch, capsys):
    _fausse_saisie(monkeypatch, ["court", "court"])
    assert comptes.main(ARGS) == 1
    assert "12 caractères" in capsys.readouterr().err
