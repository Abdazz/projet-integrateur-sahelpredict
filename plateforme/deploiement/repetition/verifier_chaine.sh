#!/usr/bin/env bash
# Répétition locale de toute la chaîne : Apache (httpd:2.4) -> Caddy -> API et site, sur la pile de répétition
# du déploiement (voir deployer.sh --hote local). Rien n'est installé sur un serveur : Apache tourne dans un
# conteneur éphémère « sahelpredict-repetition-httpd », sur 127.0.0.1:8780, avec une copie du site où le port 80
# devient 8780 et le port de Caddy (8730) devient celui de la pile de répétition.
#
# Variables : SAHELPREDICT_RACINE (obligatoire : racine de la pile de répétition, avec sahelpredict.env),
#             SAHELPREDICT_PROJET (défaut : sahelpredict-repetition), SAHELPREDICT_PORT_APACHE (défaut : 8780).
# Affiche « OK » pour chaque cas, ou le premier écart (code 1). Le conteneur est arrêté dans tous les cas.
# Aucun mot de passe n'est affiché ; jamais de « set -x ».
set -euo pipefail

ici="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
racine="${SAHELPREDICT_RACINE:?SAHELPREDICT_RACINE manquante (racine de la pile de répétition)}"
export SAHELPREDICT_RACINE="$racine"
export SAHELPREDICT_PROJET="${SAHELPREDICT_PROJET:-sahelpredict-repetition}"
port_apache="${SAHELPREDICT_PORT_APACHE:-8780}"
site="$ici/../sahelpredict.golden-technologies.com.conf"
domaine="sahelpredict.golden-technologies.com"
origine="https://$domaine"
conteneur="sahelpredict-repetition-httpd"
compose="$ici/../compose.sh"
base="http://127.0.0.1:$port_apache"
IP_A=127.0.0.2
IP_B=127.0.0.3

# Aléa partagé par les essais : jeton factice, courriel et mot de passe du compte d'essai.
alea="$(od -An -N8 -tx1 /dev/urandom | tr -d ' \n')"
courriel_essai="essai-$alea@example.org"
mot_de_passe="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
jeton="ESSAI-$alea"

tmp="$(mktemp -d)"
ecart() { echo "ECART : $*" >&2; exit 1; }
ok() { echo "OK : $*"; }

# Les variables POSTGRES_* sont développées dans le conteneur, d'où les apostrophes.
# shellcheck disable=SC2016
sql() { "$compose" exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -qtA -v ON_ERROR_STOP=1' <<<"$1"; }

nettoyer() {
    local code=$?
    trap - EXIT
    docker rm -f "$conteneur" >/dev/null 2>&1 || true
    # La base de répétition ne garde ni le compte d'essai ni les tentatives des adresses d'essai.
    sql "DELETE FROM comptes WHERE courriel = '$courriel_essai'; DELETE FROM tentatives WHERE ip IN ('$IP_A', '$IP_B');" \
        >/dev/null 2>&1 || true
    rm -rf "$tmp"
    exit "$code"
}
trap nettoyer EXIT

# --- Préparation : configuration d'Apache de répétition (copie du site, ports de la répétition) ---
[ -f "$racine/sahelpredict.env" ] || ecart "$racine/sahelpredict.env absent : la pile de répétition n'est pas déployée"
port_caddy="$(sed -n 's/^SAHELPREDICT_PORT=//p' "$racine/sahelpredict.env")"
[[ "$port_caddy" =~ ^[0-9]+$ ]] || ecart "SAHELPREDICT_PORT illisible dans sahelpredict.env"
mkdir -p "$tmp/logs"
[ -f "$site" ] || ecart "site Apache absent : $site"
sed -e "s/\*:80>/*:$port_apache>/" -e "s/8730/$port_caddy/g" "$site" >"$tmp/site-repetition.conf"
cp "$ici/httpd-repetition.conf" "$tmp/httpd.conf"
sed -i "s/@PORT_APACHE@/$port_apache/" "$tmp/httpd.conf"

options_docker=(--user "$(id -u):$(id -g)" --network host
    -v "$tmp/httpd.conf:/usr/local/apache2/conf/httpd.conf:ro"
    -v "$tmp/site-repetition.conf:/usr/local/apache2/conf/site-repetition.conf:ro"
    -v "$tmp/logs:/usr/local/apache2/logs")

# --- Cas « syntaxe » ---
sortie="$(docker run --rm "${options_docker[@]}" httpd:2.4 httpd -t 2>&1)" || ecart "httpd -t a échoué : $sortie"
grep -q "Syntax OK" <<<"$sortie" || ecart "httpd -t : « Syntax OK » absent : $sortie"
ok "syntaxe (httpd -t : Syntax OK)"

# --- Démarrage d'Apache ---
docker rm -f "$conteneur" >/dev/null 2>&1 || true
docker run -d --name "$conteneur" "${options_docker[@]}" httpd:2.4 httpd -DFOREGROUND >/dev/null \
    || ecart "le conteneur Apache n'a pas démarré"
for _ in $(seq 1 30); do
    curl -s -o /dev/null "$base/" && break
    sleep 0.5
done
curl -s -o /dev/null "$base/" || ecart "Apache ne répond pas sur $base : $(docker logs "$conteneur" 2>&1 | tail -5)"

# curl vers Apache avec le nom public (ProxyPreserveHost) ; l'adresse source se choisit par --interface.
c() { curl -s --max-time 30 -H "Host: $domaine" "$@"; }

# --- Cas « adresse forgée » : la limitation porte sur l'adresse vue par Apache, jamais sur X-Forwarded-For ---
sql "DELETE FROM tentatives WHERE ip IN ('$IP_A', '$IP_B');" >/dev/null
avant="$(sql "SELECT COALESCE(MAX(id), 0) FROM tentatives;")"
oubli() {  # $1 = adresse source, $2 = X-Forwarded-For forgé
    c -o /dev/null -w '%{http_code}' --interface "$1" -X POST "$base/api/v1/auth/mot-de-passe-oublie" \
        -H "Origin: $origine" -H 'Content-Type: application/json' -H "X-Forwarded-For: $2" \
        --data "{\"courriel\":\"inconnu-$alea@example.org\"}"
}
for i in 1 2 3 4 5; do
    code="$(oubli "$IP_A" "198.51.100.$i")"
    [ "$code" = 202 ] || ecart "adresse forgée : demande $i depuis $IP_A : $code au lieu de 202"
done
code="$(oubli "$IP_A" "198.51.100.6")"
[ "$code" = 429 ] || ecart "adresse forgée : sixième demande depuis $IP_A : $code au lieu de 429 (la valeur forgée serait crue)"
code="$(oubli "$IP_B" "198.51.100.1")"
[ "$code" = 202 ] || ecart "adresse forgée : première demande depuis $IP_B : $code au lieu de 202"
vues="$(sql "SELECT DISTINCT ip FROM tentatives WHERE id > $avant AND type = 'mot_de_passe_oublie' ORDER BY ip;" | paste -sd' ')"
[ "$vues" = "$IP_A $IP_B" ] || ecart "adresse forgée : adresses enregistrées « $vues » au lieu de « $IP_A $IP_B »"
ok "adresse forgée (429 au sixième depuis $IP_A, 202 depuis $IP_B ; adresses enregistrées : $vues)"

# --- Cas « en-têtes » (avant « journaux » : le compte d'essai sert aussi à contrôler le cookie) ---
"$compose" exec -T api python -m taches.comptes creer "$courriel_essai" --nom "Essai" --organisation "Essai" \
    --fonction "Essai" --mot-de-passe "$mot_de_passe" >/dev/null || ecart "création du compte d'essai impossible"
entetes() { c -o /dev/null -D - "$@" | tr -d '\r'; }
a="$(entetes "$base/reinitialiser?jeton=x")"
grep -qi '^referrer-policy: no-referrer$' <<<"$a" || ecart "en-têtes : /reinitialiser n'a pas « Referrer-Policy: no-referrer » : $(grep -i '^referrer-policy' <<<"$a" || echo absent)"
a="$(entetes "$base/connexion")"
grep -qi '^referrer-policy: strict-origin-when-cross-origin$' <<<"$a" || ecart "en-têtes : /connexion sans « Referrer-Policy: strict-origin-when-cross-origin »"
grep -qi '^x-frame-options: DENY$' <<<"$a" || ecart "en-têtes : /connexion sans « X-Frame-Options: DENY »"
grep -qi '^strict-transport-security: max-age=31536000$' <<<"$a" || ecart "en-têtes : /connexion sans « Strict-Transport-Security: max-age=31536000 » exact"
a="$(c -o /dev/null -D - -X POST "$base/api/v1/auth/connexion" -H "Origin: $origine" -H 'Content-Type: application/json' \
    --data "{\"courriel\":\"$courriel_essai\",\"mot_de_passe\":\"$mot_de_passe\"}" | tr -d '\r')"
grep -q '^HTTP/[0-9.]* 200' <<<"$a" || ecart "en-têtes : connexion du compte d'essai refusée : $(head -1 <<<"$a")"
cookie="$(grep -i '^set-cookie:' <<<"$a" || true)"
[ -n "$cookie" ] || ecart "en-têtes : aucun Set-Cookie à la connexion"
for attribut in 'Secure' 'HttpOnly' 'SameSite=lax'; do
    grep -qi "; *$attribut\( *;\|\$\)" <<<"$cookie" || ecart "en-têtes : le cookie de connexion n'a pas « $attribut »"
done
ok "en-têtes (no-referrer conservé, politique par défaut, X-Frame-Options, HSTS, cookie Secure HttpOnly SameSite=lax)"

# --- Cas « journaux » : aucun jeton dans les journaux d'Apache ---
for chemin in desabonnement reinitialiser connexion; do
    c -o /dev/null "$base/$chemin?jeton=$jeton"
done
c -o /dev/null "$base/connexion?a=1&jeton=$jeton"
journal="$tmp/logs/sahelpredict_access.log"
[ -s "$journal" ] || ecart "journaux : $journal vide ou absent"
if grep -rq 'ESSAI-' "$tmp/logs"; then
    ecart "journaux : « ESSAI- » trouvé dans $(grep -rl 'ESSAI-' "$tmp/logs" | xargs -n1 basename | paste -sd' ')"
fi
grep -q '"GET /connexion' "$journal" || ecart "journaux : « GET /connexion » absent du journal d'accès"
grep -q 'POST /api/v1/auth/mot-de-passe-oublie' "$journal" || ecart "journaux : les autres requêtes ne sont plus journalisées"
ok "journaux (aucun « ESSAI- » dans les journaux ; /connexion sans jeton journalisé)"

# --- Cas « fermeture » : demande d'accès publique fermée ---
sortie="$(c -w '\n%{http_code}' -X POST "$base/api/v1/auth/demande-acces" -H "Origin: $origine" -H 'Content-Type: application/json' \
    --data '{"nom":"Essai","organisation":"Essai","fonction":"Essai","courriel":"fermeture-'"$alea"'@example.org","motif":"essai"}')"
[ "$(tail -1 <<<"$sortie")" = 403 ] || ecart "fermeture : POST /demande-acces : $(tail -1 <<<"$sortie") au lieu de 403"
grep -q 'fermées pour le moment' <<<"$sortie" || ecart "fermeture : message de fermeture absent de la réponse de l'API"
page="$(c "$base/demande-acces")"
grep -q 'fermées' <<<"$page" || ecart "fermeture : /demande-acces n'affiche pas le message de fermeture"
if grep -qi '<form' <<<"$page"; then ecart "fermeture : /demande-acces contient encore un formulaire"; fi
ok "fermeture (403 avec le message ; page sans formulaire)"

# --- Cas « exposition » : seul Caddy publie un port, sur la boucle locale ---
etat="$("$compose" ps --format json)"
python3 -I - "$etat" <<'PY' || ecart "exposition : voir ci-dessus"
import json, sys
lignes = [json.loads(l) for l in sys.argv[1].splitlines() if l.strip()]
if not lignes:
    sys.exit("exposition : aucun service")
publies = {}
for s in lignes:
    for p in s.get("Publishers") or []:
        if p.get("PublishedPort"):
            publies.setdefault(s["Service"], []).append((p["URL"], p["PublishedPort"]))
if set(publies) != {"caddy"}:
    sys.exit(f"exposition : services qui publient un port : {sorted(publies)} (attendu : caddy seul)")
if any(url != "127.0.0.1" for url, _ in publies["caddy"]):
    sys.exit(f"exposition : Caddy publie sur {publies['caddy']} (attendu : 127.0.0.1)")
PY
ok "exposition (seul caddy publie un port, sur 127.0.0.1)"

echo "OK"
