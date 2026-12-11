import { render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { describe, expect, test } from "vitest";
import { MessageConfirmation } from "./MessageErreur";

describe("MessageConfirmation", () => {
  test("la région role=status est rendue vide d'abord (annonce fiable), puis remplie", () => {
    const html = renderToString(<MessageConfirmation titre="Fait">Texte</MessageConfirmation>);
    expect(html).toContain('role="status"');
    expect(html).not.toContain("Fait");
    render(<MessageConfirmation titre="Fait">Texte</MessageConfirmation>);
    expect(screen.getByRole("status")).toHaveTextContent("FaitTexte");
  });
});
