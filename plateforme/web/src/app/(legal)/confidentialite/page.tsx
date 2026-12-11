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
          <li>
            Le journal d&apos;audit : pour chaque connexion, demande d&apos;accès, opération sur un compte (validation,
            refus, désactivation, changement de rôle, suppression, réinitialisation du mot de passe) et chaque
            préparation, publication ou abandon de prévisions, le type d&apos;action, la date et l&apos;heure, le compte
            concerné (par son identifiant), la cible, quelques détails techniques (par exemple, pour une connexion
            échouée, le courriel saisi et le motif de l&apos;échec) et l&apos;adresse IP de l&apos;appareil. Seuls les
            administrateurs le consultent ; la page du journal affiche le nom et le courriel du compte tant qu&apos;il
            existe (l&apos;identifiant est résolu à l&apos;affichage, il n&apos;est pas copié dans l&apos;entrée).
          </li>
          <li>Vos sélections de marchés et vos notes, visibles de vous seul.</li>
          <li>
            Les marchés que vous suivez (par marché, pour les trois céréales), visibles de vous seul : ils servent à
            filtrer vos pages et à préparer le courriel de publication.
          </li>
          <li>
            Votre préférence de notification : recevoir ou non un courriel à chaque publication des prévisions.
            Elle est désactivée par défaut ; elle ne passe à « activée » que si vous la choisissez vous-même, depuis la
            page « Mon compte ». La date de son activation est conservée comme preuve de votre consentement ; elle est
            effacée dès que vous la désactivez ou que vous vous désabonnez.
          </li>
          <li>
            Le journal d&apos;envoi des courriels de publication : pour chaque courriel, le compte destinataire, la
            publication concernée, la date et l&apos;état de l&apos;envoi (envoyé, en attente, en échec ou ignoré). Le
            contenu du courriel n&apos;est jamais conservé. Le lien de désabonnement n&apos;est stocké que sous forme
            d&apos;empreinte (SHA-256), jamais en clair.
          </li>
        </ul>
        <p>Votre mot de passe n&apos;est jamais conservé en clair : seule une empreinte calculée est stockée.</p>
      </SectionTexte>

      <SectionTexte titre="Finalité">
        <p>
          Ces données servent uniquement à examiner votre demande d&apos;accès, à vous authentifier, à sécuriser le
          service, à conserver votre sélection de réunion et, si vous l&apos;avez demandé, à vous envoyer un courriel à
          chaque publication. Elles ne sont ni vendues ni utilisées à des fins
          publicitaires.
        </p>
        <p>
          Le journal d&apos;audit sert à la sécurité du service et à la traçabilité des publications : savoir qui a
          ouvert, modifié ou fermé un accès, et qui a publié quelles prévisions. Il n&apos;est utilisé à aucune autre fin.
        </p>
      </SectionTexte>

      <SectionTexte titre="Durée de conservation">
        <ul className="list-disc space-y-1.5 pl-6">
          <li>
            Données du compte : conservées tant que le compte existe. Une demande de suppression n&apos;efface rien
            automatiquement : elle est signalée aux administrateurs, qui suppriment le compte et ses sélections depuis
            l&apos;espace d&apos;administration. L&apos;équipe s&apos;engage à le faire dans les 30 jours suivant la
            demande.
          </li>
          <li>
            Demande d&apos;accès refusée : conservée 30 jours après le refus, puis compte supprimé par la tâche de purge lors de la première purge qui suit ces
            30 jours (courriel retiré du journal d&apos;audit et des tentatives, comme pour toute suppression).
          </li>
          <li>
            Journal des tentatives et journal d&apos;audit : 12 mois au plus. La tâche de purge, lancée par la
            commande <code>python -m taches.purger</code>, supprime aussi les demandes refusées depuis plus de 30 jours
            et les sessions expirées ; son exécution mensuelle automatique est à mettre en place avant toute ouverture.
          </li>
          <li>
            Journal d&apos;envoi des courriels de publication : 12 mois au plus, supprimé par la même tâche de purge.
            Il disparaît aussi avec le compte.
          </li>
          <li>
            Marchés suivis et préférence de notification : conservés tant que le compte existe, supprimés avec lui.
          </li>
          <li>
            Suppression d&apos;un compte : le courriel est retiré des entrées du journal d&apos;audit et des
            tentatives, et l&apos;entrée « Compte supprimé » ne garde que l&apos;identifiant du compte, qui ne désigne
            plus personne. Les autres entrées qui le mentionnent (date, action, adresse IP) ne se rattachent plus qu&apos;à
            cet identifiant et sont purgées au bout de 12 mois comme les autres.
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
          compte, depuis la page « Mon compte ». Vous pouvez aussi arrêter à tout moment les courriels de publication,
          depuis la page « Mon compte » (section « Notifications et marchés suivis ») ou par le lien présent dans chaque courriel. Pour les autres demandes, écrivez au contact indiqué ci-dessus.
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
