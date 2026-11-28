import { act, render } from "@testing-library/react";
import { Chess } from "chess.js";
import { playLine } from "../chess/notation";
import { EvidenceBoard } from "./EvidenceBoard";

/**
 * #104: the board always ends on the position it was given, also when the position changes again while
 * react-chessboard is still animating the previous change, with animations on (no "reduce motion"). These
 * passed before #104 too: the flake #104 was about was the e2e helper `pieceOn` racing the animation
 * (devlog), not the board. They stay as the guard that the board itself is not the problem.
 */

/** The findings screen's line: 4. Nxe5? Qg5 5. Nxf7 Qxg2 after 1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4. */
const BEFORE = "r1bqkbnr/pppp1ppp/8/4p3/2BnP3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4";
const LINE = playLine(BEFORE, ["f3e5", "d8g5", "e5f7", "g5g2"]);

function fenAt(step: number): string {
  return step === 0 ? BEFORE : (LINE[step - 1]?.fenAfter ?? BEFORE);
}

/** Every square's piece as the board shows it ("wN"), from the DOM. */
function shown(container: HTMLElement): Record<string, string> {
  const pieces: Record<string, string> = {};
  for (const square of container.querySelectorAll<HTMLElement>("[data-square]")) {
    const piece = square.querySelector("[data-piece]")?.getAttribute("data-piece");
    if (piece && square.dataset["square"]) pieces[square.dataset["square"]] = piece;
  }
  return pieces;
}

/** The pieces of a FEN in the same form. */
function expected(fen: string): Record<string, string> {
  const pieces: Record<string, string> = {};
  for (const row of new Chess(fen).board())
    for (const cell of row) if (cell) pieces[cell.square] = `${cell.color}${cell.type.toUpperCase()}`;
  return pieces;
}

function board(fen: string) {
  return <EvidenceBoard view={{ fen, orientation: "white", arrows: [], marks: [] }} label="Board" />;
}

describe("EvidenceBoard with animations on", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    // Animations on: the player has not asked for reduced motion.
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }) as MediaQueryList);
    // jsdom has no layout; an animating piece measures its square (react-chessboard throws on width 0).
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
      DOMRect.fromRect({ x: 0, y: 0, width: 50, height: 50 }),
    );
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("ends on the given position after a single change", () => {
    const { container, rerender } = render(board(fenAt(0)));
    rerender(board(fenAt(1)));
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(shown(container)).toEqual(expected(fenAt(1)));
  });

  // End (a jump over several moves) and then ArrowLeft, after 0 to 140 ms: within the 150 ms animation.
  it.each([0, 1, 20, 75, 140])(
    "ends on the given position when it changes again %i ms into an animation",
    (gap) => {
      const { container, rerender } = render(board(fenAt(1)));
      rerender(board(fenAt(4))); // End
      act(() => {
        vi.advanceTimersByTime(gap);
      });
      rerender(board(fenAt(3))); // ArrowLeft
      act(() => {
        vi.advanceTimersByTime(1000);
      });
      expect(shown(container)).toEqual(expected(fenAt(3)));
    },
  );

  it("ends on the given position after many fast steps back and forth", () => {
    const { container, rerender } = render(board(fenAt(0)));
    for (const step of [1, 2, 3, 4, 3, 2, 4, 0, 4, 3]) {
      rerender(board(fenAt(step)));
      act(() => {
        vi.advanceTimersByTime(30);
      });
    }
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(shown(container)).toEqual(expected(fenAt(3)));
  });
});
