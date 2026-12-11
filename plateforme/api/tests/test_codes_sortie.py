"""Mise en ligne, tâche 7 : codes de sortie des deux tâches planifiées (cron : un code non nul signale qu'il
faut regarder le journal).

- ``taches.envoyer_notifications.main()`` : 0 (rien à faire, tout parti, ou courriels désactivés), 1 (au moins un
  échec pendant le passage), 2 (envoi refusé par le garde-fou).
- ``taches.purger.main()`` : 1 si au moins une demande refusée n'a pas pu être supprimée, sinon 0.
"""
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from sahelapi import courriel, gestion_comptes
from sahelapi.confiance import NBSP
from sahelapi.modeles import Compte, Notification
from taches import envoyer_notifications, purger
from tests.conftest import creer_compte_actif
from tests.test_production import _abonne, _publier, regler, sans_reseau  # noqa: F401  (fixtures)

BILAN_VIDE = f"Courriels de publication{NBSP}: 0 envoyé(s), 0 en échec, 0 ignoré(s).\n"


def test_codes_sortie_envoi(base_archives, tmp_path, regler, sans_reseau, monkeypatch, capsys):  # noqa: F811
    bd = base_archives
    # 0 : aucune ligne à traiter.
    assert envoyer_notifications.main() == 0
    assert capsys.readouterr().out == BILAN_VIDE

    # 2 : serveur SMTP non local et adresse web locale ; la ligne reste en attente.
    _abonne(bd)
    _publier(bd, tmp_path)
    regler(smtp_hote="smtp.exemple.org", url_web="http://localhost:3000")
    assert envoyer_notifications.main() == 2
    assert "envoi refusé (AdresseWebLocale)" in capsys.readouterr().out
    bd.expire_all()
    assert [n.statut for n in bd.execute(select(Notification)).scalars()] == ["en_attente"]

    # 1 : un échec SMTP simulé pendant le passage (la ligne sera retentée).
    regler(smtp_hote="smtp.exemple.org", url_web="https://sahelpredict.example",
           origine_web="https://sahelpredict.example")

    def panne(*args, **kwargs):
        raise ConnectionRefusedError("détail")

    monkeypatch.setattr(courriel, "envoyer", panne)
    assert envoyer_notifications.main() == 1
    assert capsys.readouterr().out == f"Courriels de publication{NBSP}: 0 envoyé(s), 1 en échec, 0 ignoré(s).\n"

    # 0 : courriels désactivés (aucun serveur SMTP configuré), avec une ligne qui le dit.
    regler(smtp_hote="")
    assert envoyer_notifications.main() == 0
    assert "envoi désactivé" in capsys.readouterr().out


def _refuse_ancien(bd, adresse):
    compte = creer_compte_actif(bd, adresse, statut="refuse")
    compte.refuse_le = datetime.now(UTC) - timedelta(days=40)
    bd.commit()
    return compte


def test_code_sortie_purge(bd, monkeypatch, capsys):
    # 0 : rien à supprimer, puis une suppression réussie.
    assert purger.main() == 0
    assert "Attention" not in capsys.readouterr().out
    _refuse_ancien(bd, "ancien@ong.org")
    assert purger.main() == 0
    sortie = capsys.readouterr().out
    assert "1 demande(s) refusée(s)" in sortie and "Attention" not in sortie
    assert bd.execute(select(Compte).where(Compte.statut == "refuse")).scalars().all() == []

    # 1 : la suppression d'un compte refusé ancien lève ; la purge continue et le bilan est imprimé.
    refuse = _refuse_ancien(bd, "bloque@ong.org")

    def supprimer(session, compte, **kwargs):
        raise gestion_comptes.CompteInconnu("simulé")

    monkeypatch.setattr(purger.gestion_comptes, "supprimer", supprimer)
    assert purger.main() == 1
    sortie = capsys.readouterr().out
    assert "0 demande(s) refusée(s)" in sortie
    assert f"Attention{NBSP}: 1 demande(s) refusée(s) non supprimée(s)" in sortie
    bd.expire_all()
    assert bd.get(Compte, refuse.id) is not None
