"""Knight-fork detector with the real engine, on games from ADR 0006's position tables.

Each game starts from the table's position, so the finding is on ply 1 (or 2 for Black). Assertions are
the ones the ADR verified with Stockfish 19 at depth 16 (ADR 0002 pins engine and settings).
"""

import chess
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_findings_engine import from_position

pytestmark = pytest.mark.engine


def replay(moves, ply: int, evidence: str) -> chess.Board:
    """Play the move at ``ply`` from its position, then the evidence line; every move must be legal."""
    board = chess.Board(moves[ply - 1].fen_before)
    board.push_uci(moves[ply - 1].move_uci)
    for uci in evidence.split():
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves, f"{uci} is not legal in {board.fen()}"
        board.push(move)
    return board

F1_GAME = from_position("r4rk1/pp2qppp/8/4p3/1nB1P3/8/PP3PPP/R2QK2R w - - 0 1", "1. Qh5 Nc2+", "0-1")
F2_GAME = from_position("r2q1rk1/pp3ppp/8/8/3n4/1Q4P1/PP3PBP/R4RK1 w - - 0 1", "1. Qc3 Ne2+ 2. Kh1 Nxc3", "0-1")
F4_GAME = from_position("r4rk1/pp3pbp/1q4p1/3N4/8/8/PP3PPP/R2Q1RK1 b - - 0 1", "1... Qc6 2. Ne7+", "1-0")
N4_GAME = from_position("r2q1rk1/pp3ppp/8/8/3n4/6P1/PP3PBP/R1Q1R1K1 w - - 0 1", "1. Re2 Nxe2+", "0-1")


def finding_at(result, ply):
    return [f for f in result.findings if f.ply == ply]


def test_f1_the_window_reaches_the_rook_taken_at_pv_ply_5(analyze_full):
    result = analyze_full(F1_GAME, user_is_white=True)
    assert result.moves[0].classification == "BLUNDER"
    [finding] = finding_at(result, 1)
    assert finding.motif == "ALLOWED_KNIGHT_FORK" and finding.detector_version == "knight-fork-0.1"
    assert (finding.facts.fork_square, finding.facts.captured.square, finding.facts.capture_ply) == ("c2", "a1", 5)
    assert finding.facts.material_lost == 2
    assert finding.facts.cause == "REMOVED_GUARD"
    replay(result.moves, 1, finding.evidence_line_uci)


def test_f2_the_queen_walks_into_a_royal_fork(analyze_full):
    result = analyze_full(F2_GAME, user_is_white=True)
    [finding] = finding_at(result, 1)
    facts = finding.facts
    assert finding.evidence_line_uci.split()[0] == "d4e2"
    assert [(t.piece, t.square) for t in facts.targets] == [("king", "g1"), ("queen", "c3")]
    assert (facts.fork_type, facts.cause, facts.material_lost) == ("ROYAL", "WALKED_INTO", 7)
    replay(result.moves, 1, finding.evidence_line_uci)


def test_f4_black_user(analyze_full):
    result = analyze_full(F4_GAME, user_is_white=False)
    [finding] = finding_at(result, 1)
    assert (finding.facts.fork_square, finding.facts.captured.piece, finding.facts.material_lost) == ("e7", "queen", 7)
    assert [(t.piece, t.square) for t in finding.facts.targets] == [("queen", "c6"), ("king", "g8")]
    # The same game from White's side: Black's blunder is not White's finding.
    assert finding_at(analyze_full(F4_GAME, user_is_white=True), 1) == []


def test_n4_is_a_hanging_piece_only(analyze_full):
    result = analyze_full(N4_GAME, user_is_white=True)
    [finding] = finding_at(result, 1)
    assert finding.motif == "HANGING_PIECE"
    assert (finding.facts.piece, finding.facts.square, finding.facts.material_lost) == ("rook", "e2", 12)


def test_analyze_returns_a_fork_finding_with_every_fact():
    response = TestClient(app).post("/analyze", json={"pgn": F2_GAME, "userColor": "WHITE"})
    assert response.status_code == 200
    [finding] = [f for f in response.json()["findings"] if f["ply"] == 1]
    assert set(finding) == {"ply", "motif", "evidenceLineUci", "detectorVersion", "facts"}
    assert finding["motif"] == "ALLOWED_KNIGHT_FORK" and finding["detectorVersion"] == "knight-fork-0.1"
    assert finding["facts"] == {
        "forkSquare": "e2",
        "knightFrom": "d4",
        "givesCheck": True,
        "targets": [
            {"piece": "king", "square": "g1", "defended": False},
            {"piece": "queen", "square": "c3", "defended": True},
        ],
        "captured": {"piece": "queen", "square": "c3"},
        "capturePly": 3,
        "materialLost": 7,
        "forkType": "ROYAL",
        "movedPiece": "queen",
        "movedFrom": "b3",
        "movedTo": "c3",
        "cause": "WALKED_INTO",
    }
    assert finding["evidenceLineUci"] == "d4e2 g1h1 e2c3 b2c3 d8f6"
