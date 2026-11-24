"""Vérifications demandées par le retour de l'enseignant sur le J1 (19/11/2026).

1. Reproduction de la sélection des 43 marchés (critère de complétude du J1).
2. Détection des valeurs figées (suites de prix identiques consécutifs).
3. Nouvelle sélection après mise en manquant des valeurs figées.
4. Modèle naïf aux horizons 1 à 4 mois, sur plusieurs fenêtres de test.
5. Naïve corrigée de la saisonnalité.
6. Alertes de hausse : fréquence et règles de référence.

Usage : python3 -I analyse.py CHEMIN_CSV_PAM DOSSIER_SORTIE
Bibliothèque standard uniquement.
"""
import csv
import collections
import json
import statistics
import sys

CEREALES = ["Millet", "Sorghum (white)", "Maize (white)"]
DEBUT, FIN = "2015-01", "2026-09"          # période du J1 (141 mois)
SEUIL_FIGE = 3                               # suite d'au moins 3 prix identiques
SOUDURE = {6, 7, 8, 9}                       # mois de soudure (juin à septembre)


def mois_suivant(m, k=1):
    a, b = int(m[:4]), int(m[5:7]) - 1 + k
    return f"{a + b // 12:04d}-{b % 12 + 1:02d}"


def plage(d, f):
    out, m = [], d
    while m <= f:
        out.append(m)
        m = mois_suivant(m)
    return out


MOIS = plage(DEBUT, mois_suivant(FIN))      # inclut octobre 2026 si présent
MOIS_J1 = plage(DEBUT, FIN)


def charger(chemin):
    P = collections.defaultdict(dict)        # (marché, céréale) -> {mois: prix}
    region = {}
    for r in csv.DictReader(open(chemin, encoding="utf-8")):
        if r["commodity"] in CEREALES and r["pricetype"] == "Retail" and r["unit"] == "KG":
            P[(r["market"], r["commodity"])][r["date"][:7]] = float(r["price"])
            region[r["market"]] = r["admin1"]
    return P, region


def selection(P, mois=MOIS_J1):
    """Critère du J1 : >= 95 % des mois pour chaque céréale et >= 23 des 24 derniers mois."""
    derniers = mois[-24:]
    ok = []
    for mk in sorted({m for m, _ in P}):
        bon = True
        for c in CEREALES:
            s = P.get((mk, c), {})
            n = sum(1 for m in mois if m in s)
            n24 = sum(1 for m in derniers if m in s)
            if n < 0.95 * len(mois) or n24 < 23:
                bon = False
        if bon:
            ok.append(mk)
    return ok


def suites_figees(s, mois=MOIS):
    """Suites de mois consécutifs (sans trou) au prix strictement identique (longueur >= 2)."""
    suites, debut, long_ = [], None, 0
    prec_m, prec_p = None, None
    for m in mois:
        if m not in s:
            if long_ >= 2:
                suites.append((debut, prec_m, long_, prec_p))
            debut, long_, prec_m, prec_p = None, 0, None, None
            continue
        p = s[m]
        if prec_p is not None and p == prec_p:
            long_ += 1
        else:
            if long_ >= 2:
                suites.append((debut, prec_m, long_, prec_p))
            debut, long_ = m, 1
        prec_m, prec_p = m, p
    if long_ >= 2:
        suites.append((debut, prec_m, long_, prec_p))
    return suites


def neutraliser(P, marches, seuil=SEUIL_FIGE):
    """Met en manquant les valeurs répétées au-delà de la première dans une suite >= seuil."""
    Q = {}
    for (mk, c), s in P.items():
        s2 = dict(s)
        if mk in marches:
            for d, f, L, _ in suites_figees(s):
                if L >= seuil:
                    for m in plage(mois_suivant(d), f):
                        s2.pop(m, None)
        Q[(mk, c)] = s2
    return Q


def indices_saisonniers(P, marches, fin_train):
    """Indice multiplicatif par céréale et mois : prix / moyenne mobile centrée 2x12, données <= fin_train."""
    ratios = collections.defaultdict(list)
    mois_train = [m for m in MOIS if m <= fin_train]
    for mk in marches:
        for c in CEREALES:
            s = P.get((mk, c), {})
            for i in range(6, len(mois_train) - 6):
                fen = [s.get(m) for m in mois_train[i - 6:i + 7]]
                if None in fen:
                    continue
                mm = (sum(fen[1:-1]) + 0.5 * (fen[0] + fen[-1])) / 12
                ratios[(c, int(mois_train[i][5:]))].append(fen[6] / mm)
    return {k: statistics.mean(v) for k, v in ratios.items()}


def naive(P, marches, cibles, h, saison=None):
    """Erreurs du modèle naïf : prévision de p(cible) à partir de p(cible - h)."""
    err = collections.defaultdict(list)
    for mk in marches:
        for c in CEREALES:
            s = P.get((mk, c), {})
            for m in cibles:
                o = mois_suivant(m, -h)
                if m in s and o in s:
                    prev = s[o]
                    if saison:
                        prev *= saison[(c, int(m[5:]))] / saison[(c, int(o[5:]))]
                    e = abs(s[m] - prev)
                    err["tout"].append((e, e / s[m]))
                    err[c].append((e, e / s[m]))
    return {k: {"MAE": round(statistics.mean(x for x, _ in v), 1),
                "MAPE": round(100 * statistics.mean(y for _, y in v), 1), "n": len(v)}
            for k, v in err.items()}


def alertes(P, marches, cibles, h, seuil):
    """Événement : p(cible) > (1 + seuil) * p(origine). Règles de référence comparées."""
    regles = {"naive": lambda s, o, m: False,
              "hausse_mois_prec": lambda s, o, m: mois_suivant(o, -1) in s and s[o] > s[mois_suivant(o, -1)],
              "soudure": lambda s, o, m: int(m[5:]) in SOUDURE}
    n_evt = n_cas = 0
    tab = {k: [0, 0] for k in regles}       # vrais positifs, alertes émises
    for mk in marches:
        for c in CEREALES:
            s = P.get((mk, c), {})
            for m in cibles:
                o = mois_suivant(m, -h)
                if m not in s or o not in s:
                    continue
                n_cas += 1
                evt = s[m] * 100 > (100 + round(seuil * 100)) * s[o]   # comparaison exacte (pas d'arrondi flottant)
                n_evt += evt
                for k, f in regles.items():
                    a = f(s, o, m)
                    tab[k][1] += a
                    tab[k][0] += a and evt
    res = {"cas": n_cas, "evenements": n_evt,
           "frequence_%": round(100 * n_evt / n_cas, 1) if n_cas else None}
    for k, (vp, a) in tab.items():
        res[k] = {"rappel_%": round(100 * vp / n_evt, 1) if n_evt else None,
                  "precision_%": round(100 * vp / a, 1) if a else None, "alertes": a}
    return res


def main(chemin, sortie):
    P, region = charger(chemin)
    out = {}
    sel = selection(P)
    out["selection_J1"] = {"n": len(sel), "marches": sel}

    # 2. Valeurs figées sur les marchés retenus
    detail, longueurs = [], collections.Counter()
    for mk in sel:
        for c in CEREALES:
            for d, f, L, p in suites_figees(P[(mk, c)]):
                longueurs[L] += 1
                if L >= SEUIL_FIGE:
                    detail.append({"marche": mk, "region": region[mk], "cereale": c,
                                   "debut": d, "fin": f, "mois": L, "prix": p})
    out["distribution_longueur_suites"] = dict(sorted(longueurs.items()))
    out["suites_figees"] = sorted(detail, key=lambda x: (-x["mois"], x["marche"]))

    # Taux de répétition d'un mois sur l'autre, par marché : tout 2015-2026 et 24 derniers mois
    def taux(mk, mois):
        n = k = 0
        for c in CEREALES:
            s = P[(mk, c)]
            for m in mois:
                o = mois_suivant(m, -1)
                if m in s and o in s:
                    n += 1
                    k += s[m] == s[o]
        return round(100 * k / n, 1) if n else None
    out["taux_repetition_%"] = {mk: {"2015_2026": taux(mk, MOIS[1:]), "24_derniers": taux(mk, MOIS_J1[-24:])}
                                for mk in sel}

    # Gel simultané : mois où au moins 2 céréales du même marché sont dans une suite >= seuil
    simult = {}
    for mk in sel:
        gel = collections.Counter()
        for c in CEREALES:
            for d, f, L, _ in suites_figees(P[(mk, c)]):
                if L >= SEUIL_FIGE:
                    for m in plage(d, f):
                        gel[m] += 1
        n = sum(1 for v in gel.values() if v >= 2)
        if n:
            simult[mk] = n
    out["mois_gel_simultane_2cereales"] = simult

    tous = [p for mk in sel for c in CEREALES for p in P[(mk, c)].values()]
    out["granularite_%"] = {"multiples_5": round(100 * sum(p % 5 == 0 for p in tous) / len(tous), 1),
                            "multiples_25": round(100 * sum(p % 25 == 0 for p in tous) / len(tous), 1)}

    # Nombre de séries en état figé (suite >= 4) par mois : interruptions systémiques ?
    par_mois = collections.Counter()
    for mk in sel:
        for c in CEREALES:
            for d, f, L, _ in suites_figees(P[(mk, c)]):
                if L >= 4:
                    for m in plage(mois_suivant(d), f):
                        par_mois[m] += 1
    out["series_figees_par_mois_seuil4"] = dict(sorted(par_mois.items()))

    # 3. Sensibilité au seuil, puis sélection v2 :
    #    critère J1 sur les données brutes ET part de valeurs neutralisées <= 10 % sur les 24 derniers mois
    def part_recente(Q, mk):
        n = sum(1 for c in CEREALES for m in MOIS_J1[-24:] if m in P[(mk, c)])
        k = sum(1 for c in CEREALES for m in MOIS_J1[-24:] if m in P[(mk, c)] and m not in Q[(mk, c)])
        return round(100 * k / n, 1)
    sens = {}
    for seuil in (3, 4, 5):
        Qs = neutraliser(P, sel, seuil)
        parts = {mk: part_recente(Qs, mk) for mk in sel}
        sel_v2 = [mk for mk in sel if parts[mk] <= 10]
        sens[seuil] = {"suites": sum(1 for mk in sel for c in CEREALES for s in suites_figees(P[(mk, c)]) if s[2] >= seuil),
                       "valeurs_neutralisees": sum(len(P[(mk, c)]) - len(Qs[(mk, c)]) for mk in sel for c in CEREALES),
                       "selection_J1_stricte_apres_neutralisation": len(selection(Qs)),
                       "selection_v2": len(sel_v2), "sortants_v2": sorted(set(sel) - set(sel_v2)),
                       "part_recente_neutralisee_%": {k: v for k, v in sorted(parts.items(), key=lambda x: -x[1]) if v > 0}}
    out["sensibilite_seuil"] = sens

    SEUIL = 4
    Q = neutraliser(P, sel, SEUIL)
    sel2 = [mk for mk in sel if part_recente(Q, mk) <= 10]
    out["selection_retenue"] = {"seuil": SEUIL, "n": len(sel2), "sortants": sorted(set(sel) - set(sel2)),
                                "regions_restantes": sorted({region[m] for m in sel2}),
                                "regions_perdues": sorted({region[m] for m in sel} - {region[m] for m in sel2})}

    # 4-5. Naïve sur plusieurs fenêtres (cibles d'octobre à septembre)
    fenetres = {f"{a}-{a + 1}": plage(f"{a}-10", f"{a + 1}-09") for a in range(2016, 2026)}

    def moy(ms):
        v = [P[(mk, c)][m] for mk in sel for c in CEREALES for m in ms if m in P[(mk, c)]]
        return statistics.mean(v)
    out["evolution_prix_fenetre_%"] = {n: round(100 * (moy(c[-3:]) / moy(c[:3]) - 1), 1)
                                       for n, c in fenetres.items()}
    res = {}
    for nom, cibles in fenetres.items():
        saison = indices_saisonniers(Q, sel2, mois_suivant(cibles[0], -5))
        res[nom] = {}
        for h in (1, 2, 3, 4):
            res[nom][f"h{h}"] = {"naive_43": naive(P, sel, cibles, h)["tout"],
                                 "naive_sans_figees": naive(Q, sel2, cibles, h)["tout"]}
            if len(saison) == 36:            # indices complets (3 céréales x 12 mois)
                res[nom][f"h{h}"]["naive_saison_sans_figees"] = naive(Q, sel2, cibles, h, saison)["tout"]
        res[nom]["h3_par_cereale_sans_figees"] = {c: v for c, v in naive(Q, sel2, cibles, 3).items() if c != "tout"}
    out["naive"] = res

    # 6. Alertes
    out["alertes"] = {nom: {"h1_s10_43": alertes(P, sel, cibles, 1, 0.10),
                            "h3_s10": alertes(Q, sel2, cibles, 3, 0.10),
                            "h3_s20": alertes(Q, sel2, cibles, 3, 0.20)}
                      for nom, cibles in fenetres.items()}

    json.dump(out, open(f"{sortie}/resultats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("écrit", f"{sortie}/resultats.json")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
