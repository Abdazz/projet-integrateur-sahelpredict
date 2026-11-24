"""Enregistre des prévisions faites AVANT la publication des prix réels (contrôle prospectif).

Horizon de 3 mois depuis le dernier mois publié : origines août, septembre et octobre 2026,
cibles novembre 2026, décembre 2026 et janvier 2027. Deux références : naïve (dernier prix
publié) et naïve corrigée de la saisonnalité. Les prévisions des modèles s'ajouteront au jalon J4.

Usage : python src/previsions_prospectives.py data/raw/wfp_food_prices_bfa.csv SORTIE.csv
"""
import csv
import sys

import controles_retour_j1 as C

PAIRES = [("2026-08", "2026-11"), ("2026-09", "2026-12"), ("2026-10", "2027-01")]


def main(chemin, sortie):
    P, region = C.charger(chemin)
    sel = C.selection(P)
    Q = C.neutraliser(P, sel, 4)
    retenus = [mk for mk in sel
               if sum(1 for c in C.CEREALES for m in C.MOIS_J1[-24:] if m in P[(mk, c)] and m not in Q[(mk, c)])
               <= 0.10 * sum(1 for c in C.CEREALES for m in C.MOIS_J1[-24:] if m in P[(mk, c)])]
    saison = C.indices_saisonniers(Q, retenus, "2026-10")
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date_enregistrement", "marche", "region", "cereale", "mois_origine", "prix_origine",
                    "mois_cible", "horizon_mois", "prevision_naive", "prevision_naive_saisonniere"])
        for mk in retenus:
            for c in C.CEREALES:
                for o, cible in PAIRES:
                    p = Q[(mk, c)].get(o)
                    if p is None:
                        continue
                    ps = p * saison[(c, int(cible[5:]))] / saison[(c, int(o[5:]))]
                    w.writerow(["2026-11-24", mk, region[mk], c, o, f"{p:.0f}", cible, 3, f"{p:.0f}", f"{ps:.1f}"])
    print(len(retenus), "marchés ; écrit", sortie)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
