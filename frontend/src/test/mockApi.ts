import { vi } from "vitest";
import type {
  FindingDetail,
  FindingSummary,
  GameMoves,
  HangingPieceFacts,
  KnightForkFacts,
  Journey,
  Lesson,
  LessonAnswer,
  LessonItem,
  LessonSummary,
  Page,
  PatternReport,
} from "../api/types";

/**
 * A mocked API for component tests (#24). The fixture is a real short game, so SAN is what chess.js
 * derives: 1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4 4. Nxe5? (the user's blunder, ply 7) Qg5, after which the queen
 * attacks the knight on e5 and the pawn on g2. Evidence line: 4… Qg5 5. Nxf7 Qxg2, so the facts say the pawn
 * on g2 is lost to the queen.
 */

export const FEN_BEFORE = "r1bqkbnr/pppp1ppp/8/4p3/2BnP3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4";

export const GAME = {
  id: 7,
  lichessId: "abcd1234",
  lichessUrl: "https://lichess.org/abcd1234",
  playedAt: "2026-11-01T18:00:00Z",
  userColor: "WHITE" as const,
  result: "LOSS" as const,
  timeControl: "600+0",
  opponentName: "rival",
  opponentRating: 1500,
  userRating: 1480,
  openingEco: "C50",
  openingName: "Italian Game",
};

export const FACTS: HangingPieceFacts = {
  piece: "pawn",
  square: "g2",
  capturedBy: "queen",
  materialLost: 1,
  movedPiece: "knight",
  movedFrom: "f3",
  movedTo: "e5",
};

type HangingSummary = Extract<FindingSummary, { motif: "HANGING_PIECE" }>;
type HangingDetail = Extract<FindingDetail, { motif: "HANGING_PIECE" }>;

export function summary(id: number, overrides: Partial<HangingSummary> = {}): FindingSummary {
  return {
    id,
    motif: "HANGING_PIECE",
    ply: 7,
    moveNumber: 4,
    side: "WHITE",
    played: { uci: "f3e5", san: "Nxe5" },
    facts: FACTS,
    detectorVersion: "hanging-0.4",
    game: GAME,
    ...overrides,
  };
}

export function detail(id: number, overrides: Partial<HangingDetail> = {}): FindingDetail {
  return {
    id,
    motif: "HANGING_PIECE",
    ply: 7,
    moveNumber: 4,
    side: "WHITE",
    fenBefore: FEN_BEFORE,
    played: { uci: "f3e5", san: "Nxe5" },
    best: { uci: "f3d4", san: null },
    evidenceLineUci: ["d8g5", "e5f7", "g5g2"],
    facts: FACTS,
    classification: "BLUNDER",
    detectorVersion: "hanging-0.4",
    engine: { version: "Stockfish 19", depth: 16, threads: 1, hashMb: 64 },
    game: GAME,
    explanation: null,
    ...overrides,
  };
}

/**
 * A knight-fork finding: F2 of ADR 0006 ("Verification"), as the engine confirmed it. White to move plays
 * 1. Qc3?? and 1… Ne2+ forks the king on g1 and the queen on c3; after 2. Kh1 Nxc3 3. bxc3 Qf6 White has
 * lost the queen for the knight, 7 points behind the best line 1. Qxb7. Facts as ADR 0006's table defines.
 */
export const FORK_FEN = "r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP3PBP/R4RK1 w - - 0 1";

/** The fork's game. F2 is a set-up position, not a game from the start, so its move list is empty. */
export const FORK_GAME = {
  ...GAME,
  id: 8,
  lichessId: "fork0001",
  lichessUrl: "https://lichess.org/fork0001",
};

export const FORK_MOVES: GameMoves = { gameId: 8, analysisStatus: "DONE", userColor: "WHITE", moves: [] };

export const FORK_FACTS: KnightForkFacts = {
  forkSquare: "e2",
  knightFrom: "d4",
  givesCheck: true,
  targets: [
    { piece: "king", square: "g1", defended: false },
    { piece: "queen", square: "c3", defended: true },
  ],
  captured: { piece: "queen", square: "c3" },
  capturePly: 3,
  materialLost: 7,
  forkType: "ROYAL",
  movedPiece: "queen",
  movedFrom: "b3",
  movedTo: "c3",
  cause: "WALKED_INTO",
};

export function forkSummary(id: number): FindingSummary {
  return {
    id,
    motif: "ALLOWED_KNIGHT_FORK",
    ply: 1,
    moveNumber: 1,
    side: "WHITE",
    played: { uci: "b3c3", san: "Qc3" },
    facts: FORK_FACTS,
    detectorVersion: "knight-fork-0.1",
    game: FORK_GAME,
  };
}

export function forkDetail(id: number): FindingDetail {
  return {
    id,
    motif: "ALLOWED_KNIGHT_FORK",
    ply: 1,
    moveNumber: 1,
    side: "WHITE",
    fenBefore: FORK_FEN,
    played: { uci: "b3c3", san: "Qc3" },
    best: { uci: "b3b7", san: null },
    evidenceLineUci: ["d4e2", "g1h1", "e2c3", "b2c3", "d8f6"],
    facts: FORK_FACTS,
    classification: "BLUNDER",
    detectorVersion: "knight-fork-0.1",
    engine: { version: "Stockfish 19", depth: 16, threads: 1, hashMb: 64 },
    game: FORK_GAME,
    explanation: null,
  };
}

const GAME_UCI = ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "c6d4", "f3e5", "d8g5"];

export const MOVES: GameMoves = {
  gameId: GAME.id,
  analysisStatus: "DONE",
  userColor: "WHITE",
  moves: GAME_UCI.map((uci, i) => ({
    ply: i + 1,
    moveNumber: Math.floor(i / 2) + 1,
    side: i % 2 === 0 ? "WHITE" : "BLACK",
    byUser: i % 2 === 0,
    played: { uci, san: null },
    bestMoveUci: uci,
    classification: i === 6 ? "BLUNDER" : "BEST",
  })),
};

export function patterns(gamesWithFinding: number, sampleSize = 20): PatternReport {
  return {
    window: 20,
    threshold: 3,
    sampleSize,
    // Only motifs with a detector, as the API sends them (no knight-fork detector yet, #26).
    motifs: [{ motif: "HANGING_PIECE", gamesWithFinding, sampleSize, pattern: gamesWithFinding >= 3 }],
  };
}

/** A lesson of the Hanging pieces unit as GET /api/journey lists it; by default available, size 5. */
export function lessonSummary(number: number, overrides: Partial<LessonSummary> = {}): LessonSummary {
  return {
    key: `hanging-piece/${String(number)}`,
    unit: "hanging-piece",
    number,
    title: `Hanging pieces ${String(number)}`,
    state: "AVAILABLE",
    recommended: false,
    solvedFirstTry: 0,
    size: 5,
    positionsNeeded: 0,
    retryAvailable: false,
    ...overrides,
  };
}

/** The journey with these lessons; lessons 2 to 5 default to needing 5 positions, as with the demo data. */
export function journey(first: LessonSummary, rest: LessonSummary[] = []): Journey {
  const lessons = [first, ...rest];
  for (let n = lessons.length + 1; n <= 5; n++) {
    lessons.push(lessonSummary(n, { state: "NEEDS_POSITIONS", size: 0, positionsNeeded: 5 }));
  }
  return {
    unit: {
      key: "hanging-piece",
      title: "Hanging pieces",
      motif: "HANGING_PIECE",
      report: { motif: "HANGING_PIECE", gamesWithFinding: 5, sampleSize: 20, pattern: true },
    },
    lessons,
  };
}

/** An item of a started lesson; unanswered items have no solution, as the API sends them. */
export function lessonItem(position: number, overrides: Partial<LessonItem> = {}): LessonItem {
  return {
    position,
    role: position <= 3 ? "PRACTICE" : "CHECK",
    currentCheck: position > 3,
    task: "FIND_SAFE_MOVE",
    prompt: "Find a safe move",
    fen: FEN_BEFORE,
    orientation: "WHITE",
    answered: false,
    solvedFirstTry: false,
    solution: null,
    ...overrides,
  };
}

export function lesson(summary: LessonSummary, items: LessonItem[]): Lesson {
  return { lesson: summary, explanation: "A piece is hanging when …", masteredAt: null, items };
}

/** An answered item, with the solution the API sends once it is answered; its finding is 40 + position. */
export function answeredItem(position: number, solvedFirstTry: boolean, overrides: Partial<LessonItem> = {}) {
  return lessonItem(position, {
    answered: true,
    solvedFirstTry,
    solution: {
      findingId: 40 + position,
      game: GAME,
      gameMove: { uci: "f3e5", san: "Nxe5" },
      evidenceLineUci: ["d8g5", "e5f7", "g5g2"],
      bestMove: "f3d4",
      acceptedMoves: ["b1c3", "f3d4"],
    },
    ...overrides,
  });
}

/** The answer to a move in FEN_BEFORE, as the API gives it: Nxd4 and Nc3 accepted, the game's Nxe5 not. */
export function lessonAnswer(position: number, moveUci: string, summary: LessonSummary): LessonAnswer {
  const correct = moveUci !== "f3e5";
  return {
    position,
    correct,
    firstTry: true,
    verdict: correct
      ? { moveUci, san: moveUci === "b1c3" ? "Nc3" : "Nxd4", drop: 0, refutationUci: "c6d4 c2c3" }
      : { moveUci, san: "Nxe5", drop: 0.6, refutationUci: "d8g5 e5f7 g5g2" },
    bestMove: "f3d4",
    acceptedMoves: ["b1c3", "f3d4"],
    gameMove: { uci: "f3e5", san: "Nxe5" },
    evidenceLineUci: ["d8g5", "e5f7", "g5g2"],
    lesson: summary,
  };
}

export function page<T>(items: T[], totalItems = items.length): Page<T> {
  return { items, page: 0, size: 10, totalItems, totalPages: Math.max(1, Math.ceil(totalItems / 10)) };
}

/**
 * A JSON body for 200, or `{ status, body }` for an error response, or a function returning either, called
 * on every request (for a lesson that answers differently after it is started).
 */
type Handler = unknown;

/**
 * Answers fetch by path (query string ignored for matching unless the key contains "?"). A key may name the
 * method, as in "POST /api/lessons/hanging-piece/1"; it wins over the bare path for that method.
 */
export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url =
      typeof input === "string" ? input : input instanceof URL ? input.pathname + input.search : input.url;
    const path = url in routes ? url : (url.split("?")[0] ?? url);
    const method = init?.method ?? "GET";
    const key = `${method} ${path}` in routes ? `${method} ${path}` : path;
    const route = routes[key];
    const handler: unknown = typeof route === "function" ? (route as () => unknown)() : route;
    if (handler === undefined) return Promise.resolve(new Response(null, { status: 404 }));
    if (typeof handler === "object" && handler !== null && "status" in handler) {
      const { status, body } = handler as { status: number; body?: unknown };
      return Promise.resolve(
        new Response(body === undefined ? null : JSON.stringify(body), {
          status,
          headers: { "Content-Type": "application/problem+json" },
        }),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify(handler), { status: 200, headers: { "Content-Type": "application/json" } }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** The happy path: one finding, its detail and its game. */
export function mockHappyApi(overrides: Record<string, Handler> = {}) {
  return mockApi({
    "/api/patterns": patterns(2),
    "/api/findings": page([summary(1)]),
    "/api/findings/1": detail(1),
    "/api/games/7/moves": MOVES,
    ...overrides,
  });
}
