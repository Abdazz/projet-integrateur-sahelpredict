const NBSP = "\u00a0";

/** Lecture du tableau « Mois par mois » ; le seuil de l'événement « hausse réelle » est fourni par l'API. */
export function ExplicationMois({ seuilPct }: { seuilPct: number }) {
  return (
    <p className="max-w-3xl text-base leading-7">
      Les erreurs (MAE) sont en FCFA par kilogramme{NBSP}: plus elles sont basses, meilleure est la prévision. Une
      hausse réelle est un prix de plus de {`${seuilPct}${NBSP}%`} au-dessus du dernier prix publié à l&apos;origine. Un
      risque de hausse est juste s&apos;il a été signalé et que la hausse a eu lieu, manqué si la hausse a eu lieu sans
      signal{NBSP}; une fausse alerte est un signal sans hausse.
    </p>
  );
}
