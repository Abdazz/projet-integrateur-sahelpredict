"use client";

import { Map as MapLibre, setWorkerUrl, type StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Minus, Plus, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  EMPRISE_BURKINA,
  hrefMarche,
  ICONE_AUCUNE,
  lirePalette,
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
  const t = 48;
  const c = document.createElement("canvas");
  c.width = c.height = t;
  const g = c.getContext("2d")!;
  g.fillStyle = couleur;
  g.beginPath();
  if (forme === "stable") g.arc(t / 2, t / 2, 8, 0, Math.PI * 2);
  else if (forme === "haut") {
    g.moveTo(t / 2, 11);
    g.lineTo(t / 2 + 12, t - 13);
    g.lineTo(t / 2 - 12, t - 13);
  } else {
    g.moveTo(t / 2, t - 11);
    g.lineTo(t / 2 + 12, 13);
    g.lineTo(t / 2 - 12, 13);
  }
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
        id: "marches-anneau",
        type: "circle",
        source: "marches",
        filter: ["==", ["get", "alerte"], true],
        paint: {
          "circle-radius": rayon + 5,
          "circle-opacity": 0,
          "circle-stroke-color": p.alerte,
          "circle-stroke-width": compacte ? 2 : 3,
        },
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
          "circle-stroke-width": 2,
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
          "circle-stroke-color": p.fond,
          "circle-stroke-width": 1.5,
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
          "icon-size": compacte ? 0.6 : 0.95,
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
  carte.setPaintProperty("marches", "circle-stroke-color", p.fond);
  carte.setPaintProperty("marches-choix", "circle-stroke-color", p.texte);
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
  /** Appelé si WebGL est absent : la page ouvre alors la liste. */
  onIndisponible?: () => void;
}) {
  const routeur = useRouter();
  const conteneur = useRef<HTMLDivElement>(null);
  const carteRef = useRef<MapLibre | null>(null);
  const pret = useRef(false);
  const entitesRef = useRef(entites);
  const [info, setInfo] = useState<Info | null>(null);
  const [indisponible, setIndisponible] = useState(false);
  const infoRef = useRef<Info | null>(null);
  const rayon = compacte ? 6 : 11;

  const afficher = useCallback((suivante: Info | null) => {
    infoRef.current = suivante;
    setInfo(suivante);
    const carte = carteRef.current;
    if (carte && pret.current) {
      carte.setFilter("marches-choix", ["==", ["get", "id"], suivante?.id ?? -1]);
    }
  }, []);

  // Données : relues à chaque changement de céréale ou de lignes.
  useEffect(() => {
    entitesRef.current = entites;
    const carte = carteRef.current;
    if (!carte || !pret.current) return;
    const source = carte.getSource("marches");
    if (source && "setData" in source) {
      (source as { setData: (d: unknown) => void }).setData(versGeoJSON(entites, lirePalette(document.documentElement)));
    }
    afficher(null);
  }, [entites, afficher]);

  useEffect(() => {
    const hote = conteneur.current;
    if (!hote) return;
    let carte: MapLibre;
    try {
      setWorkerUrl(URL_WORKER);
      const palette = lirePalette(document.documentElement);
      carte = new MapLibre({
        container: hote,
        style: construireStyle(palette, versGeoJSON(entitesRef.current, palette), rayon, compacte),
        bounds: EMPRISE_BURKINA,
        fitBoundsOptions: { padding: compacte ? 8 : 24 },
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
          "CooperativeGesturesHandler.MacHelpText": "⌘ + molette pour zoomer la carte",
          "CooperativeGesturesHandler.MobileHelpText": "Deux doigts pour déplacer la carte",
        },
      });
    } catch {
      // WebGL absent : on le signale après l'effet (pas de mise à jour d'état synchrone dans l'effet).
      queueMicrotask(() => {
        setIndisponible(true);
        onIndisponible?.();
      });
      return;
    }
    carteRef.current = carte;
    // Le canevas est décoratif pour les technologies d'assistance : la liste prend le relais.
    const canevas = carte.getCanvas();
    canevas.setAttribute("tabindex", "-1");
    canevas.setAttribute("aria-hidden", "true");
    canevas.removeAttribute("role");
    canevas.removeAttribute("aria-label");

    const peindre = () => {
      const p = lirePalette(document.documentElement);
      appliquerCouleurs(carte, p);
      const source = carte.getSource("marches");
      if (source && "setData" in source) {
        (source as { setData: (d: unknown) => void }).setData(versGeoJSON(entitesRef.current, p));
      }
    };

    // Les icônes de direction sont créées à la demande (avant le premier dessin des marqueurs).
    carte.setMissingStyleImageResolver((id) => {
      if (/^sens-(haut|bas|stable)-(claire|sombre)$/.test(id) && !carte.hasImage(id)) {
        const [, forme, suffixe] = id.split("-");
        carte.addImage(id, dessinerIcone(forme as "haut" | "bas" | "stable", suffixe === "claire" ? TEXTE_CLAIR : TEXTE_SOMBRE), {
          pixelRatio: 2,
        });
      }
    });
    carte.on("load", () => {
      pret.current = true;
      const minimum = carte.getZoom() - 0.4;
      carte.setMinZoom(minimum);
      carte.setMaxZoom(9);
    });
    carte.on("error", () => {
      // Contour absent ou réseau coupé : les marchés restent dessinés ; rien à signaler à l'utilisateur.
    });

    // Changement de thème : la classe `dark` de <html> change, les variables CSS avec elle.
    const observateur = new MutationObserver(() => pret.current && peindre());
    observateur.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });

    if (!compacte) {
      const puce = window.matchMedia("(hover: hover) and (pointer: fine)");
      const position = (x: number, y: number) => ({
        x,
        y,
        largeur: hote.clientWidth,
        hauteur: hote.clientHeight,
      });
      const trouver = (x: number, y: number) =>
        carte.queryRenderedFeatures([[x - 12, y - 12], [x + 12, y + 12]], { layers: COUCHES })[0];

      carte.on("mousemove", (e) => {
        if (!puce.matches || infoRef.current?.epinglee) return;
        const f = trouver(e.point.x, e.point.y);
        carte.getCanvas().style.cursor = f ? "pointer" : "";
        if (f) afficher({ id: Number(f.properties.id), ...position(e.point.x, e.point.y), epinglee: false });
        else if (infoRef.current) afficher(null);
      });
      carte.on("mouseout", () => {
        if (!infoRef.current?.epinglee) afficher(null);
      });
      carte.on("click", (e) => {
        const f = trouver(e.point.x, e.point.y);
        if (!f) return afficher(null);
        const id = Number(f.properties.id);
        if (puce.matches) routeur.push(hrefMarche(id, reunion));
        else afficher({ id, ...position(e.point.x, e.point.y), epinglee: true });
      });
    }

    return () => {
      observateur.disconnect();
      pret.current = false;
      carteRef.current = null;
      carte.remove();
    };
    // La carte est créée une fois ; données et thème sont relus par les effets et l'observateur.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [compacte, rayon]);

  const zoom = (delta: number) => carteRef.current?.easeTo({ zoom: carteRef.current.getZoom() + delta, duration: 250 });
  const recentrer = () =>
    carteRef.current?.fitBounds(EMPRISE_BURKINA, { padding: 24, duration: 250 });

  const choisie = info ? entites.find((e) => e.marche.market_id === info.id) : undefined;
  const gauche = info ? Math.max(8, Math.min(info.x - 144, Math.max(8, info.largeur - 296))) : 0;
  const dessous = info ? info.y < info.hauteur / 2 : true;

  if (indisponible) {
    return (
      <p role="status" className="rounded-lg border border-bordure bg-surface p-4 text-base">
        La carte ne peut pas s&apos;afficher sur cet appareil (WebGL indisponible). Utilisez la liste des marchés.
      </p>
    );
  }

  return (
    <div className="relative size-full min-h-[inherit] overflow-hidden rounded-lg border border-bordure">
      <div
        ref={conteneur}
        role="img"
        aria-label={resumeCarte(entites, libelleCereale)}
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
