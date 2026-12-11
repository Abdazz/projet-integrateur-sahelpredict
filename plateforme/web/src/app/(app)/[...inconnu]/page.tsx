import { notFound } from "next/navigation";

/**
 * Toute adresse inconnue de l'application répond 404 dans la coquille, comme l'espace d'administration
 * pour un compte non administrateur : un analyste connecté ne peut pas distinguer `/admin` d'une adresse
 * qui n'existe pas. Les routes statiques et dynamiques plus précises restent prioritaires.
 */
export default function AdresseInconnue(): never {
  notFound();
}
