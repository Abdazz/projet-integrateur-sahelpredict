/**
 * Illustration du panneau de marque : le soleil-histogramme du logo, en grand.
 * Les barres sont les prix relevés mois après mois, l'horizon est le dernier mois publié,
 * la barre ocre qui dépasse est la prévision. Décorative : masquée aux lecteurs d'écran.
 * L'animation (croissance des barres, une seule fois) est dans globals.css et désactivée
 * par prefers-reduced-motion.
 */
const HAUTEURS = [58, 66, 62, 78, 72, 90, 84, 104, 96, 116, 108, 128];
const X0 = 28;
const PAS = 30;
const HORIZON = 232;

export function IllustrationHorizon() {
  return (
    <svg viewBox="0 0 440 260" className="h-auto w-full" aria-hidden="true" focusable="false">
      <path d="M118 232 A102 102 0 0 1 322 232 Z" fill="#ffffff" fillOpacity="0.07" />
      <path d="M150 232 A70 70 0 0 1 290 232 Z" fill="#ffffff" fillOpacity="0.07" />
      {HAUTEURS.map((h, i) => (
        <rect
          key={i}
          className="barre-prix"
          style={{ animationDelay: `${150 + i * 70}ms` }}
          x={X0 + i * PAS}
          y={HORIZON - 4 - h}
          width="16"
          height={h}
          rx="3"
          fill="#ffffff"
          fillOpacity="0.78"
        />
      ))}
      <rect
        className="barre-prix barre-prevision"
        style={{ animationDelay: `${150 + HAUTEURS.length * 70 + 250}ms` }}
        x={X0 + HAUTEURS.length * PAS}
        y={HORIZON - 4 - 158}
        width="16"
        height="158"
        rx="3"
        fill="var(--ocre)"
      />
      <line x1="12" y1={HORIZON} x2="428" y2={HORIZON} stroke="#ffffff" strokeOpacity="0.85" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}
