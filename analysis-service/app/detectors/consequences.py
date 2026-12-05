"""The game-level double-counting rule of ADR 0006 ("Double counting"). Pure.

A HANGING_PIECE finding at user ply k + 2 is a consequence of a knight fork the user allowed at ply k,
and gets the fact ``consequenceOfPly = k``, when all of these hold:
- there is an ALLOWED_KNIGHT_FORK finding at ply k;
- the opponent actually played that fork's forking move at ply k + 1 (the first move of its evidence
  line), so the fork happened in the game;
- the hanging piece and its square are one of the fork's targets.

Plies are the game's half-move numbers, as everywhere in this service. The hanging finding keeps its
detectorVersion (decision (b)): the rule is applied to the game's findings, not by the detector.
"""

from collections.abc import Sequence

import chess

from app.models import Finding, HangingPieceFinding, KnightForkFinding


def mark_consequences(findings: list[Finding], played: Sequence[chess.Move]) -> list[Finding]:
    """``findings`` with every consequence marked; ``played[i]`` is the game's move at ply i + 1."""
    forks = {f.ply: f for f in findings if isinstance(f, KnightForkFinding)}
    marked: list[Finding] = []
    for finding in findings:
        fork = forks.get(finding.ply - 2) if isinstance(finding, HangingPieceFinding) else None
        if fork is not None and _follows_from(finding, fork, played):
            facts = finding.facts.model_copy(update={"consequence_of_ply": fork.ply})
            finding = finding.model_copy(update={"facts": facts})
        marked.append(finding)
    return marked


def _follows_from(hanging: HangingPieceFinding, fork: KnightForkFinding, played: Sequence[chess.Move]) -> bool:
    fork_move = fork.evidence_line_uci.split()[0]
    reply_index = fork.ply  # the move at ply k + 1 is played[k]
    if reply_index >= len(played) or played[reply_index].uci() != fork_move:
        return False
    return any(
        target.piece == hanging.facts.piece and target.square == hanging.facts.square
        for target in fork.facts.targets
    )
