"""Jalon J7 : tableau de bord SahelPredict pour les analystes.

Lancer (depuis la racine du dépôt) :
    export SAHELPREDICT_MOT_DE_PASSE="..."      # ou .streamlit/secrets.toml : mot_de_passe = "..."
    streamlit run app/interface.py
"""
import hmac
import os
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import predire as P  # noqa: E402

st.set_page_config(page_title="SahelPredict", layout="wide")
NOMS_CEREALES = {"mil": "Mil", "sorgho": "Sorgho blanc", "mais": "Maïs blanc"}


def fr(x, d=1):
    """Nombre écrit à la française (virgule décimale)."""
    return f"{x:.{d}f}".replace(".", ",")


def mot_de_passe_attendu():
    try:
        return st.secrets["mot_de_passe"]
    except Exception:
        return os.environ.get("SAHELPREDICT_MOT_DE_PASSE")


def acces_autorise():
    attendu = mot_de_passe_attendu()
    if not attendu:
        st.error("Accès fermé : aucun mot de passe n'est configuré (variable SAHELPREDICT_MOT_DE_PASSE "
                 "ou fichier .streamlit/secrets.toml). Diffusion réservée aux acteurs humanitaires.")
        return False
    if st.session_state.get("autorise"):
        return True
    st.title("SahelPredict")
    saisi = st.text_input("Mot de passe", type="password")
    if saisi:
        if hmac.compare_digest(saisi.encode(), attendu.encode()):
            st.session_state["autorise"] = True
            st.rerun()
        st.error("Mot de passe incorrect.")
    return False


if not acces_autorise():
    st.stop()

fiche = P.fiche()
ev = fiche["evaluation"]["test_oct2025_sept2026"]
dernier = P.dernier_mois_publie()
mois_courant = pd.Timestamp.today().strftime("%Y-%m")

st.title("SahelPredict : prix des céréales dans 3 mois")
st.caption("Prix de détail du mil, du sorgho et du maïs sur 40 marchés du Burkina Faso (données PAM). "
           "Aide à la préparation de la réunion mensuelle de programmation ; ne remplace pas l'avis de l'analyste.")

with st.sidebar:
    st.header("Réunion de programmation")
    mois_reunion = st.text_input("Mois de la réunion (AAAA-MM)", value=mois_courant,
                                 help="La réunion du mois M programme le mois M + 1.")
    st.write(f"Dernier mois publié par le PAM : **{dernier}**")
    cereales = st.multiselect("Céréales", list(NOMS_CEREALES), default=list(NOMS_CEREALES), format_func=NOMS_CEREALES.get,
                              placeholder="Toutes les céréales")
    regions = st.multiselect("Régions", sorted(P.marches()["region"].unique()), placeholder="Toutes les régions")
    alertes_seules = st.checkbox("Alertes seulement")
    st.divider()
    st.caption(f"Modèle {fiche['version']}, entraîné le {fiche['date_entrainement']} (cibles jusqu'à "
               f"{fiche['apprentissage']['cibles_jusqu_a']}). Erreur moyenne sur le test 2025-2026 : "
               f"{fr(ev['mae_h3'])} FCFA/kg à 3 mois (naïve corrigée : {fr(ev['naive_corrigee_h3'])}).")

st.warning("La région du Sahel n'est pas couverte : le marché de Dori a été écarté (prix figés). "
           "Les zones d'insécurité de l'Est et du Nord sont sous-représentées.")

try:
    h, origine, cible = P.horizon_reunion(mois_reunion)
except P.EntreeInvalide as e:
    st.error(str(e))
    st.stop()

T = P.tableau(h=h, mois_origine=origine)
T = T[T["cereale"].isin(cereales or list(NOMS_CEREALES))]
if regions:
    T = T[T["region"].isin(regions)]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Mois programmé", cible)
c2.metric("Horizon", f"{h} mois", help=f"Dernier mois publié : {origine}")
c3.metric("Alertes de hausse", int(T["alerte"].sum()), help=f"Hausse prévue de plus de {fr(100 * P.modele(h)['seuil_alerte'])} %")
c4.metric("Séries affichées", len(T))
if h == 4:
    st.info("Les données ont un mois de retard de plus que d'habitude : prévision à 4 mois, un peu moins précise "
            f"(erreur moyenne sur le test : {fr(ev['mae_h4'])} FCFA/kg).")

vue = T.assign(
    cereale=T["cereale"].map(NOMS_CEREALES),
    intervalle=T.apply(lambda r: f"{r['borne_basse']:.0f} à {r['borne_haute']:.0f}", axis=1),
    variation=(100 * T["variation_prevue"]).round(1),
    alerte=T["alerte"].map({True: "Hausse", False: ""}),
)[["region", "marche", "cereale", "dernier_prix", "prevision", "intervalle", "variation", "alerte", "naive_corrigee"]]
if alertes_seules:
    vue = vue[vue["alerte"] != ""]
vue = vue.sort_values(["variation"], ascending=False).rename(columns={
    "region": "Région", "marche": "Marché", "cereale": "Céréale", "dernier_prix": f"Prix {origine}",
    "prevision": f"Prévision {cible}", "intervalle": "Intervalle à 80 %", "variation": "Variation prévue (%)",
    "alerte": "Alerte", "naive_corrigee": "Repère : naïve corrigée"})
st.subheader(f"Prévisions pour {cible} (FCFA/kg)")
st.dataframe(vue.round(0), hide_index=True, width="stretch", height=320)
st.download_button("Télécharger le tableau (CSV)", vue.to_csv(index=False).encode("utf-8"),
                   file_name=f"sahelpredict_{cible}.csv", mime="text/csv")

st.subheader("Détail d'une série")
g1, g2 = st.columns(2)
marche = g1.selectbox("Marché", P.marches()["marche"].tolist())
cereale = g2.selectbox("Céréale", list(NOMS_CEREALES), format_func=NOMS_CEREALES.get)
try:
    r = P.predire(marche, cereale, mois_reunion=mois_reunion)
    d = P.donnees()
    mk = int(P.identifier_marche(marche)["market_id"])
    hist = d[(d["market_id"] == mk) & (d["cereale"] == cereale) & (d["mois"] > str(pd.Period(origine, freq="M") - 36))]
    hist = hist.assign(date=pd.PeriodIndex(hist["mois"], freq="M").to_timestamp())
    prev = pd.DataFrame({"date": [pd.Period(r["mois_cible"], freq="M").to_timestamp()], "prevision": [r["prevision"]],
                         "bas": [r["intervalle_80"][0]], "haut": [r["intervalle_80"][1]], "repere": [r["naive_corrigee"]]})
    domaine = [hist["date"].min().isoformat(), (pd.Period(r["mois_cible"], freq="M") + 2).to_timestamp().isoformat()]
    ligne = alt.Chart(hist).mark_line(point=alt.OverlayMarkDef(color="#5b6770"), color="#5b6770").encode(
        x=alt.X("date:T", title=None, scale=alt.Scale(domain=domaine), axis=alt.Axis(format="%m/%Y")),
        y=alt.Y("prix:Q", title="FCFA/kg", scale=alt.Scale(zero=False)))
    barre = alt.Chart(prev).mark_rule(color="#2a6f97", strokeWidth=3).encode(x="date:T", y="bas:Q", y2="haut:Q")
    point = alt.Chart(prev).mark_point(color="#2a6f97", size=120, filled=True).encode(x="date:T", y="prevision:Q")
    repere = alt.Chart(prev).mark_point(color="#e0a458", size=90, shape="diamond").encode(x="date:T", y="repere:Q")
    st.altair_chart(ligne + barre + point + repere, width="stretch")
    texte = (f"**{r['marche']}, {NOMS_CEREALES[cereale].lower()}** : dernier prix publié {r['dernier_prix']:.0f} FCFA/kg "
             f"({r['mois_origine']}{', reporté' if r['prix_reporte'] else ''}) ; prévision pour {r['mois_cible']} : "
             f"**{r['prevision']:.0f} FCFA/kg** (intervalle à 80 % : {r['intervalle_80'][0]:.0f} à {r['intervalle_80'][1]:.0f}), "
             f"soit {fr(r['variation_prevue_pct'])} %. Repère (naïve corrigée de la saisonnalité, losange orange) : "
             f"{r['naive_corrigee']:.0f} FCFA/kg.")
    st.markdown(texte)
    if r["alerte_hausse"]:
        st.error("Alerte : hausse prévue au-delà du seuil. À examiner en réunion avant d'inscrire le marché.")
except P.EntreeInvalide as e:
    st.error(str(e))

with st.expander("Comment lire ces prévisions ?"):
    st.markdown(f"""
- **Prévision** : moyenne d'un modèle Gradient Boosting (prix passés du marché, de sa région et de ses 3 marchés voisins)
  et de la naïve corrigée de la saisonnalité. Elle bat la naïve corrigée en validation (6 plis annuels sur 7) et sur le
  test 2025-2026 ({fr(ev['mae_h3'])} contre {fr(ev['naive_corrigee_h3'])} FCFA/kg).
- **Intervalle à 80 %** : le prix réel est tombé dedans dans {100 * ev['couverture_intervalle_80_h3']:.0f} % des cas du test.
- **Alerte** : hausse prévue de plus de {fr(100 * P.modele(h)['seuil_alerte'])} % ; elle a repéré {100 * ev['alertes_h3']['rappel']:.0f} %
  des hausses de plus de 20 % du test, avec environ une alerte juste sur dix : un outil de tri, pas une certitude.
- **Pas de prévision** au-delà de 4 mois (« données trop anciennes ») ni pour les marchés hors de la liste.
""")
