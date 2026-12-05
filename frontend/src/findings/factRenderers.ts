import type { ForkTarget, HangingPieceFacts, KnightForkFacts, MotifFacts } from "../api/types";
import type { Ply } from "../chess/notation";

/**
 * ADR 0007, "Evidence on the board": every fact the API can return has a renderer, which gives its label,
 * its value and the squares it marks on the board. A fact without a renderer is never shown, so no claim
 * can appear in the panel without something to point at. New fact types (#34) add their renderer here, in
 * the same PR; factRenderers.test.ts and the type check below enforce it.
 *
 * The facts depend on the finding's motif (ADR 0006), so there is one renderer map per motif, each checked
 * against its own facts type. The texts only say what the facts say (ADR 0003).
 */

export type MarkKind = "mistake" | "evidence";

export interface SquareMark {
  square: string;
  kind: MarkKind;
}

export interface FactContext {
  /** The played move followed by the evidence line, as played from the position before the mistake. */
  line: readonly Ply[];
}

export interface FactRenderer<F> {
  /** What the value measures; may depend on the line (see materialLost). */
  label: string | ((facts: F, context: FactContext) => string);
  value: (facts: F) => string | null;
  marks: (facts: F, context: FactContext) => SquareMark[];
  /** A short explanation of how the value is measured, shown under it. */
  hint?: (facts: F, context: FactContext) => string;
}

/** One renderer per fact of `F`, optional facts included. */
type RendererMap<F> = Record<keyof F, FactRenderer<F>>;

/**
 * ADR 0004, rule 2: when your move captures and the opponent's first reply recaptures on the same square,
 * the detector judges only the exchange on that square. Otherwise (rule 3) `materialLost` is how far your
 * line ends behind the engine's best line over the same number of moves, so it can be larger than the
 * piece itself (ADR 0004, "Consequences": rook for knight while the best line wins a pawn is 4).
 */
export function exchangeSquare(context: FactContext): string | null {
  const [played, reply] = context.line;
  if (!played || !reply) return null;
  return played.san.includes("x") && reply.to === played.to ? played.to : null;
}

const square = (value: string | null | undefined, kind: MarkKind): SquareMark[] =>
  value ? [{ square: value, kind }] : [];

const points = (value: number | null): string | null =>
  value === null ? null : `${String(value)} point${value === 1 ? "" : "s"}`;

const BEST_LINE_HINT =
  "How far your line ends behind the engine's best line over the same moves, in pawns (N, B = 3, R = 5, Q = 9). It includes what the best move would have won.";

/** "move 12" for White's move, "move 12…" for Black's (ply 1 is White's first move). */
function moveOfPly(ply: number): string {
  const moveNumber = Math.ceil(ply / 2);
  return ply % 2 === 1 ? `move ${String(moveNumber)}` : `move ${String(moveNumber)}…`;
}

export const HANGING_PIECE_RENDERERS = {
  movedPiece: {
    label: "You moved",
    value: (f) => f.movedPiece,
    marks: (f) => [...square(f.movedFrom, "mistake"), ...square(f.movedTo, "mistake")],
  },
  movedFrom: { label: "From", value: (f) => f.movedFrom, marks: (f) => square(f.movedFrom, "mistake") },
  movedTo: { label: "To", value: (f) => f.movedTo, marks: (f) => square(f.movedTo, "mistake") },
  piece: { label: "Piece lost", value: (f) => f.piece, marks: (f) => square(f.square, "evidence") },
  square: { label: "On", value: (f) => f.square, marks: (f) => square(f.square, "evidence") },
  capturedBy: {
    label: "Captured by",
    value: (f) => f.capturedBy,
    // The capturing piece: where the line's first move onto the lost piece's square starts.
    marks: (f, { line }) => {
      const capture = line.slice(1).find((ply) => ply.to === f.square);
      return [...square(capture?.from ?? null, "evidence"), ...square(f.square, "evidence")];
    },
  },
  materialLost: {
    label: (_f, context) => {
      const square = exchangeSquare(context);
      return square
        ? `Material lost in the exchange on ${square}`
        : "Material lost compared with the best move";
    },
    value: (f) => points(f.materialLost),
    marks: (f) => square(f.square, "evidence"),
    hint: (_f, context) =>
      exchangeSquare(context)
        ? "What you gave up on that square minus what you took back there, in pawns (N, B = 3, R = 5, Q = 9)."
        : BEST_LINE_HINT,
  },
  // ADR 0006, "Double counting": the loss follows from a knight fork allowed at that ply.
  consequenceOfPly: {
    label: "Follows from",
    value: (f) =>
      f.consequenceOfPly === undefined ? null : `the knight fork allowed at ${moveOfPly(f.consequenceOfPly)}`,
    marks: () => [],
  },
} satisfies RendererMap<HangingPieceFacts>;

/** "the queen on c3 (defended)"; a king is never called defended or undefended. */
export function describeTarget(target: ForkTarget): string {
  const where = target.square ? ` on ${target.square}` : "";
  const guard =
    target.piece === "king" || target.defended === null
      ? ""
      : target.defended
        ? " (defended)"
        : " (undefended)";
  return `the ${target.piece ?? "piece"}${where}${guard}`;
}

/** "a, b and c". */
function joinAnd(parts: string[]): string {
  return parts.length <= 1 ? parts.join("") : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1) ?? ""}`;
}

/** "The knight on e2 attacks the king on g1 and the queen on c3 (defended)". */
export function describeFork(facts: KnightForkFacts): string | null {
  if (!facts.targets || facts.targets.length === 0) return null;
  const knight = facts.forkSquare ? `The knight on ${facts.forkSquare}` : "The knight";
  return `${knight} attacks ${joinAnd(facts.targets.map(describeTarget))}`;
}

const FORK_TYPE_TEXT = {
  ROYAL: "The king and the queen",
  KING_AND_PIECE: "The king and another piece",
  TWO_PIECES: "Two pieces, not the king",
} as const;

function causeText(f: KnightForkFacts): string | null {
  const moved = f.movedPiece ?? "piece";
  const fork = f.forkSquare ?? "the fork square";
  switch (f.cause) {
    case "WALKED_INTO":
      return `The ${moved} you moved is one of the targets`;
    case "REMOVED_GUARD":
      return `Before your move, the ${moved} guarded ${fork}`;
    case "IGNORED_THREAT":
      return `The fork on ${fork} was already possible before your move`;
    // OTHER: the facts name no cause, so nothing is claimed.
    case "OTHER":
    case null:
      return null;
  }
}

export const KNIGHT_FORK_RENDERERS = {
  movedPiece: {
    label: "You moved",
    value: (f) => f.movedPiece,
    marks: (f) => [...square(f.movedFrom, "mistake"), ...square(f.movedTo, "mistake")],
  },
  movedFrom: { label: "From", value: (f) => f.movedFrom, marks: (f) => square(f.movedFrom, "mistake") },
  movedTo: { label: "To", value: (f) => f.movedTo, marks: (f) => square(f.movedTo, "mistake") },
  cause: { label: "What your move did", value: causeText, marks: () => [] },
  knightFrom: {
    label: "Knight from",
    value: (f) => f.knightFrom,
    marks: (f) => square(f.knightFrom, "evidence"),
  },
  forkSquare: {
    label: "Fork square",
    value: (f) => f.forkSquare,
    marks: (f) => square(f.forkSquare, "evidence"),
  },
  givesCheck: {
    label: "Check",
    value: (f) => (f.givesCheck === null ? null : f.givesCheck ? "The knight gives check" : "No check"),
    marks: () => [],
  },
  targets: {
    label: "Fork",
    value: describeFork,
    marks: (f) => (f.targets ?? []).flatMap((t) => square(t.square, "evidence")),
  },
  forkType: {
    label: "Fork type",
    value: (f) => (f.forkType === null ? null : FORK_TYPE_TEXT[f.forkType]),
    marks: () => [],
  },
  captured: {
    label: "The knight takes",
    value: (f) =>
      f.captured
        ? `the ${f.captured.piece ?? "piece"}${f.captured.square ? ` on ${f.captured.square}` : ""}`
        : null,
    marks: (f) => square(f.captured?.square, "evidence"),
  },
  capturePly: {
    label: "Taken with",
    value: (f) => (f.capturePly === null ? null : `evidence move ${String(f.capturePly)}`),
    marks: () => [],
  },
  // p1 never captures a piece (ADR 0006, rule 2), so the loss is always measured against the best line.
  materialLost: {
    label: "Material lost compared with the best move",
    value: (f) => points(f.materialLost),
    marks: (f) => square(f.captured?.square, "evidence"),
    hint: () => BEST_LINE_HINT,
  },
} satisfies RendererMap<KnightForkFacts>;

export interface RenderedFact {
  key: string;
  label: string;
  value: string;
  hint: string | null;
  marks: SquareMark[];
}

function render<F extends object>(renderers: RendererMap<F>, facts: F, context: FactContext): RenderedFact[] {
  return (Object.keys(renderers) as (keyof F & string)[]).flatMap((key) => {
    const renderer = renderers[key];
    const value = renderer.value(facts);
    if (value === null) return [];
    const label = typeof renderer.label === "function" ? renderer.label(facts, context) : renderer.label;
    const hint = renderer.hint ? renderer.hint(facts, context) : null;
    return [{ key, label, value, hint, marks: renderer.marks(facts, context) }];
  });
}

/** The facts to show, in renderer order, skipping those the detector did not report; read by motif. */
export function renderFacts(finding: MotifFacts, context: FactContext): RenderedFact[] {
  return finding.motif === "HANGING_PIECE"
    ? render(HANGING_PIECE_RENDERERS, finding.facts, context)
    : render(KNIGHT_FORK_RENDERERS, finding.facts, context);
}
