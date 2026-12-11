import { NextResponse, type NextRequest } from "next/server";
import { COOKIE_SESSION, cheminDeConnexion, estCheminPublic } from "@/lib/acces";

/**
 * Interception des requêtes (Next.js 16 : `proxy`, ex-`middleware`).
 * Toute page sauf les pages publiques exige le cookie de session ; la validité
 * réelle de la session est vérifiée par l'API (401 puis redirection côté serveur).
 */
export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const chemin = `${pathname}${search}`;

  if (!estCheminPublic(pathname) && !request.cookies.has(COOKIE_SESSION)) {
    return NextResponse.redirect(
      new URL(cheminDeConnexion(chemin), request.url),
    );
  }

  // Transmet le chemin demandé aux composants serveur (redirection 401 de apiServeur).
  const entetes = new Headers(request.headers);
  entetes.set("x-chemin", chemin);
  return NextResponse.next({ request: { headers: entetes } });
}

export const config = {
  // Exclut le relais /api, les ressources statiques et les logos.
  matcher: [
    "/((?!api(?:/|$)|_next/static|_next/image|logo/|icon\\.png|favicon\\.ico|.*\\.(?:png|svg|jpg|jpeg|webp|ico|woff2?)$).*)",
  ],
};
