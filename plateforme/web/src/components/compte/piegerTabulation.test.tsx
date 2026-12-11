import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";
import { piegerTabulation } from "./DialogueSuppression";

function monter() {
  render(
    <div>
      <button>Avant</button>
      <div role="dialog" onKeyDown={piegerTabulation}>
        <button>Premier</button>
        <button>Dernier</button>
      </div>
      <button>Après</button>
    </div>,
  );
}

describe("piège de tabulation", () => {
  test("Tab sur le dernier élément revient au premier", async () => {
    monter();
    screen.getByText("Dernier").focus();
    await userEvent.tab();
    expect(screen.getByText("Premier")).toHaveFocus();
  });
  test("Maj+Tab sur le premier élément passe au dernier", async () => {
    monter();
    screen.getByText("Premier").focus();
    await userEvent.tab({ shift: true });
    expect(screen.getByText("Dernier")).toHaveFocus();
  });
  test("au milieu, la tabulation reste naturelle", async () => {
    monter();
    screen.getByText("Premier").focus();
    await userEvent.tab();
    expect(screen.getByText("Dernier")).toHaveFocus();
  });
});
