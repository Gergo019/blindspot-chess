package io.github.gergo019.blindspot.analysis.api;

import java.time.Instant;
import java.util.List;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;

import io.github.gergo019.blindspot.analysis.Motif;
import io.swagger.v3.oas.annotations.media.Schema;
import io.github.gergo019.blindspot.game.GameEnums.GameResult;
import io.github.gergo019.blindspot.game.GameEnums.PieceColor;

/**
 * Response bodies of the findings API (#51). Records only; entities never leave the service layer.
 *
 * <p>Moves are given as UCI with the FEN they are played from; SAN is included only where the analysis
 * service stored it (the played move). Notation for display is derived in the frontend (chess.js,
 * #24): the analysis service owns the facts, notation is presentation (devlog, #51).
 */
public final class FindingResponses {

    private FindingResponses() {
    }

    /** One row of the findings list. */
    public record FindingSummary(long id, Motif motif, int ply, int moveNumber, PieceColor side, Move played,
            Facts facts, String detectorVersion, GameSummary game) {
    }

    /**
     * Everything the board needs for one finding. {@code fenBefore} is the position before the user's
     * move; {@code played} and {@code best} are played from it. {@code evidenceLineUci} continues from
     * the position after {@code played}. {@code explanation} is null unless a TEMPLATE explanation passed
     * verification (product rule 3).
     */
    public record FindingDetail(long id, Motif motif, int ply, int moveNumber, PieceColor side, String fenBefore,
            Move played, Move best, List<String> evidenceLineUci, Facts facts, String classification,
            String detectorVersion, Engine engine, GameSummary game, Explanation explanation) {
    }

    /** A move as UCI, with SAN where it is stored (null otherwise). */
    public record Move(String uci, String san) {
    }

    /**
     * The checked facts of a finding as the detector reported them, one record per motif, chosen by the
     * finding's {@code motif} next to them (ADR 0006). The JSON carries no type field of its own. Facts a
     * stored finding does not have are null, as before, so older rows still read.
     */
    @Schema(oneOf = { HangingPieceFacts.class, KnightForkFacts.class })
    public sealed interface Facts permits HangingPieceFacts, KnightForkFacts {
    }

    /**
     * HANGING_PIECE: the lost piece and its square, the capturing piece, the material lost, and the moved
     * piece with its squares. {@code consequenceOfPly} (the ply of the knight fork this loss follows from,
     * ADR 0006) is left out of the JSON when it is not set, so a hanging-piece finding reads as before.
     */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record HangingPieceFacts(String piece, String square, String capturedBy, Integer materialLost,
            String movedPiece, String movedFrom, String movedTo,
            @JsonInclude(JsonInclude.Include.NON_NULL) Integer consequenceOfPly) implements Facts {
    }

    /**
     * ALLOWED_KNIGHT_FORK (ADR 0006, "Facts"): where the knight forks from and lands, whether it checks, its
     * targets, the target it takes and at which ply of the evidence line, the material lost against the best
     * line, the fork type, the user's move, and why that move allowed the fork.
     */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record KnightForkFacts(String forkSquare, String knightFrom, Boolean givesCheck, List<Target> targets,
            Captured captured, Integer capturePly, Integer materialLost, String forkType, String movedPiece,
            String movedFrom, String movedTo, String cause) implements Facts {
    }

    /** A piece the knight attacks from the fork square; {@code defended}: a user piece guards its square. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Target(String piece, String square, Boolean defended) {
    }

    /** The target the knight takes. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Captured(String piece, String square) {
    }

    /** The game a finding comes from, from the player's side. */
    public record GameSummary(long id, String lichessId, String lichessUrl, Instant playedAt, PieceColor userColor,
            GameResult result, String timeControl, String opponentName, Integer opponentRating, Integer userRating,
            String openingEco, String openingName) {
    }

    /** How the evaluation was produced (product rule 4); threads and hash size are null before V4. */
    public record Engine(String version, int depth, Integer threads, Integer hashMb) {
    }

    /** A verified, player-facing explanation. */
    public record Explanation(String content) {
    }

    /**
     * The blind-spot report: per motif, distinct games with a finding among the last eligible games. Only
     * motifs with a detector are listed; a motif nothing looked for is omitted rather than shown as zero.
     */
    public record PatternReport(int window, int threshold, int sampleSize, List<MotifPattern> motifs) {
    }

    /**
     * One motif in the report. {@code sampleSize} is always given, also below the threshold, so the
     * client can say "in 2 of your last 14 rapid games" without calling it a pattern.
     */
    public record MotifPattern(Motif motif, long gamesWithFinding, int sampleSize, boolean pattern) {
    }

    /** The move list of one game with the engine's classification of every half-move. */
    public record GameMoves(long gameId, String analysisStatus, PieceColor userColor, List<GameMove> moves) {
    }

    public record GameMove(int ply, int moveNumber, PieceColor side, boolean byUser, Move played, String bestMoveUci,
            String classification) {
    }
}
