import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  // Pas d'en-tête X-Powered-By (les autres en-têtes de sécurité sont posés par Caddy, voir plateforme/caddy).
  poweredByHeader: false,
  async headers() {
    return [
      {
        // Le jeton de réinitialisation ou de désabonnement est dans l'adresse : ne jamais le transmettre en référent.
        source: "/:page(reinitialiser|desabonnement)",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "Cache-Control", value: "no-store" },
        ],
      },
    ];
  },
  // Relais /api pour le développement sans Docker (`next dev`). Dans la pile Docker, le navigateur
  // n'atteint jamais ce relais : Caddy envoie /api/* directement à l'API, avec l'adresse réelle du client.
  async rewrites() {
    return [
      {
        source: "/api/:chemin*",
        destination: `${process.env.SAHELPREDICT_API_INTERNE ?? "http://localhost:8000"}/api/:chemin*`,
      },
    ];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
