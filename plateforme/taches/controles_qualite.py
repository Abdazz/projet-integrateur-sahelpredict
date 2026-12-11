"""Contrôles de qualité de la publication mensuelle (fonctions pures).

Les données entrent en paramètres : aucun accès à la base ni à ``predire``. Chaque contrôle renvoie un
``Controle`` de niveau ``ok``, ``attention`` (case de prise de connaissance avant de publier) ou
``bloquant`` (publication interdite). Voir ``docs/surveillance.md``.
"""
from dataclasses import asdict, dataclass, field
from datetime import date

import pandas as pd

from sahelapi import affichage
from sahelapi.confiance import NBSP
from sahelapi.libelles import CONTROLES
from taches.charger_donnees import _val, est_revision

NIVEAUX = ("ok", "attention", "bloquant")
ORDRE = ("nouveau_mois", "marches_retenus", "valeurs_figees", "sans_prix", "retard", "derive",
         "revisions", "selection_actuelle")
SEUIL_DERIVE = 10.0  # pourcentage de lignes de la nouvelle origine hors bornes
HORIZON_BLOQUE = 5   # h >= 5 : affichage bloqué (données trop anciennes)


@dataclass
class Controle:
    code: str
    libelle: str
    niveau: str
    message: str
    details: list[dict] = field(default_factory=list)
    valeur: float | None = None  # mesure chiffrée du contrôle (dérive : part de lignes en %), si elle existe


def _controle(code: str, niveau: str, message: str, details: list[dict] | None = None,
              valeur: float | None = None) -> Controle:
    assert niveau in NIVEAUX
    return Controle(code, CONTROLES[code], niveau, message, details or [], valeur)


def _noms(ids, noms: dict[int, str]) -> str:
    return ", ".join(sorted(noms.get(i, str(i)) for i in ids))


def _marche(prepare: pd.DataFrame) -> dict[int, str]:
    if "marche" not in prepare.columns:
        return {}
    return {int(k): str(v) for k, v in prepare.groupby("market_id")["marche"].first().items()}


def nouveau_mois(prepare: pd.DataFrame, dernier_publie: str | None) -> Controle:
    dernier = str(prepare["mois"].max())
    if dernier_publie is not None and dernier <= dernier_publie:
        return _controle("nouveau_mois", "bloquant",
                         f"Aucun mois plus récent que le dernier publié ({dernier_publie}){NBSP}: rien à publier.")
    return _controle("nouveau_mois", "ok", f"Données jusqu'à {dernier}, plus récentes que le dernier mois publié.")


def marches_retenus(presents: set[int], retenus: set[int], noms: dict[int, str]) -> Controle:
    absents = set(retenus) - set(presents)
    if absents:
        return _controle(
            "marches_retenus", "bloquant",
            f"{len(absents)} marché(s) retenu(s) absent(s) des données nettoyées{NBSP}: {_noms(absents, noms)}. "
            "Examen par l'équipe nécessaire.",
            [{"market_id": int(i), "marche": noms.get(i, str(i))} for i in sorted(absents)])
    return _controle("marches_retenus", "ok", f"Les {len(retenus)} marchés retenus sont présents.")


def valeurs_figees(prepare: pd.DataFrame, existants: pd.DataFrame) -> Controle:
    """Lignes figées dans le fichier préparé, absentes ou non figées dans la base."""
    cle = ["market_id", "cereale", "mois"]
    figees = prepare.loc[prepare["fige"].astype(bool), cle + (["marche"] if "marche" in prepare else [])]
    connues = set()
    if len(existants):
        e = existants[existants["fige"].astype(bool)]
        connues = set(zip(e["market_id"].astype(int), e["cereale"], e["mois"]))
    noms = _marche(prepare)
    details = []
    for r in figees.sort_values(cle).itertuples():
        if (int(r.market_id), r.cereale, r.mois) not in connues:
            details.append({"market_id": int(r.market_id), "marche": noms.get(int(r.market_id), str(r.market_id)),
                            "cereale": r.cereale, "mois": r.mois})
    if details:
        return _controle("valeurs_figees", "attention",
                         f"{len(details)} nouvelle(s) valeur(s) figée(s) (suite de 4 mois ou plus){NBSP}: à examiner.",
                         details)
    return _controle("valeurs_figees", "ok", "Aucune nouvelle valeur figée.")


def sans_prix(prepare: pd.DataFrame, mois_requis: int = 2) -> Controle:
    """Séries dont le prix est nul sur chacun des derniers mois des données."""
    derniers = sorted(prepare["mois"].unique())[-mois_requis:]
    recent = prepare[prepare["mois"].isin(derniers)]
    avec_prix = {(int(m), c) for m, c in recent.loc[recent["prix"].notna(), ["market_id", "cereale"]].itertuples(index=False)}
    noms = _marche(prepare)
    series = sorted({(int(m), c) for m, c in prepare[["market_id", "cereale"]].itertuples(index=False)})
    details = [{"market_id": m, "marche": noms.get(m, str(m)), "cereale": c, "mois": derniers}
               for m, c in series if (m, c) not in avec_prix]
    if details:
        return _controle("sans_prix", "attention",
                         f"{len(details)} série(s) sans prix sur les {mois_requis} derniers mois{NBSP}: pas de prévision pour elles.",
                         details)
    return _controle("sans_prix", "ok", f"Toutes les séries ont un prix sur les {mois_requis} derniers mois.")


def retard(dernier_mois: str, aujourdhui: date) -> Controle:
    mois = f"{aujourdhui.year:04d}-{aujourdhui.month:02d}"
    h = affichage.horizon(mois, dernier_mois)
    if h >= HORIZON_BLOQUE:
        return _controle("retard", "attention",
                         f"Retard de publication{NBSP}: horizon de {h} mois pour la réunion de {mois}{NBSP}; "
                         f"affichage bloqué{NBSP}: données trop anciennes.")
    return _controle("retard", "ok", f"Horizon de {h} mois pour la réunion de {mois}.")


def derive(table: pd.DataFrame, variables: list[str], origine: str, fin_apprentissage: str, horizon: int) -> Controle:
    """Part des lignes de la nouvelle origine dont une variable sort de [q 1 % ; q 99 %] de l'apprentissage."""
    fin = affichage.indice_mois(fin_apprentissage)
    origines = table.index.get_level_values("mois_origine")
    apprentissage = table[[affichage.indice_mois(o) + horizon <= fin for o in origines]]
    nouvelle = table[origines == origine]
    cols = [v for v in variables if v in table.columns and pd.api.types.is_numeric_dtype(table[v])]
    if apprentissage.empty or nouvelle.empty or not cols:
        return _controle("derive", "attention",
                         f"Dérive non évaluable{NBSP}: aucune origine d'apprentissage ou aucune ligne pour {origine}.")
    bas = apprentissage[cols].quantile(0.01)
    haut = apprentissage[cols].quantile(0.99)
    x = nouvelle[cols]
    hors = (x.lt(bas) | x.gt(haut)) & x.notna()
    n_lignes = int(hors.any(axis=1).sum())
    part = round(100 * n_lignes / len(nouvelle), 1)
    compte = hors.sum().sort_values(ascending=False, kind="stable")
    details = [{"variable": v, "nombre": int(n)} for v, n in compte.items() if n > 0][:10]
    pct = f"{part:.1f}".replace(".", ",")
    if part > SEUIL_DERIVE:
        return _controle("derive", "attention",
                         f"{pct}{NBSP}% des lignes de l'origine {origine} sortent de l'intervalle d'apprentissage "
                         f"(seuil {SEUIL_DERIVE:.0f}{NBSP}%).", details, part)
    return _controle("derive", "ok", f"{pct}{NBSP}% des lignes de l'origine {origine} hors de l'intervalle d'apprentissage.",
                     details, part)


def revisions(prepare: pd.DataFrame, existants_prix: pd.DataFrame) -> Controle:
    """Prix déjà chargés dont la valeur change (même règle que ``charger_donnees.fusionner_prix``)."""
    cle = ["market_id", "cereale", "mois"]
    noms = _marche(prepare)
    anciens = {(int(r.market_id), r.cereale, r.mois): _val(r.prix) for r in existants_prix.itertuples()}
    details = []
    for r in prepare.sort_values(cle).itertuples():
        k = (int(r.market_id), r.cereale, r.mois)
        if k in anciens and est_revision(anciens[k], _val(r.prix)):
            details.append({"market_id": k[0], "marche": noms.get(k[0], str(k[0])), "cereale": k[1], "mois": k[2],
                            "ancien": anciens[k], "nouveau": _val(r.prix)})
    if details:
        return _controle("revisions", "attention", f"{len(details)} prix déjà chargé(s) révisé(s){NBSP}: à examiner.", details)
    return _controle("revisions", "ok", "Aucun prix déjà chargé n'est révisé.")


def selection_actuelle(retenus: set[int], selection_aujourdhui: set[int], noms: dict[int, str]) -> Controle:
    echoueraient = set(retenus) - set(selection_aujourdhui)
    non_ajoutes = set(selection_aujourdhui) - set(retenus)
    details = [{"market_id": int(i), "marche": noms.get(i, str(i)), "mention": "échouerait aujourd'hui aux critères"}
               for i in sorted(echoueraient)]
    details += [{"market_id": int(i), "marche": noms.get(i, str(i)), "mention": "non ajouté"}
                for i in sorted(non_ajoutes)]
    if echoueraient:
        return _controle("selection_actuelle", "attention",
                         f"{len(echoueraient)} marché(s) retenu(s) ne satisfont plus aux critères de sélection{NBSP}: "
                         f"{_noms(echoueraient, noms)}. Aucun n'est retiré ni ajouté en silence.", details)
    return _controle("selection_actuelle", "ok", "Tous les marchés retenus satisfont encore aux critères de sélection.", details)


def rapport(controles: list[Controle]) -> dict:
    rang = {c: i for i, c in enumerate(ORDRE)}
    tries = sorted(controles, key=lambda c: rang.get(c.code, len(ORDRE)))
    niveau = max((c.niveau for c in tries), key=NIVEAUX.index, default="ok")
    return {"niveau": niveau, "controles": [asdict(c) for c in tries]}
