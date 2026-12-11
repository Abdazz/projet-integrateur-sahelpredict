import { Encadre, PageTexte, SectionTexte } from "@/components/coquille/PageTexte";

export const metadata = { title: "Confidentialité" };

export default function Confidentialite() {
  return (
    <PageTexte
      titre="Confidentialité et données personnelles"
      chapeau="Cette page décrit les données personnelles traitées par SahelPredict, pourquoi, et comment exercer vos droits."
    >
      <Encadre>Démonstration : formalité auprès de l&apos;ARCOD à accomplir avant toute ouverture réelle des comptes.</Encadre>

      <SectionTexte titre="Responsable du traitement">
        <p>
          L&apos;équipe SahelPredict, Université Aube Nouvelle (U-AUBEN), Ouagadougou, dans le cadre d&apos;un projet de
          Master 1 Intelligence Artificielle (2025-2026). Contact : à préciser avant la mise en ligne.
        </p>
      </SectionTexte>

      <SectionTexte titre="Données traitées">
        <ul className="list-disc space-y-1.5 pl-6">
          <li>Votre nom, votre organisation et votre fonction, saisis dans la demande d&apos;accès.</li>
          <li>Votre adresse de courriel, qui sert d&apos;identifiant de connexion.</li>
          <li>Le motif de votre demande d&apos;accès.</li>
          <li>
            Le journal des tentatives de connexion, de demande d&apos;accès et de réinitialisation du mot de passe
            (date, adresse IP de votre appareil, courriel saisi, résultat), utilisé pour limiter les tentatives abusives.
          </li>
          <li>Vos sélections de marchés et vos notes, visibles de vous seul.</li>
        </ul>
        <p>Votre mot de passe n&apos;est jamais conservé en clair : seule une empreinte calculée est stockée.</p>
      </SectionTexte>

      <SectionTexte titre="Finalité">
        <p>
          Ces données servent uniquement à examiner votre demande d&apos;accès, à vous authentifier, à sécuriser le
          service et à conserver votre sélection de réunion. Elles ne sont ni vendues ni utilisées à des fins
          publicitaires.
        </p>
      </SectionTexte>

      <SectionTexte titre="Durée de conservation">
        <ul className="list-disc space-y-1.5 pl-6">
          <li>
            Données du compte : conservées tant que le compte est actif, puis supprimées dans les 30 jours suivant une
            demande de suppression.
          </li>
          <li>Demande d&apos;accès refusée : données supprimées dans les 30 jours suivant le refus.</li>
          <li>
            Journal des tentatives : 12 mois au plus. Une tâche de purge supprime les entrées plus anciennes et les
            sessions expirées ; son exécution mensuelle automatique est à mettre en place avant toute ouverture.
          </li>
        </ul>
        <p className="font-bold">Ces durées sont une proposition de l&apos;équipe, à valider.</p>
      </SectionTexte>

      <SectionTexte titre="Vos droits">
        <p>
          Au titre de la loi n° 037-2026/ALP, vous disposez d&apos;un droit d&apos;accès, de rectification, de
          suppression et de portabilité de vos données.
        </p>
        <p>
          Vous pouvez modifier votre nom, votre organisation et votre fonction, ou demander la suppression de votre
          compte, depuis la page « Mon compte ». Pour les autres demandes, écrivez au contact indiqué ci-dessus.
        </p>
      </SectionTexte>

      <SectionTexte titre="Autorité de contrôle">
        <p>
          L&apos;autorité de contrôle est l&apos;ARCOD. Vous pouvez lui adresser une réclamation si vous estimez que vos
          droits ne sont pas respectés.
        </p>
      </SectionTexte>
    </PageTexte>
  );
}
