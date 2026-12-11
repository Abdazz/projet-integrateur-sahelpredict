import { Encadre, PageTexte, SectionTexte } from "@/components/coquille/PageTexte";

export const metadata = { title: "Mentions légales" };

export default function MentionsLegales() {
  return (
    <PageTexte
      titre="Mentions légales"
      chapeau="SahelPredict est une plateforme de démonstration réalisée dans le cadre d'un projet de Master."
    >
      <Encadre>Démonstration : formalité auprès de l&apos;ARCOD à accomplir avant toute ouverture réelle des comptes.</Encadre>

      <SectionTexte titre="Éditeur">
        <p>
          La plateforme est éditée par l&apos;équipe SahelPredict, dans le cadre du projet intégrateur du Master 1
          Intelligence Artificielle (année 2025-2026) de l&apos;Université Aube Nouvelle (U-AUBEN), à Ouagadougou,
          Burkina Faso.
        </p>
        <p>Contact : à préciser avant la mise en ligne.</p>
      </SectionTexte>

      <SectionTexte titre="Nature du service">
        <p>
          SahelPredict propose une prévision, à trois et quatre mois, du prix de détail du mil, du sorgho et du maïs
          sur des marchés du Burkina Faso. Elle aide à préparer une réunion de programmation ; elle ne remplace pas le
          jugement de l&apos;analyste et ne formule aucune recommandation automatique.
        </p>
        <p>
          Les prévisions sont des estimations, accompagnées d&apos;un intervalle et de la valeur d&apos;une autre
          méthode. Leur fiabilité récente est affichée en permanence et détaillée dans la page Méthode.
        </p>
      </SectionTexte>

      <SectionTexte titre="Origine des données">
        <p>Source : PAM, Burkina Faso - Food Prices (HDX), licence CC BY-IGO.</p>
        <p>
          Les prix sont ceux publiés par le Programme alimentaire mondial (PAM). Ils ne reflètent ni les variations
          dans le mois ni les marchés non suivis. La région du Sahel n&apos;est pas couverte.
        </p>
      </SectionTexte>

      <SectionTexte titre="Hébergement et accès">
        <p>
          Cette version fonctionne en local pour la démonstration : elle n&apos;est pas hébergée publiquement. Les
          informations d&apos;hébergement seront ajoutées avant toute ouverture réelle du service.
        </p>
        <p>
          La diffusion est réservée aux acteurs de la sécurité alimentaire et de l&apos;action humanitaire dont la
          demande d&apos;accès a été validée.
        </p>
      </SectionTexte>

      <SectionTexte titre="Responsabilité">
        <p>
          L&apos;équipe s&apos;efforce de publier des informations exactes, sans garantie d&apos;exactitude ni de
          disponibilité. Toute décision de programmation reste de la responsabilité de l&apos;utilisateur.
        </p>
      </SectionTexte>
    </PageTexte>
  );
}
