import Image from "next/image";

/**
 * Logo horizontal. Les deux variantes sont dans le HTML ; la feuille de style
 * (globals.css) masque celle qui ne convient pas au thème : pas de décalage de mise en page.
 * Hauteur minimale conseillée : 28 px ; en dessous de 40 px de large, utiliser le symbole petit.
 */
export function Logo({ hauteur = 36, className = "" }: { hauteur?: number; className?: string }) {
  const largeur = Math.round((hauteur * 258.1) / 48);
  return (
    <>
      <Image
        src="/logo/logo_horizontal_clair.svg"
        alt="SahelPredict"
        width={largeur}
        height={hauteur}
        unoptimized
        priority
        className={`logo-clair ${className}`}
      />
      <Image
        src="/logo/logo_horizontal_sombre.svg"
        alt="SahelPredict"
        width={largeur}
        height={hauteur}
        unoptimized
        priority
        className={`logo-sombre ${className}`}
      />
    </>
  );
}
