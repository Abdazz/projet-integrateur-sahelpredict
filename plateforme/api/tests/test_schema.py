"""Tests du schéma de la base : tables, unicités et contraintes de domaine."""
import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from sahelapi import db
from sahelapi.modeles import Compte, Marche, Prix, Selection

TABLES = {
    "comptes", "sessions", "jetons_reinitialisation", "tentatives",
    "marches", "prix", "publications", "previsions", "selections",
}


def _compte(courriel="a@exemple.org"):
    return Compte(
        courriel=courriel, nom="A", organisation="O", fonction="F",
        motif="M", hash_mdp="x", role="utilisateur", statut="actif",
    )


def test_tables_creees():
    noms = set(inspect(db.moteur()).get_table_names())
    assert TABLES <= noms


def test_courriel_unique(bd):
    bd.add(_compte())
    bd.commit()
    bd.add(_compte())
    with pytest.raises(IntegrityError):
        bd.commit()


def test_selection_unique(bd):
    c = _compte()
    bd.add_all([c, Marche(market_id=1, nom="Kaya", region="Centre-Nord",
                          latitude=13.0, longitude=-1.0)])
    bd.commit()
    for _ in range(2):
        bd.add(Selection(compte_id=c.id, mois_reunion="2026-12",
                         market_id=1, cereale="mil"))
    with pytest.raises(IntegrityError):
        bd.commit()


def test_cereale_controlee(bd):
    bd.add(Marche(market_id=1, nom="Kaya", region="Centre-Nord",
                  latitude=13.0, longitude=-1.0))
    bd.commit()
    bd.add(Prix(market_id=1, cereale="riz", mois="2026-09", prix_brut=200.0,
                fige=False, suspect=False, interpole=False))
    with pytest.raises(IntegrityError):
        bd.commit()
