import { render, screen, within } from "@testing-library/react";
import { describe, expect, test, vi } from "vitest";

vi.mock("@/lib/api/client", () => ({ apiClient: { PUT: vi.fn(), DELETE: vi.fn() } }));

import { SelectionMois } from "./SelectionMois";

describe("SelectionMois : exports", () => {
  test("note PDF, Excel et CSV regroupés sous « Exporter », même quand la sélection est vide", () => {
    render(
      <SelectionMois moisReunion="2026-12" libelleMois="décembre 2026" elements={[]} lignes={[]} reference={false} reunion={null} />,
    );
    const groupe = screen.getByRole("group", { name: "Exporter" });
    expect(within(groupe).getAllByRole("link").map((l) => [l.getAttribute("aria-label"), l.getAttribute("href")])).toEqual([
      ["Exporter la sélection en Note PDF", "/api/v1/exports/2026-12/note.pdf"],
      ["Exporter la sélection au format Excel", "/api/v1/exports/2026-12/selection.xlsx"],
      ["Exporter la sélection au format CSV", "/api/v1/exports/2026-12/selection.csv"],
    ]);
    expect(within(groupe).getAllByRole("link").map((l) => l.textContent)).toEqual(["Note PDF", "Excel", "CSV"]);
  });
});
