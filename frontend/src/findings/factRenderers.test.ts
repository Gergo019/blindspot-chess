import type { HangingPieceFacts, KnightForkFacts } from "../api/types";
import { playLine } from "../chess/notation";
import { FACTS, FEN_BEFORE, FORK_FACTS, FORK_FEN } from "../test/mockApi";
import { HANGING_PIECE_RENDERERS, KNIGHT_FORK_RENDERERS, renderFacts } from "./factRenderers";

const line = playLine(FEN_BEFORE, ["f3e5", "d8g5", "e5f7", "g5g2"]);
const hanging = (facts: HangingPieceFacts) => ({ motif: "HANGING_PIECE" as const, facts });

describe("fact renderers (ADR 0007)", () => {
  it("has a renderer for every fact type the API returns", () => {
    // A complete facts object of each motif as the API can send it: adding a field to a type without a
    // renderer fails the type check (satisfies RendererMap<...>) and this test.
    const everyHangingFact: Required<HangingPieceFacts> = { ...FACTS, consequenceOfPly: 5 };
    expect(Object.keys(HANGING_PIECE_RENDERERS).sort()).toEqual(Object.keys(everyHangingFact).sort());
    const everyForkFact: Required<KnightForkFacts> = { ...FORK_FACTS };
    expect(Object.keys(KNIGHT_FORK_RENDERERS).sort()).toEqual(Object.keys(everyForkFact).sort());
  });

  it("marks a square on the board for every fact with a square", () => {
    const rendered = renderFacts(hanging(FACTS), { line });
    for (const fact of rendered.filter((f) => ["movedFrom", "movedTo", "square"].includes(f.key))) {
      expect(fact.marks.map((m) => m.square)).toContain(fact.value);
    }
    expect(rendered.find((f) => f.key === "movedFrom")?.marks).toEqual([{ square: "f3", kind: "mistake" }]);
    expect(rendered.find((f) => f.key === "capturedBy")?.marks).toEqual([
      { square: "g5", kind: "evidence" },
      { square: "g2", kind: "evidence" },
    ]);
  });

  it("skips facts the detector did not report, and never shows an unknown fact", () => {
    const partial = { ...FACTS, capturedBy: null, materialLost: null, mystery: "x" } as HangingPieceFacts;
    const keys = renderFacts(hanging(partial), { line }).map((f) => f.key);
    expect(keys).not.toContain("capturedBy");
    expect(keys).not.toContain("materialLost");
    expect(keys).not.toContain("mystery");
    // consequenceOfPly is left out of the JSON unless the loss follows from a knight fork.
    expect(keys).not.toContain("consequenceOfPly");
  });

  it("says what the material loss measures: against the best line, or in an exchange on the square", () => {
    // 4. Nxe5 is a capture, but the reply Qg5 does not recapture on e5: rule 3, against the best line.
    const best = renderFacts(hanging(FACTS), { line }).find((f) => f.key === "materialLost");
    expect(best?.label).toBe("Material lost compared with the best move");
    expect(best?.hint).toContain("includes what the best move would have won");

    // 3. Nxd5 exd5: the opponent recaptures on d5, so only the exchange on d5 is judged (rule 2).
    const exchangeLine = playLine("rnbqkbnr/ppp2ppp/4p3/3p4/4P3/2N5/PPPP1PPP/R1BQKBNR w KQkq - 0 3", [
      "c3d5",
      "e6d5",
    ]);
    const exchange = renderFacts(hanging({ ...FACTS, square: "d5", materialLost: 2 }), {
      line: exchangeLine,
    }).find((f) => f.key === "materialLost");
    expect(exchange?.label).toBe("Material lost in the exchange on d5");
    expect(exchange?.value).toBe("2 points");
  });

  it("names the fork a hanging piece follows from, by its move", () => {
    const facts = renderFacts(hanging({ ...FACTS, consequenceOfPly: 7 }), { line });
    expect(facts.find((f) => f.key === "consequenceOfPly")).toMatchObject({
      label: "Follows from",
      value: "the knight fork allowed at move 4",
      marks: [],
    });
  });
});

describe("knight-fork fact renderers (ADR 0006)", () => {
  // F2: 1. Qc3?? Ne2+ 2. Kh1 Nxc3 3. bxc3 Qf6.
  const forkLine = playLine(FORK_FEN, ["b3c3", "d4e2", "g1h1", "e2c3", "b2c3", "d8f6"]);
  const fork = (facts: KnightForkFacts) =>
    renderFacts({ motif: "ALLOWED_KNIGHT_FORK", facts }, { line: forkLine });
  const byKey = (facts: KnightForkFacts) => Object.fromEntries(fork(facts).map((f) => [f.key, f]));

  it("states each fact plainly, in a fixed order", () => {
    const rendered = fork(FORK_FACTS);
    expect(rendered.map((f) => [f.label, f.value])).toEqual([
      ["You moved", "queen"],
      ["From", "b3"],
      ["To", "c3"],
      ["What your move did", "The queen you moved is one of the targets"],
      ["Knight from", "d4"],
      ["Fork square", "e2"],
      ["Check", "The knight gives check"],
      ["Fork", "The knight on e2 attacks the king on g1 and the queen on c3 (defended)"],
      ["Fork type", "The king and the queen"],
      ["The knight takes", "the queen on c3"],
      ["Taken with", "evidence move 3"],
      ["Material lost compared with the best move", "7 points"],
    ]);
    expect(rendered.find((f) => f.key === "materialLost")?.hint).toContain("best line");
  });

  it("marks the knight's squares, every target and the captured piece as evidence, and your move as yours", () => {
    const facts = byKey(FORK_FACTS);
    expect(facts["knightFrom"]?.marks).toEqual([{ square: "d4", kind: "evidence" }]);
    expect(facts["forkSquare"]?.marks).toEqual([{ square: "e2", kind: "evidence" }]);
    expect(facts["targets"]?.marks).toEqual([
      { square: "g1", kind: "evidence" },
      { square: "c3", kind: "evidence" },
    ]);
    expect(facts["captured"]?.marks).toEqual([{ square: "c3", kind: "evidence" }]);
    expect(facts["movedPiece"]?.marks).toEqual([
      { square: "b3", kind: "mistake" },
      { square: "c3", kind: "mistake" },
    ]);
  });

  it("words every cause, fork type and target only from the facts, and claims nothing for OTHER", () => {
    expect(byKey({ ...FORK_FACTS, cause: "REMOVED_GUARD" })["cause"]?.value).toBe(
      "Before your move, the queen guarded e2",
    );
    expect(byKey({ ...FORK_FACTS, cause: "IGNORED_THREAT" })["cause"]?.value).toBe(
      "The fork on e2 was already possible before your move",
    );
    expect(byKey({ ...FORK_FACTS, cause: "OTHER" })["cause"]).toBeUndefined();
    expect(byKey({ ...FORK_FACTS, forkType: "KING_AND_PIECE" })["forkType"]?.value).toBe(
      "The king and another piece",
    );
    expect(byKey({ ...FORK_FACTS, forkType: "TWO_PIECES" })["forkType"]?.value).toBe(
      "Two pieces, not the king",
    );
    expect(byKey({ ...FORK_FACTS, givesCheck: false })["givesCheck"]?.value).toBe("No check");

    const twoRooks = byKey({
      ...FORK_FACTS,
      givesCheck: false,
      targets: [
        { piece: "rook", square: "a1", defended: true },
        { piece: "rook", square: "e1", defended: false },
        { piece: "bishop", square: "c1", defended: false },
      ],
    });
    expect(twoRooks["targets"]?.value).toBe(
      "The knight on e2 attacks the rook on a1 (defended), the rook on e1 (undefended) and the bishop on c1 (undefended)",
    );
  });

  it("skips fork facts the finding does not have", () => {
    const keys = fork({ ...FORK_FACTS, targets: null, captured: null, capturePly: null, cause: null }).map(
      (f) => f.key,
    );
    expect(keys).not.toContain("targets");
    expect(keys).not.toContain("captured");
    expect(keys).not.toContain("capturePly");
    expect(keys).not.toContain("cause");
    expect(keys).toContain("forkSquare");
  });
});
