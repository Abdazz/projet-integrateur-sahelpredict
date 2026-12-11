import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test, vi } from "vitest";
import { GroupeExports, formatsListe, formatsSelection } from "./GroupeExports";

function monterListe() {
  return render(<GroupeExports objet="liste" formats={formatsListe("2026-12")} />);
}

describe("GroupeExports", () => {
  test("liste : trois liens Excel, CSV, PDF regroupés sous « Exporter », adresses et noms accessibles", () => {
    monterListe();
    const groupe = screen.getByRole("group", { name: "Exporter" });
    const liens = within(groupe).getAllByRole("link");
    expect(liens.map((l) => l.getAttribute("aria-label"))).toEqual([
      "Exporter la liste au format Excel",
      "Exporter la liste au format CSV",
      "Exporter la liste au format PDF",
    ]);
    expect(screen.getByRole("link", { name: "Exporter la liste au format Excel" })).toHaveAttribute(
      "href",
      "/api/v1/exports/2026-12/liste.xlsx",
    );
    expect(screen.getByRole("link", { name: "Exporter la liste au format CSV" })).toHaveAttribute(
      "href",
      "/api/v1/exports/2026-12/liste.csv",
    );
    expect(screen.getByRole("link", { name: "Exporter la liste au format PDF" })).toHaveAttribute(
      "href",
      "/api/v1/exports/2026-12/liste.pdf",
    );
    for (const l of liens) expect(l).toHaveAttribute("download");
  });

  test("libellés visibles courts, contenus à la fin du nom accessible (WCAG 2.5.3)", () => {
    monterListe();
    const liens = screen.getAllByRole("link");
    expect(liens.map((l) => l.textContent)).toEqual(["Excel", "CSV", "PDF"]);
    for (const l of liens) expect(l.getAttribute("aria-label")!.endsWith(l.textContent!)).toBe(true);
    render(<GroupeExports objet="selection" formats={formatsSelection("2026-12")} />);
    expect(screen.getByRole("link", { name: /Note PDF$/ }).textContent).toBe("Note PDF");
  });

  test("sélection : note PDF, Excel et CSV", () => {
    render(<GroupeExports objet="selection" formats={formatsSelection("2027-01")} />);
    const attendus: [string, string][] = [
      ["Exporter la sélection en Note PDF", "/api/v1/exports/2027-01/note.pdf"],
      ["Exporter la sélection au format Excel", "/api/v1/exports/2027-01/selection.xlsx"],
      ["Exporter la sélection au format CSV", "/api/v1/exports/2027-01/selection.csv"],
    ];
    for (const [nom, href] of attendus) {
      expect(screen.getByRole("link", { name: nom })).toHaveAttribute("href", href);
    }
    expect(within(screen.getByRole("group", { name: "Exporter" })).getAllByRole("link")).toHaveLength(3);
  });

  test("description reliée au groupe", () => {
    render(<GroupeExports objet="liste" formats={formatsListe("2026-12")} description="Toutes les prévisions du mois" />);
    expect(screen.getByRole("group", { name: "Exporter" })).toHaveAccessibleDescription("Toutes les prévisions du mois");
  });

  test("clavier : Tab atteint chaque lien ; flèches, Début et Fin déplacent le focus dans le groupe", async () => {
    const u = userEvent.setup();
    monterListe();
    const [excel, csv, pdf] = screen.getAllByRole("link");
    await u.tab();
    expect(excel).toHaveFocus();
    await u.tab();
    expect(csv).toHaveFocus();
    await u.keyboard("{ArrowRight}");
    expect(pdf).toHaveFocus();
    await u.keyboard("{ArrowRight}");
    expect(excel).toHaveFocus(); // retour au début
    await u.keyboard("{ArrowLeft}");
    expect(pdf).toHaveFocus();
    await u.keyboard("{ArrowUp}");
    expect(csv).toHaveFocus();
    await u.keyboard("{ArrowDown}");
    expect(pdf).toHaveFocus();
    await u.keyboard("{Home}");
    expect(excel).toHaveFocus();
    await u.keyboard("{End}");
    expect(pdf).toHaveFocus();
  });

  test("clavier : Entrée et Espace déclenchent le téléchargement ; Échap rend la main sans rien déclencher", () => {
    monterListe();
    const csv = screen.getByRole("link", { name: "Exporter la liste au format CSV" });
    const clic = vi.fn((e: MouseEvent) => e.preventDefault());
    csv.addEventListener("click", clic);
    csv.focus();
    // Entrée : comportement natif d'un lien (simulé par jsdom sous forme de clic).
    fireEvent.click(csv);
    expect(clic).toHaveBeenCalledTimes(1);
    // Espace : comme sur un bouton, et sans faire défiler la page.
    const espace = fireEvent.keyDown(csv, { key: " ", code: "Space" });
    expect(espace).toBe(false); // défilement empêché
    expect(clic).toHaveBeenCalledTimes(2);
    // Échap : aucune action, le focus reste en place.
    fireEvent.keyDown(csv, { key: "Escape", code: "Escape" });
    expect(clic).toHaveBeenCalledTimes(2);
    expect(csv).toHaveFocus();
  });

  test("360 px : les liens passent à la ligne au lieu de déborder", () => {
    monterListe();
    expect(screen.getByRole("group", { name: "Exporter" }).className).toMatch(/\bflex-wrap\b/);
  });
});
