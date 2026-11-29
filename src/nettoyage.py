"""Nettoyage des prix de détail des céréales (jalon J3).

Lit data/raw/wfp_food_prices_bfa.csv (jamais modifié) et écrit :
  - data/processed/prix_cereales_mensuels.csv : une ligne par mois x marché x céréale ;
  - data/processed/marches_retenus.csv : les marchés retenus ;
  - reports/journal_nettoyage.csv : le journal de nettoyage (étape, défaut, décision, lignes).

Les décisions reprennent celles votées par l'équipe au J2 (retour de l'enseignant sur le J1) :
valeurs figées neutralisées au-delà de la première valeur d'une suite d'au moins 4 mois,
marchés écartés si plus de 10 % de leurs valeurs des 24 derniers mois sont neutralisées.

Usage (depuis la racine du dépôt) : python src/nettoyage.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
BRUT = RACINE / "data" / "raw" / "wfp_food_prices_bfa.csv"
SORTIE = RACINE / "data" / "processed" / "prix_cereales_mensuels.csv"
SORTIE_MARCHES = RACINE / "data" / "processed" / "marches_retenus.csv"
JOURNAL = RACINE / "reports" / "journal_nettoyage.csv"

CEREALES = {"Millet": "mil", "Sorghum (white)": "sorgho", "Maize (white)": "mais"}
DEBUT = "2015-01"            # début du périmètre (fiche de cadrage J1)
FIN_SELECTION = "2026-09"    # fin de la période du critère de complétude (J1)
SEUIL_FIGE = 4               # longueur minimale d'une suite de prix identiques jugée figée
PART_MAX_FIGEE = 10.0        # % maximal de valeurs neutralisées sur les 24 derniers mois
TROU_MAX = 2                 # trous de 1 ou 2 mois comblés par interpolation (exploration seulement)
NOMS = {"Ouagadougo (Sankaryare)": "Ouagadougou (Sankaryare)"}   # nom tronqué dans la source

journal = []


def noter(etape, dimension, defaut, decision, lignes):
    journal.append({"etape": etape, "dimension": dimension, "defaut": defaut,
                    "decision": decision, "lignes": int(lignes)})


def lire_brut(chemin=BRUT):
    """Étape 1 : tout lire en texte, sans laisser pandas deviner les types."""
    df = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    noter(1, "Structure", f"Fichier brut : {len(df)} relevés, {df.shape[1]} colonnes, 1992 à {df['date'].max()[:7]}",
          "Lecture intégrale en texte ; fichier brut laissé intact", len(df))
    return df


def perimetre(df):
    """Étape 2 : garder le périmètre du cadrage (3 céréales, détail, FCFA/kg, depuis 2015)."""
    n0 = len(df)
    cer = df["commodity"].isin(CEREALES)
    noter(2, "Structure", "Autres produits que les 3 céréales (niébé, riz, arachide, etc.)",
          "Exclus du périmètre", n0 - cer.sum())
    gros = cer & (df["pricetype"] == "Wholesale")
    noter(2, "Cohérence", "Prix de gros (sacs de 100 kg ou kg, 8 marchés, arrêtés en juin 2022)",
          "Exclus : autre unité, autre type de prix", gros.sum())
    garde = cer & (df["pricetype"] == "Retail") & (df["unit"] == "KG") & (df["currency"] == "XOF")
    ancien = garde & (df["date"] < f"{DEBUT}-01")
    noter(2, "Actualité", "Relevés de détail antérieurs à 2015",
          "Exclus du périmètre (fiche de cadrage)", ancien.sum())
    return df[garde & ~ancien].copy()


def typer(df):
    """Étape 3 : convertir dates et prix, vérifier la validité."""
    dates = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    prix = pd.to_numeric(df["price"], errors="coerce")
    invalides = dates.isna() | prix.isna() | (prix <= 0)
    noter(3, "Validité", "Dates ou prix illisibles, prix nuls ou négatifs",
          "Contrôle (aucun cas attendu) ; conversion en date et en nombre", invalides.sum())
    noter(3, "Validité", "Jour de relevé différent du 15",
          "Contrôle (aucun cas attendu) ; date ramenée au mois", (dates.dt.day != 15).sum())
    df = df[~invalides].copy()
    df["mois"] = dates[~invalides].dt.to_period("M").astype(str)
    df["prix"] = prix[~invalides]
    df["cereale"] = df["commodity"].map(CEREALES)
    df["market_id"] = df["market_id"].astype(int)
    df["latitude"] = df["latitude"].astype(float)
    df["longitude"] = df["longitude"].astype(float)
    return df


def harmoniser(df):
    """Étape 4 : noms de marchés, régions, doublons."""
    tronque = df["market"].isin(NOMS)
    noter(4, "Cohérence", "Nom de marché tronqué « Ouagadougo (Sankaryare) »",
          "Renommé « Ouagadougou (Sankaryare) » (identifiant inchangé)", tronque.sum())
    df["marche"] = df["market"].str.strip().replace(NOMS)
    df["region"] = df["admin1"].str.strip().str.title()
    plusieurs = df.groupby("market_id")[["marche", "region"]].nunique().gt(1).any(axis=1).sum()
    noter(4, "Cohérence", "Identifiant de marché associé à plusieurs noms ou régions",
          "Contrôle (aucun cas attendu : 13 anciennes régions stables)", plusieurs)
    cle = ["market_id", "cereale", "mois"]
    doublons = df.duplicated(cle, keep="first")
    noter(4, "Unicité", "Relevés en double (même marché, céréale et mois)",
          "Contrôle de la clé d'unicité ; première ligne gardée si doublon", doublons.sum())
    df = df[~doublons]
    noter(4, "Exactitude", "Colonne priceflag toujours « actual » : elle ne signale ni estimation ni report",
          "Défaut non visible dans la source : contrôle des valeurs figées (étape 6)", len(df))
    return df


def grille(df, fin):
    """Calendrier complet mois x série : une absence devient une valeur manquante visible."""
    mois = pd.period_range(DEBUT, fin, freq="M").astype(str)
    series = df[["market_id", "cereale"]].drop_duplicates()
    idx = pd.MultiIndex.from_frame(series.merge(pd.DataFrame({"mois": mois}), how="cross"))
    return df.set_index(["market_id", "cereale", "mois"])["prix"].reindex(idx).rename("prix_brut").reset_index()


def selection_completude(g):
    """Critère du J1 : >= 95 % des mois pour chaque céréale ET >= 23 des 24 derniers mois."""
    p = g[g["mois"] <= FIN_SELECTION]
    derniers = sorted(p["mois"].unique())[-24:]
    taux = p.groupby(["market_id", "cereale"])["prix_brut"].apply(lambda s: s.notna().mean())
    n24 = p[p["mois"].isin(derniers)].groupby(["market_id", "cereale"])["prix_brut"].count()
    ok = ((taux >= 0.95) & (n24 >= 23)).unstack()
    ok = ok.reindex(columns=list(CEREALES.values())).fillna(False).astype(bool)
    return sorted(ok.index[ok.all(axis=1)])


def marquer_figees(s):
    """Vrai pour les valeurs répétées au-delà de la première d'une suite >= SEUIL_FIGE mois consécutifs."""
    change = (s != s.shift()) | s.isna() | s.shift().isna()
    bloc = change.cumsum()
    longueur = s.groupby(bloc).transform("size")
    rang = s.groupby(bloc).cumcount()
    return s.notna() & (longueur >= SEUIL_FIGE) & (rang > 0)


def combler(s, max_trou=TROU_MAX):
    """Interpolation linéaire des seuls trous intérieurs de 1 à max_trou mois."""
    manque = s.isna()
    bloc = (manque != manque.shift()).cumsum()
    taille = manque.groupby(bloc).transform("sum")
    rempli = s.interpolate(limit_area="inside")
    return s.where(~(manque & (taille <= max_trou)), rempli)


def nettoyer(chemin=BRUT):
    journal.clear()
    df = harmoniser(typer(perimetre(lire_brut(chemin))))
    fin = df["mois"].max()
    infos = df.groupby("market_id")[["marche", "region", "latitude", "longitude"]].first()

    # Étape 5 : critère de complétude du J1
    g = grille(df, fin)
    sel43 = selection_completude(g)
    hors = g["market_id"].nunique() - len(sel43)
    noter(5, "Complétude", f"Relevés interrompus ou céréale manquante : {hors} marchés sur {g['market_id'].nunique()}",
          "Marchés écartés (critère J1 : 95 % des mois et 23 des 24 derniers mois)",
          (~df["market_id"].isin(sel43)).sum())
    g = g[g["market_id"].isin(sel43)].sort_values(["market_id", "cereale", "mois"]).reset_index(drop=True)

    # Étape 6 : valeurs figées
    g["fige"] = g.groupby(["market_id", "cereale"])["prix_brut"].transform(marquer_figees).astype(bool)
    g["prix"] = g["prix_brut"].where(~g["fige"])
    noter(6, "Exactitude", f"Prix identiques reportés {SEUIL_FIGE} mois de suite ou plus (ex. Dori, mars à septembre 2026)",
          "Valeurs répétées après la première mises en manquant ; prix d'origine conservé (prix_brut)",
          g["fige"].sum())
    derniers = sorted(g.loc[g["mois"] <= FIN_SELECTION, "mois"].unique())[-24:]
    rec = g[g["mois"].isin(derniers) & g["prix_brut"].notna()]
    part = 100 * rec.groupby("market_id")["fige"].mean()
    sortants = sorted(part.index[part.round(1) > PART_MAX_FIGEE])
    noter(6, "Exactitude", "Marchés figés sur la période récente : " +
          ", ".join(f"{infos.loc[m, 'marche']} ({part[m]:.1f} %)" for m in sortants),
          f"Marchés écartés (plus de {PART_MAX_FIGEE:.0f} % de valeurs neutralisées sur 24 mois)",
          g[g["market_id"].isin(sortants)]["prix_brut"].notna().sum())
    g = g[~g["market_id"].isin(sortants)].copy()

    # Étape 7 : valeurs suspectes (écart interquartile sur la variation mensuelle, série par série)
    cle = ["market_id", "cereale"]
    g["var_log"] = g.groupby(cle)["prix"].transform(lambda s: np.log(s).diff())
    q = g.groupby(cle)["var_log"]
    q1, q3 = q.transform(lambda s: s.quantile(0.25)), q.transform(lambda s: s.quantile(0.75))
    g["suspect"] = (g["var_log"] < q1 - 3 * (q3 - q1)) | (g["var_log"] > q3 + 3 * (q3 - q1))
    suivant = g.groupby(cle)["var_log"].shift(-1)
    aller_retour = g["suspect"] & (suivant.abs() > 0.5 * g["var_log"].abs()) & (np.sign(suivant) == -np.sign(g["var_log"]))
    noter(7, "Exactitude", "Variations mensuelles hors de [Q1 - 3 EIQ ; Q3 + 3 EIQ], série par série",
          "Examinées par mois, année et amplitude : baisses de récolte (octobre à décembre), hausses de "
          "soudure et de 2022 ; tous les prix entre 63 et 581 FCFA/kg ; conservées, colonne suspect", g["suspect"].sum())
    noter(7, "Exactitude", "Dont pics isolés suivis d'un retour au niveau antérieur le mois suivant",
          "Conservés et signalés : non distinguables d'un choc réel bref", aller_retour.sum())

    # Étape 8 : trous
    manquants = g["prix"].isna()
    noter(8, "Complétude", "Mois sans prix (absents de la source ou neutralisés)",
          "Calendrier complet reconstruit ; trous visibles", manquants.sum())
    g["prix_complete"] = g.groupby(cle)["prix"].transform(combler)
    g["interpole"] = manquants & g["prix_complete"].notna()
    noter(8, "Complétude", f"Trous courts (1 à {TROU_MAX} mois)",
          "Interpolation linéaire dans prix_complete, pour l'exploration seulement ; prix inchangé",
          g["interpole"].sum())
    noter(8, "Complétude", f"Trous longs (plus de {TROU_MAX} mois) ou en bord de série",
          "Laissés vides et signalés : rupture, pas oubli", g["prix_complete"].isna().sum())

    g = g.join(infos, on="market_id")
    colonnes = ["mois", "region", "market_id", "marche", "latitude", "longitude", "cereale",
                "prix_brut", "fige", "prix", "suspect", "interpole", "prix_complete"]
    g = g[colonnes].sort_values(["region", "marche", "cereale", "mois"]).reset_index(drop=True)
    noter(9, "Structure", f"Jeu préparé : {g['market_id'].nunique()} marchés x 3 céréales x {g['mois'].nunique()} mois",
          "Écrit dans data/processed/prix_cereales_mensuels.csv", len(g))
    marches = infos.loc[sorted(g["market_id"].unique())].reset_index()
    return g, marches, pd.DataFrame(journal), sel43, sortants


def main():
    g, marches, jn, sel43, sortants = nettoyer()
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    g.to_csv(SORTIE, index=False)
    marches.to_csv(SORTIE_MARCHES, index=False)
    jn.to_csv(JOURNAL, index=False)
    pd.set_option("display.max_colwidth", 70)
    print(jn.to_string(index=False))
    print(f"\n{len(sel43)} marchés après complétude, {len(marches)} retenus ; écrit {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
