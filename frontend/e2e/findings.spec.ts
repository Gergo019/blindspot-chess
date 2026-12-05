import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { board, expect, findingRow, openFindings, pieceOn, test } from "./fixtures";

/**
 * The findings screen against the real stack and the 20 demo games (#52). The demo data is fixed
 * (tools/demo-data, hanging-0.4 and knight-fork-0.1): 5 hanging-piece findings and 1 knight fork (#132),
 * newest first 18… Rb6, 12. Be2 (the fork), 11… Be7, 8… Bh3, 5. Qe2, 33… Rc3+. If a detector changes
 * those, regenerate the demo expectations with it.
 */

test("1. the blind-spot card reports both motifs with their sample size, a pattern only from 3 games", async ({
  page,
}) => {
  await openFindings(page);
  const card = page.getByRole("region", { name: "Your blind spot" });
  // Most games first: the hanging piece (5 games), then the knight fork (1 game).
  await expect(card.getByRole("listitem")).toHaveCount(2);
  const hanging = card.getByRole("listitem").nth(0);
  await expect(hanging).toContainText("Hanging piece");
  await expect(hanging).toContainText("in 5 of your last 20 rapid games");
  await expect(hanging).toContainText("A pattern: 3 or more games.");
  const fork = card.getByRole("listitem").nth(1);
  await expect(fork).toContainText("Allowed knight fork");
  await expect(fork).toContainText("in 1 of your last 20 rapid games");
  await expect(fork).toContainText("Below the pattern threshold of 3 games, so not a pattern yet.");
});

test("2. the list shows the 6 findings newest first; selecting changes the URL, reload and Back keep it", async ({
  page,
}) => {
  await openFindings(page);
  const list = page.getByRole("region", { name: /^Findings/ });
  await expect(list.getByRole("heading")).toHaveText("Findings (6)");
  const rows = list.getByRole("listitem");
  await expect(rows).toHaveCount(6);
  const order = ["18… Rb6", "12. Be2", "11… Be7", "8… Bh3", "5. Qe2", "33… Rc3+"];
  for (const [index, move] of order.entries()) await expect(rows.nth(index)).toContainText(move);

  // The newest finding is selected on arrival and is in the URL.
  await expect(page).toHaveURL(/\/findings\/\d+$/);
  const first = page.url();
  await expect(findingRow(page, "18… Rb6")).toHaveAttribute("aria-current", "true");

  await findingRow(page, "11… Be7").click();
  await expect(page.getByRole("heading", { name: "Hanging piece · 11… Be7" })).toBeVisible();
  await expect(page).not.toHaveURL(first);
  const second = page.url();

  await page.reload();
  await expect(page.getByRole("heading", { name: "Hanging piece · 11… Be7" })).toBeVisible();
  await expect(page).toHaveURL(second);
  await expect(findingRow(page, "11… Be7")).toHaveAttribute("aria-current", "true");

  await page.goBack();
  await expect(page).toHaveURL(first);
  await expect(page.getByRole("heading", { name: "Hanging piece · 18… Rb6" })).toBeVisible();
});

test("3. a deep link to a finding opens it directly", async ({ page }) => {
  const response = await page.request.get("/api/findings?size=50");
  const items = ((await response.json()) as { items: { id: number; played: { san: string } }[] }).items;
  const bh3 = items.find((item) => item.played.san === "Bh3");
  expect(bh3, "the demo finding 8… Bh3").toBeDefined();

  await page.goto(`/findings/${String(bh3?.id)}`);
  await expect(page.getByRole("heading", { name: "Hanging piece · 8… Bh3" })).toBeVisible();
  await expect(page).toHaveURL(`/findings/${String(bh3?.id)}`);
  await expect(findingRow(page, "8… Bh3")).toHaveAttribute("aria-current", "true");
});

test("4. chips and the arrow keys, Home and End step through the evidence line on the board", async ({
  page,
}) => {
  await openFindings(page);
  await expect(page.getByRole("heading", { name: "Hanging piece · 18… Rb6" })).toBeVisible();
  // The board caption is a live status; react-chessboard's drag library adds an empty one of its own.
  const caption = page.getByRole("status").filter({
    hasText: /^(Position before|After your move|Evidence move|The engine's best move|Position after)/,
  });

  // Before the mistake: the rook is still on b8, b6 is empty.
  await expect(caption).toHaveText("Position before your move 18… Rb6");
  await expect.poll(() => pieceOn(page, "b8")).toBe("bR");
  await expect.poll(() => pieceOn(page, "b6")).toBeNull();

  // A chip: after 19. Nxb6 the white knight stands on b6 and has left c4.
  const chips = page.getByRole("list", { name: "Your move and what follows" });
  await chips.getByRole("button", { name: "19. Nxb6" }).click();
  await expect(caption).toHaveText("Evidence move 1 of 6: 19. Nxb6");
  await expect(chips.getByRole("button", { name: "19. Nxb6" })).toHaveAttribute("aria-current", "step");
  await expect.poll(() => pieceOn(page, "b6")).toBe("wN");
  await expect.poll(() => pieceOn(page, "c4")).toBeNull();

  await page.keyboard.press("Home");
  await expect(caption).toHaveText("Position before your move 18… Rb6");
  await expect.poll(() => pieceOn(page, "b8")).toBe("bR");

  await page.keyboard.press("ArrowRight");
  await expect(caption).toHaveText("After your move 18… Rb6");
  await expect.poll(() => pieceOn(page, "b6")).toBe("bR");

  await page.keyboard.press("End");
  await expect(caption).toHaveText("Evidence move 6 of 6: 21… Qf6");
  await expect.poll(() => pieceOn(page, "f6")).toBe("bQ");

  await page.keyboard.press("ArrowLeft");
  await expect(caption).toHaveText("Evidence move 5 of 6: 21. Bf1");
  await expect.poll(() => pieceOn(page, "f1")).toBe("wB");
  // 20… Nd5 moved the knight off f6 earlier in the line, so f6 is empty until 21… Qf6.
  await expect.poll(() => pieceOn(page, "f6")).toBeNull();
  await expect.poll(() => pieceOn(page, "d5")).toBe("bN");
});

test("5. the best move is drawn on request, and a move-list click shows that position", async ({ page }) => {
  await openFindings(page);
  await expect(page.getByRole("heading", { name: "Hanging piece · 18… Rb6" })).toBeVisible();

  await page.getByRole("button", { name: "Show the best move" }).click();
  await expect(page.getByText("The engine's best move instead: 18… Nd4")).toBeVisible();
  await expect(board(page).locator('[data-arrow="c6d4"]')).toHaveAttribute("data-kind", "evidence");
  await expect.poll(() => pieceOn(page, "b8")).toBe("bR");

  const moves = page.getByRole("region", { name: "Moves" });
  await expect(moves.getByRole("button", { name: /^18… Rb6, Blunder, the finding$/ })).toBeVisible();
  await moves.getByRole("button", { name: /^19\. Nxb6,/ }).click();
  await expect(page.getByText("Position after 19. Nxb6")).toBeVisible();
  await expect(moves.getByRole("button", { name: /^19\. Nxb6,/ })).toHaveAttribute("aria-current", "step");
  await expect.poll(() => pieceOn(page, "b6")).toBe("wN");
});

/** The ring on a square of the board: "mistake", "evidence" or null (ADR 0007; the ring is an inner layer). */
function ringOn(page: Page, square: string): Promise<string | null> {
  return board(page)
    .locator(`[data-square="${square}"]`)
    .evaluate((el) =>
      el.innerHTML.includes("--mistake")
        ? "mistake"
        : el.innerHTML.includes("--evidence")
          ? "evidence"
          : null,
    );
}

test("6. the knight fork (#132): its facts in words, the line from the forking move, the rings, and axe", async ({
  page,
}) => {
  // Demo game 016gelpz: 12. Be2?? allows 12… Nxc2+ (taking a pawn), which forks the king on e1 and the rook on a1.
  await openFindings(page);
  await findingRow(page, "12. Be2").click();
  await expect(page.getByRole("heading", { name: "Allowed knight fork · 12. Be2" })).toBeVisible();
  await expect(findingRow(page, "12. Be2")).toContainText("Allowed knight fork: rook and king from c2");

  const fact = (label: string) =>
    page.locator(".facts__row").filter({ has: page.getByText(label, { exact: true }) });
  await expect(fact("What your move did")).toContainText(
    "The fork on c2 was already possible before your move",
  );
  await expect(fact("Fork")).toContainText(
    "The knight on c2 attacks the rook on a1 (undefended) and the king on e1",
  );
  await expect(fact("Check")).toContainText("The knight gives check");
  await expect(fact("Fork type")).toContainText("The king and another piece");
  await expect(fact("The knight takes")).toContainText("the rook on a1");
  await expect(fact("Material lost compared with the best move")).toContainText("5 points");

  // The evidence line starts with the forking move.
  const chips = page.getByRole("list", { name: "Your move and what follows" });
  await expect(chips.getByRole("button")).toHaveText([
    "12. Be2",
    "12… Nxc2+",
    "13. Kd2",
    "13… Nxa1",
    "14. Bd3",
  ]);
  const caption = page
    .getByRole("status")
    .filter({ hasText: /^(Position before|After your move|Evidence move)/ });

  // Before the move: your move in orange, the knight's squares and the targets in blue.
  await page.keyboard.press("Home");
  await expect(caption).toHaveText("Position before your move 12. Be2");
  await expect.poll(() => ringOn(page, "f1")).toBe("mistake");
  await expect.poll(() => ringOn(page, "e2")).toBe("mistake");
  for (const square of ["d4", "c2", "a1", "e1"])
    await expect.poll(() => ringOn(page, square)).toBe("evidence");

  // The forking move: the knight on c2, both targets ringed, and the caption says them in words.
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await expect(caption).toHaveText(
    "Evidence move 1 of 4: 12… Nxc2+. The knight on c2 attacks the rook on a1 (undefended) and the king on e1",
  );
  await expect.poll(() => pieceOn(page, "c2")).toBe("bN");
  for (const square of ["c2", "a1", "e1"]) await expect.poll(() => ringOn(page, square)).toBe("evidence");

  // The knight takes the rook: evidence move 3, as the facts say.
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("ArrowRight");
  await expect(caption).toHaveText("Evidence move 3 of 4: 13… Nxa1");
  await expect.poll(() => pieceOn(page, "a1")).toBe("bN");
  await page.keyboard.press("End");
  await expect(caption).toHaveText("Evidence move 4 of 4: 14. Bd3");

  // Back to the fork for axe, so its rings are part of the check.
  await chips.getByRole("button", { name: "12… Nxc2+" }).click();
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const serious = results.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${v.id} (${String(v.impact)}): ${v.help}`);
  expect(serious).toEqual([]);
});
