"use client";

import { Map as MapLibre, setWorkerUrl, type StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Minus, Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  actionClic,
  EMPRISE_BURKINA,
  GEOMETRIE,
  hrefMarche,
  ICONE_AUCUNE,
  lirePalette,
  pointsGlyphe,
  RAYON_DISQUE_GLYPHE,
  resumeCarte,
  versGeoJSON,
  type EntiteCarte,
  type Palette,
} from "@/lib/carte";
import { InfoBulleMarche } from "./InfoBulleMarche";

/** Le worker est servi par le site (copié par scripts/copier-contour.mjs) : aucune ressource externe. */
const URL_WORKER = "/carte/maplibre-gl-worker.mjs";
const URL_CONTOUR = "/carte/burkina.geojson";
const COUCHES = ["marches", "marches-vides"];
const TEXTE_SOMBRE = "#1b1f33";
const TEXTE_CLAIR = "#ffffff";

type Info = { id: number; x: number; y: number; largeur: number; hauteur: number; epinglee: boolean };

/** Triangle (▲ ▼) ou disque (●) dessiné sur un canevas : l'icône de direction posée sur chaque marqueur. */
function dessinerIcone(forme: "haut" | "bas" | "stable", couleur: string): ImageData {
  const t = GEOMETRIE.icone;
  const c = document.createElement("canvas");
  c.width = c.height = t;
  const g = c.getContext("2d")!;
  g.fillStyle = couleur;
  g.beginPath();
  if (forme === "stable") g.arc(t / 2, t / 2, RAYON_DISQUE_GLYPHE, 0, Math.PI * 2);
  else pointsGlyphe(forme).forEach(([x, y], i) => (i === 0 ? g.moveTo(x, y) : g.lineTo(x, y)));
  g.closePath();
  g.fill();
  return g.getImageData(0, 0, t, t);
}

function couleurs(p: Palette) {
  return {
    fond: p.fond,
    surface: p.surface,
    contour: p.bordureForte,
    classe: ["match", ["get", "classe"], "baisse", p.baisse, "stable", p.stable, "hausse", p.hausse, "alerte", p.alerte, p.fond],
  };
}

function construireStyle(p: Palette, points: object, rayon: number, compacte: boolean): StyleSpecification {
  const c = couleurs(p);
  return {
    version: 8,
    // Ni tuiles, ni glyphes, ni sprites : tout est dessiné par la page (fonctionne hors ligne).
    sources: {
      pays: { type: "geojson", data: URL_CONTOUR },
      marches: { type: "geojson", data: points as never },
    },
    layers: [
      { id: "fond", type: "background", paint: { "background-color": c.fond } },
      { id: "pays-fond", type: "fill", source: "pays", paint: { "fill-color": c.surface } },
      {
        id: "pays-contour",
        type: "line",
        source: "pays",
        layout: { "line-join": "round" },
        paint: { "line-color": c.contour, "line-width": compacte ? 1.5 : 2 },
      },
      {
        id: "marches-vides",
        type: "circle",
        source: "marches",
        filter: ["==", ["get", "classe"], "aucune"],
        paint: {
          "circle-radius": rayon - 1,
          "circle-color": p.fond,
          "circle-stroke-color": p.bordureForte,
          "circle-stroke-width": GEOMETRIE.traitVide,
        },
      },
      {
        id: "marches",
        type: "circle",
        source: "marches",
        filter: ["!=", ["get", "classe"], "aucune"],
        paint: {
          "circle-radius": rayon,
          "circle-color": c.classe as never,
          // Contour foncé sur tous les cercles : le gris clair du « stable » ne se perd pas sur le fond clair.
          "circle-stroke-color": p.bordureForte,
          "circle-stroke-width": GEOMETRIE.trait,
        },
      },
      {
        // L'anneau d'alerte est dessiné par-dessus le cercle et son contour.
        id: "marches-anneau",
        type: "circle",
        source: "marches",
        filter: ["==", ["get", "alerte"], true],
        paint: {
          "circle-radius": rayon + GEOMETRIE.anneauEcart,
          "circle-opacity": 0,
          "circle-stroke-color": p.alerte,
          "circle-stroke-width": compacte ? GEOMETRIE.anneauTraitCompact : GEOMETRIE.anneauTrait,
        },
      },
      {
        // Icône seule (aucun texte) : pas besoin de serveur de glyphes.
        id: "marches-sens",
        type: "symbol",
        source: "marches",
        filter: ["!=", ["get", "icone"], ICONE_AUCUNE],
        layout: {
          "icon-image": ["get", "icone"],
          "icon-size": compacte ? GEOMETRIE.echelleIconeCompacte : GEOMETRIE.echelleIcone,
          "icon-allow-overlap": true,
          "icon-ignore-placement": true,
        },
      },
      {
        id: "marches-choix",
        type: "circle",
        source: "marches",
        filter: ["==", ["get", "id"], -1],
        paint: {
          "circle-radius": rayon + 2,
          "circle-opacity": 0,
          "circle-stroke-color": p.texte,
          "circle-stroke-width": 2.5,
        },
      },
    ],
  };
}

function appliquerCouleurs(carte: MapLibre, p: Palette) {
  const c = couleurs(p);
  carte.setPaintProperty("fond", "background-color", c.fond);
  carte.setPaintProperty("pays-fond", "fill-color", c.surface);
  carte.setPaintProperty("pays-contour", "line-color", c.contour);
  carte.setPaintProperty("marches-anneau", "circle-stroke-color", p.alerte);
  carte.setPaintProperty("marches-vides", "circle-color", p.fond);
  carte.setPaintProperty("marches-vides", "circle-stroke-color", p.bordureForte);
  carte.setPaintProperty("marches", "circle-color", c.classe as never);
  carte.setPaintProperty("marches", "circle-stroke-color", p.bordureForte);
  carte.setPaintProperty("marches-choix", "circle-stroke-color", p.texte);
}

type SourceDonnees = { setData: (donnees: unknown) => void };

function remplirDonnees(carte: MapLibre, entites: EntiteCarte[], p: Palette) {
  const source = carte.getSource("marches") as unknown as SourceDonnees | undefined;
  source?.setData(versGeoJSON(entites, p));
}

/**
 * Carte des marchés : MapLibre sans fond externe. Le contour du Burkina et un cercle par marché
 * (couche GeoJSON, couleur selon la classe de variation, icône ▲ ▼ ●, anneau pour le risque de hausse)
 * sont dessinés par la page. Les couleurs sont lues sur les variables CSS et relues au changement de thème.
 * Le canevas est une image (`role="img"`) : l'équivalent accessible est la liste des marchés.
 */
export default function CarteMarches({
  entites,
  libelleCereale,
  reunion,
  etat,
  compacte = false,
  onIndisponible,
}: {
  entites: EntiteCarte[];
  libelleCereale: string;
  reunion: string | null;
  etat: string;
  compacte?: boolean;
  /** Appelé si la carte ne peut pas s'afficher (WebGL, style, worker) : la page ouvre alors la liste. */
  onIndisponible?: () => void;
}) {
  const routeur = useRouter();
  const cadre = useRef<HTMLDivElement>(null);
  const conteneur = useRef<HTMLDivElement>(null);
  const carteRef = useRef<MapLibre | null>(null);
  const pret = useRef(false);
  const infoRef = useRef<Info | null>(null);
  const [info, setInfo] = useState<Info | null>(null);
  const [indisponible, setIndisponible] = useState(false);
  const rayon = compacte ? GEOMETRIE.rayonCompact : GEOMETRIE.rayon;
  const marge = compacte ? 8 : 24;

  // Valeurs les plus récentes, lues par les gestionnaires de la carte : la carte (donc le contexte WebGL)
  // n'est jamais reconstruite quand la réunion, le routeur ou le rappel changent.
  const entitesRef = useRef(entites);
  const reunionRef = useRef(reunion);
  const routeurRef = useRef(routeur);
  const rappelRef = useRef(onIndisponible);
  useEffect(() => {
    reunionRef.current = reunion;
    routeurRef.current = routeur;
    rappelRef.current = onIndisponible;
  });

  const afficher = useCallback((suivante: Info | null) => {
    infoRef.current = suivante;
    setInfo(suivante);
    const carte = carteRef.current;
    if (carte && pret.current) {
      carte.setFilter("marches-choix", ["==", ["get", "id"], suivante?.id ?? -1]);
    }
  }, []);

  // Données : relues à chaque changement de céréale ou de lignes (avant le chargement, `load` s'en charge).
  useEffect(() => {
    entitesRef.current = entites;
    const carte = carteRef.current;
    if (carte && pret.current) remplirDonnees(carte, entites, lirePalette(document.documentElement));
    // L'info-bulle d'une autre céréale n'a plus de sens : fermée après l'effet.
    queueMicrotask(() => afficher(null));
  }, [entites, afficher]);

  // Info-bulle épinglée (toucher) : Échap ou un appui hors de la carte la ferme.
  const epinglee = info?.epinglee ?? false;
  useEffect(() => {
    if (!epinglee) return;
    const touche = (e: KeyboardEvent) => {
      if (e.key === "Escape") afficher(null);
    };
    const dehors = (e: PointerEvent) => {
      if (!cadre.current?.contains(e.target as Node)) afficher(null);
    };
    document.addEventListener("keydown", touche);
    document.addEventListener("pointerdown", dehors);
    return () => {
      document.removeEventListener("keydown", touche);
      document.removeEventListener("pointerdown", dehors);
    };
  }, [epinglee, afficher]);

  useEffect(() => {
    const hote = conteneur.current;
    if (!hote) return;
    let carte: MapLibre | null = null;
    let enEchec = false;

    // Toute erreur de worker, de style ou de WebGL rend la carte indisponible : la liste prend le relais.
    const echec = () => {
      if (enEchec) return;
      enEchec = true;
      pret.current = false;
      carteRef.current = null;
      try {
        carte?.remove();
      } catch {
        // la carte est déjà inutilisable
      }
      setIndisponible(true);
      rappelRef.current?.();
    };

    try {
      setWorkerUrl(URL_WORKER);
      const palette = lirePalette(document.documentElement);
      carte = new MapLibre({
        container: hote,
        style: construireStyle(palette, versGeoJSON(entitesRef.current, palette), rayon, compacte),
        bounds: EMPRISE_BURKINA,
        fitBoundsOptions: { padding: marge },
        attributionControl: false,
        interactive: !compacte,
        keyboard: false,
        dragRotate: false,
        touchPitch: false,
        pitchWithRotate: false,
        renderWorldCopies: false,
        fadeDuration: 0,
        cooperativeGestures: !compacte,
        locale: {
          "CooperativeGesturesHandler.WindowsHelpText": "Ctrl + molette pour zoomer la carte",
          "CooperativeGesturesHandler.MacHelpText": "\u2318 + molette pour zoomer la carte",
          "CooperativeGesturesHandler.MobileHelpText": "Deux doigts pour déplacer la carte",
        },
      });
    } catch {
      // Planifié après l'effet : pas de mise à jour d'état synchrone dans l'effet.
      queueMicrotask(echec);
      return;
    }
    const cetteCarte = carte;
    carteRef.current = cetteCarte;
    // Le canevas est décoratif pour les technologies d'assistance : la liste prend le relais.
    const canevas = cetteCarte.getCanvas();
    canevas.setAttribute("tabindex", "-1");
    canevas.setAttribute("aria-hidden", "true");
    canevas.removeAttribute("role");
    canevas.removeAttribute("aria-label");

    const peindre = () => {
      const p = lirePalette(document.documentElement);
      appliquerCouleurs(cetteCarte, p);
      remplirDonnees(cetteCarte, entitesRef.current, p);
    };

    // Les icônes de direction sont créées à la demande (avant le premier dessin des marqueurs).
    cetteCarte.setMissingStyleImageResolver((id) => {
      if (/^sens-(haut|bas|stable)-(claire|sombre)$/.test(id) && !cetteCarte.hasImage(id)) {
        const [, forme, suffixe] = id.split("-");
        cetteCarte.addImage(
          id,
          dessinerIcone(forme as "haut" | "bas" | "stable", suffixe === "claire" ? TEXTE_CLAIR : TEXTE_SOMBRE),
          { pixelRatio: 2 },
        );
      }
    });
    cetteCarte.on("load", () => {
      pret.current = true;
      // Taille relue et pays recadré : la carte a pu être créée dans un conteneur pas encore à sa taille finale
      // (chargement différé, mise en page en cours) ; le zoom minimal se fixe sur ce cadrage, pas sur le premier.
      cetteCarte.resize();
      cetteCarte.fitBounds(EMPRISE_BURKINA, { padding: marge, duration: 0 });
      cetteCarte.setMinZoom(cetteCarte.getZoom() - 0.4);
      cetteCarte.setMaxZoom(9);
      // Couleurs et données du moment : les changements survenus avant le chargement ne sont pas perdus.
      peindre();
    });
    cetteCarte.on("error", (e) => {
      // Seul un contour absent est toléré (les marchés restent dessinés) ; le reste rend la carte indisponible.
      if ((e as { sourceId?: string }).sourceId === "pays") return;
      echec();
    });

    // Changement de thème : la classe `dark` de <html> change, les variables CSS avec elle.
    const observateur = new MutationObserver(() => pret.current && peindre());
    observateur.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });

    // Taille du conteneur : l'aperçu de l'accueil a été vu dessiné en bande au premier chargement (Chromium sans
    // tête), complet après un redimensionnement de la fenêtre. La carte suit donc la taille réelle de son conteneur,
    // en plus du suivi propre à MapLibre ; l'aperçu (sans interaction) est aussi recadré sur le Burkina, la carte
    // complète garde la vue choisie par l'utilisateur. Un conteneur masqué (taille nulle) est ignoré.
    let tailleVue = `${hote.clientWidth}x${hote.clientHeight}`;
    const suiviTaille =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(() => {
            const taille = `${hote.clientWidth}x${hote.clientHeight}`;
            if (enEchec || taille === tailleVue || !hote.clientWidth || !hote.clientHeight) return;
            tailleVue = taille;
            cetteCarte.resize();
            if (compacte) cetteCarte.fitBounds(EMPRISE_BURKINA, { padding: marge, duration: 0 });
          });
    suiviTaille?.observe(hote);

    if (!compacte) {
      const position = (x: number, y: number) => ({
        x,
        y,
        largeur: hote.clientWidth,
        hauteur: hote.clientHeight,
      });
      const trouver = (x: number, y: number) =>
        cetteCarte.queryRenderedFeatures([[x - 12, y - 12], [x + 12, y + 12]], { layers: COUCHES })[0];
      const survolable = () => window.matchMedia("(hover: hover) and (pointer: fine)").matches;

      cetteCarte.on("mousemove", (e) => {
        if (!survolable() || infoRef.current?.epinglee) return;
        const f = trouver(e.point.x, e.point.y);
        cetteCarte.getCanvas().style.cursor = f ? "pointer" : "";
        if (f) afficher({ id: Number(f.properties.id), ...position(e.point.x, e.point.y), epinglee: false });
        else if (infoRef.current) afficher(null);
      });
      cetteCarte.on("mouseout", () => {
        if (!infoRef.current?.epinglee) afficher(null);
      });
      cetteCarte.on("click", (e) => {
        const f = trouver(e.point.x, e.point.y);
        const action = actionClic(f ? Number(f.properties.id) : null, survolable(), reunionRef.current);
        if (action.type === "naviguer") routeurRef.current.push(action.href);
        else if (action.type === "epingler") afficher({ id: action.id, ...position(e.point.x, e.point.y), epinglee: true });
        else afficher(null);
      });
    }

    return () => {
      observateur.disconnect();
      suiviTaille?.disconnect();
      pret.current = false;
      carteRef.current = null;
      if (!enEchec) cetteCarte.remove();
    };
  }, [compacte, rayon, marge, afficher]);

  const zoom = (delta: number) => carteRef.current?.easeTo({ zoom: carteRef.current.getZoom() + delta, duration: 250 });
  const recentrer = () => carteRef.current?.fitBounds(EMPRISE_BURKINA, { padding: marge, duration: 250 });

  const choisie = info ? entites.find((e) => e.marche.market_id === info.id) : undefined;
  const gauche = info ? Math.max(8, Math.min(info.x - 144, Math.max(8, info.largeur - 296))) : 0;
  const dessous = info ? info.y < info.hauteur / 2 : true;

  if (indisponible) {
    return (
      <p role="status" className="rounded-lg border border-bordure bg-surface p-4 text-base">
        {compacte
          ? "L'aperçu de la carte ne peut pas s'afficher sur cet appareil."
          : "La carte ne peut pas s'afficher sur cet appareil\u00a0; la liste des marchés est affichée."}
      </p>
    );
  }

  return (
    <div ref={cadre} className="relative size-full min-h-[inherit] overflow-hidden rounded-lg border border-bordure">
      <div
        ref={conteneur}
        role="img"
        aria-label={resumeCarte(entites, libelleCereale, compacte)}
        // En ligne : la feuille de style de MapLibre impose `position: relative` à ce conteneur.
        style={{ position: "absolute", inset: 0 }}
      />
      {!compacte ? (
        <div className="absolute top-3 right-3 flex flex-col overflow-hidden rounded-md border border-bordure-forte bg-fond shadow-sm">
          <button
            type="button"
            onClick={() => zoom(0.8)}
            aria-label="Zoom avant"
            className="grid size-11 place-items-center hover:bg-surface"
          >
            <Plus aria-hidden="true" className="size-5" />
          </button>
          <button
            type="button"
            onClick={() => zoom(-0.8)}
            aria-label="Zoom arrière"
            className="grid size-11 place-items-center border-t border-bordure hover:bg-surface"
          >
            <Minus aria-hidden="true" className="size-5" />
          </button>
          <button
            type="button"
            onClick={recentrer}
            className="border-t border-bordure px-2 py-2 text-xs font-bold hover:bg-surface"
          >
            Burkina
          </button>
        </div>
      ) : null}
      {info && choisie ? (
        <div
          data-info-bulle
          style={{
            left: gauche,
            top: info.y + (dessous ? 18 : -18),
            transform: dessous ? undefined : "translateY(-100%)",
          }}
          className={`absolute z-10 w-72 max-w-[calc(100%-16px)] rounded-lg border border-bordure-forte bg-fond p-3 shadow-lg ${
            info.epinglee ? "" : "pointer-events-none"
          }`}
        >
          {info.epinglee ? (
            <button
              type="button"
              onClick={() => afficher(null)}
              aria-label="Fermer l'info-bulle"
              className="absolute top-1 right-1 grid size-9 place-items-center rounded-md hover:bg-surface"
            >
              <X aria-hidden="true" className="size-4" />
            </button>
          ) : null}
          <InfoBulleMarche
            entite={choisie}
            libelleCereale={libelleCereale}
            etat={etat}
            href={info.epinglee ? hrefMarche(choisie.marche.market_id, reunion) : undefined}
          />
        </div>
      ) : null}
    </div>
  );
}
