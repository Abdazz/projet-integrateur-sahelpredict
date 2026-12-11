import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { FiltresComptes } from "./FiltresComptes";
import { PaginationComptes } from "./PaginationComptes";

const compteurs = { en_attente: 3, actif: 10, desactive: 1, refuse: 2, suppression_demandee: 4 };

describe("FiltresComptes", () => {
  test("onglets avec compteurs, onglet courant marqué", () => {
    render(<FiltresComptes parametres={{ statut: "en_attente", suppression: false, recherche: "", page: 2 }} compteurs={compteurs} />);
    const courant = screen.getByRole("link", { name: "En attente (3)" });
    expect(courant).toHaveAttribute("aria-current", "page");
    expect(courant).toHaveAttribute("href", "/admin/comptes?statut=en_attente");
    expect(screen.getByRole("link", { name: "Tous (16)" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("link", { name: "Suppressions demandées (4)" })).toHaveAttribute(
      "href",
      "/admin/comptes?suppression_demandee=true",
    );
  });

  test("la recherche est conservée dans les onglets et le formulaire GET garde le statut", () => {
    const { container } = render(
      <FiltresComptes parametres={{ statut: "actif", suppression: false, recherche: "awa", page: 1 }} compteurs={compteurs} />,
    );
    expect(screen.getByRole("link", { name: "Refusés (2)" })).toHaveAttribute("href", "/admin/comptes?statut=refuse&recherche=awa");
    expect(screen.getByRole("searchbox")).toHaveValue("awa");
    expect(container.querySelector('form[method="get"] input[name="statut"]')).toHaveAttribute("value", "actif");
    expect(screen.getByRole("link", { name: "Effacer la recherche" })).toHaveAttribute("href", "/admin/comptes?statut=actif");
  });
});

describe("PaginationComptes", () => {
  test("liens précédente et suivante conservent les critères", () => {
    render(<PaginationComptes parametres={{ statut: "actif", suppression: false, recherche: "a", page: 2 }} total={60} parPage={25} />);
    expect(screen.getByText("Page 2 sur 3")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Page précédente" })).toHaveAttribute("href", "/admin/comptes?statut=actif&recherche=a");
    expect(screen.getByRole("link", { name: "Page suivante" })).toHaveAttribute("href", "/admin/comptes?statut=actif&recherche=a&page=3");
  });
  test("une seule page : aucun lien", () => {
    render(<PaginationComptes parametres={{ suppression: false, recherche: "", page: 1 }} total={5} parPage={25} />);
    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });
});
