package io.github.gergo019.blindspot.analysis;

import java.math.BigDecimal;
import java.util.List;

import com.fasterxml.jackson.annotation.JsonInclude;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Records mirroring the analysis service's {@code POST /analyze} and {@code POST /judge} JSON
 * (see analysis-service/README.md). Field names match the JSON keys.
 */
public final class AnalyzeApi {

    private AnalyzeApi() {
    }

    /** {@code userColor} is {@code "WHITE"} or {@code "BLACK"}. */
    public record AnalyzeRequest(String pgn, String userColor) {
    }

    public record AnalyzeResponse(EngineInfo engine, List<MoveDto> moves, List<FindingDto> findings) {

        public AnalyzeResponse {
            moves = moves == null ? List.of() : List.copyOf(moves);
            findings = findings == null ? List.of() : List.copyOf(findings);
        }
    }

    /** The engine and its settings; threads and hash size are required (a missing one becomes 0 and is rejected). */
    public record EngineInfo(String name, String version, int depth, int threads, int hashMb) {
    }

    /** One half-move; scores are from White's point of view. */
    public record MoveDto(int ply, boolean byUser, String fenBefore, String moveUci, String moveSan,
            String bestMoveUci, ScoreDto scoreBefore, ScoreDto scoreAfter, String classification) {
    }

    /**
     * Exactly one of {@code cp} / {@code mate} is set. {@code mate == 0}
     * after the final move means the side to move is checkmated.
     */
    public record ScoreDto(Integer cp, Integer mate) {
    }

    /**
     * One finding. {@code facts} stays raw JSON here: which record it is depends on {@code motif}, and both are
     * checked together when the response is stored ({@link FindingFacts#read}), so a wrong motif, missing or
     * mistyped facts, or the facts of another motif are all an {@code INVALID_RESPONSE} there (ADR 0005).
     */
    public record FindingDto(int ply, String motif, String evidenceLineUci, String detectorVersion,
            JsonNode facts) {
    }

    /**
     * The checked facts of a finding, one record per motif (ADR 0006, "What changes where"). The analysis
     * service sends every fact of its motif; a missing one is a contract mismatch, not a fact left unknown.
     */
    public sealed interface FindingFacts permits HangingPieceFacts, KnightForkFacts {

        /**
         * Reads {@code facts} as the record of {@code motif}.
         *
         * @throws RuntimeException if the facts are not an object, or a fact is missing or of the wrong type
         */
        static FindingFacts read(Motif motif, JsonNode facts, JsonMapper json) {
            if (facts == null || !facts.isObject()) {
                throw new IllegalArgumentException("The facts of a " + motif + " finding must be a JSON object");
            }
            Class<? extends FindingFacts> type = switch (motif) {
                case HANGING_PIECE -> HangingPieceFacts.class;
                case ALLOWED_KNIGHT_FORK -> KnightForkFacts.class;
            };
            return json.treeToValue(facts, type);
        }
    }

    /**
     * HANGING_PIECE (detector {@code hanging-*}, ADR 0004). {@code consequenceOfPly} is set only when the
     * finding follows from a knight fork the user allowed at that ply (ADR 0006, "Double counting"); it is
     * left out of the JSON when it is not set.
     */
    public record HangingPieceFacts(String piece, String square, String capturedBy, Integer materialLost,
            String movedPiece, String movedFrom, String movedTo,
            @JsonInclude(JsonInclude.Include.NON_NULL) Integer consequenceOfPly) implements FindingFacts {

        public HangingPieceFacts {
            require(piece, "piece");
            require(square, "square");
            require(capturedBy, "capturedBy");
            requirePositive(materialLost, "materialLost");
            require(movedPiece, "movedPiece");
            require(movedFrom, "movedFrom");
            require(movedTo, "movedTo");
            if (consequenceOfPly != null && consequenceOfPly < 1) {
                throw new IllegalArgumentException("consequenceOfPly must be a ply, got " + consequenceOfPly);
            }
        }
    }

    /** ALLOWED_KNIGHT_FORK (detector {@code knight-fork-*}, ADR 0006, "Facts"). */
    public record KnightForkFacts(String forkSquare, String knightFrom, Boolean givesCheck, List<Target> targets,
            Captured captured, Integer capturePly, Integer materialLost, ForkType forkType, String movedPiece,
            String movedFrom, String movedTo, Cause cause) implements FindingFacts {

        public KnightForkFacts {
            require(forkSquare, "forkSquare");
            require(knightFrom, "knightFrom");
            require(givesCheck, "givesCheck");
            require(targets, "targets");
            if (targets.size() < 2) {
                throw new IllegalArgumentException("A knight fork has at least two targets, got " + targets.size());
            }
            targets = List.copyOf(targets);
            require(captured, "captured");
            require(capturePly, "capturePly");
            requirePositive(materialLost, "materialLost");
            require(forkType, "forkType");
            require(movedPiece, "movedPiece");
            require(movedFrom, "movedFrom");
            require(movedTo, "movedTo");
            require(cause, "cause");
        }

        /** A piece the knight attacks from the fork square; {@code defended}: a user piece guards its square. */
        public record Target(String piece, String square, Boolean defended) {
            public Target {
                require(piece, "targets[].piece");
                require(square, "targets[].square");
                require(defended, "targets[].defended");
            }
        }

        /** The target the knight takes. */
        public record Captured(String piece, String square) {
            public Captured {
                require(piece, "captured.piece");
                require(square, "captured.square");
            }
        }

        public enum ForkType {
            ROYAL, KING_AND_PIECE, TWO_PIECES
        }

        public enum Cause {
            WALKED_INTO, REMOVED_GUARD, IGNORED_THREAT, OTHER
        }
    }

    private static void require(Object value, String fact) {
        if (value == null) {
            throw new IllegalArgumentException("Missing fact: " + fact);
        }
    }

    private static void requirePositive(Integer value, String fact) {
        require(value, fact);
        if (value < 1) {
            throw new IllegalArgumentException(fact + " must be at least 1, got " + value);
        }
    }

    /** {@code POST /judge} (#78): a drill position; the side to move is judged. */
    public record JudgeRequest(String fen) {
    }

    /**
     * Every legal move of the position with its verdict, best first. {@code fen} is the position as the
     * service parsed it (normalised); {@code acceptBelow} is the drop threshold the verdicts were judged
     * against.
     */
    public record JudgeResponse(EngineInfo engine, String fen, String sideToMove, BigDecimal acceptBelow,
            List<VerdictDto> verdicts) {
        public JudgeResponse {
            verdicts = verdicts == null ? List.of() : List.copyOf(verdicts);
        }
    }

    /**
     * One legal move: the score after it (White's point of view), the drop in the mover's winning chances
     * against the best move, whether it is accepted, and the engine's line after it (space-separated UCI,
     * empty when the move ends the game).
     */
    public record VerdictDto(String uci, String san, ScoreDto score, BigDecimal drop, boolean accepted,
            String refutationUci) {
    }
}
