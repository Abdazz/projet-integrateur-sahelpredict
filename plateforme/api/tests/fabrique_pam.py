"""Fichier synthétique au format du PAM (prix de détail des céréales, HDX), pour les tests et le parcours
de bout en bout.

Reconstruit, depuis ``data/processed/prix_cereales_mensuels.csv`` (versionné), un relevé par ``prix_brut``
non nul des 40 marchés retenus, puis ajoute ``mois_en_plus`` mois dont le prix vaut le dernier prix brut
connu de la série multiplié par ``1 + variation`` (arrondi à l'unité). Aucun accès au réseau.

Ligne de commande (depuis plateforme/api) : ``python -m tests.fabrique_pam [--mois-en-plus N]`` écrit le
CSV sur la sortie standard.
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

# plateforme/api/tests/fabrique_pam.py -> racine du dépôt = parents[3] (sans lire les réglages de l'API)
RACINE = Path(__file__).resolve().parents[3]
PREPARE = RACINE / "data/processed/prix_cereales_mensuels.csv"

COLONNES_PAM = ("date", "admin1", "admin2", "market", "market_id", "latitude", "longitude", "category",
                "commodity", "commodity_id", "unit", "priceflag", "pricetype", "currency", "price", "usdprice")
PRODUITS = {"mil": ("Millet", 65), "sorgho": ("Sorghum (white)", 70), "mais": ("Maize (white)", 51)}
NOMS_BRUTS = {"Ouagadougou (Sankaryare)": "Ouagadougo (Sankaryare)"}  # nom tronqué de la source
FCFA_PAR_DOLLAR = 600.0


def _releves(df: pd.DataFrame) -> pd.DataFrame:
    produit = df["cereale"].map(lambda c: PRODUITS[c][0])
    return pd.DataFrame({
        "date": df["mois"] + "-15",
        "admin1": df["region"],
        "admin2": df["region"],
        "market": df["marche"].replace(NOMS_BRUTS),
        "market_id": df["market_id"].astype(int),
        "latitude": df["latitude"],
        "longitude": df["longitude"],
        "category": "cereals and tubers",
        "commodity": produit,
        "commodity_id": df["cereale"].map(lambda c: PRODUITS[c][1]),
        "unit": "KG",
        "priceflag": "actual",
        "pricetype": "Retail",
        "currency": "XOF",
        "price": df["prix_brut"].astype(float),
        "usdprice": (df["prix_brut"].astype(float) / FCFA_PAR_DOLLAR).round(4),
    })


def fabriquer(sortie: Path, mois_en_plus: int = 1, variation: float = 0.02,
              colonnes_absentes: tuple[str, ...] = (), revisions: dict | None = None) -> Path:
    """Écrit le fichier fabriqué dans ``sortie`` et renvoie ce chemin.

    ``revisions`` : {(market_id, cereale, "AAAA-MM"): nouveau prix brut} appliqué aux relevés existants.
    """
    df = pd.read_csv(PREPARE, dtype={"mois": str})
    df = df[df["prix_brut"].notna()].copy()
    for (market_id, cereale, mois), prix in (revisions or {}).items():
        masque = (df["market_id"] == int(market_id)) & (df["cereale"] == cereale) & (df["mois"] == mois)
        if not masque.any():
            raise KeyError(f"Relevé absent, révision impossible : {(market_id, cereale, mois)}")
        df.loc[masque, "prix_brut"] = float(prix)
    df = df.sort_values(["market_id", "cereale", "mois"])
    ajouts = []
    if mois_en_plus > 0:
        fin = pd.Period(df["mois"].max(), freq="M")
        derniers = df.groupby(["market_id", "cereale"], as_index=False).last()
        for k in range(1, mois_en_plus + 1):
            nouveau = derniers.copy()
            nouveau["mois"] = str(fin + k)
            nouveau["prix_brut"] = (derniers["prix_brut"] * (1 + variation)).round(0)
            ajouts.append(nouveau)
    tout = pd.concat([df, *ajouts], ignore_index=True)
    releves = _releves(tout).sort_values(["date", "market_id", "commodity"]).reset_index(drop=True)
    releves = releves[[c for c in COLONNES_PAM if c not in colonnes_absentes]]
    sortie = Path(sortie)
    releves.to_csv(sortie, index=False)
    return sortie


def main(argv=None) -> None:
    analyse = argparse.ArgumentParser(prog="python -m tests.fabrique_pam",
                                      description="Écrit sur la sortie standard un fichier fabriqué au format du PAM.")
    analyse.add_argument("--mois-en-plus", type=int, default=1, help="mois ajoutés après le dernier mois connu")
    analyse.add_argument("--variation", type=float, default=0.02, help="variation des mois ajoutés (0,02 = +2 %%)")
    a = analyse.parse_args(argv)
    import tempfile

    with tempfile.TemporaryDirectory() as dossier:
        chemin = fabriquer(Path(dossier) / "pam.csv", mois_en_plus=a.mois_en_plus, variation=a.variation)
        sys.stdout.write(chemin.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
