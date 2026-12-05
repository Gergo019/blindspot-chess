package io.github.gergo019.blindspot.analysis;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;

import io.github.gergo019.blindspot.analysis.AnalyzeApi.AnalyzeResponse;
import io.github.gergo019.blindspot.analysis.AnalyzeApi.FindingDto;
import io.github.gergo019.blindspot.analysis.AnalyzeApi.FindingFacts;
import io.github.gergo019.blindspot.analysis.AnalyzeApi.HangingPieceFacts;
import io.github.gergo019.blindspot.analysis.AnalyzeApi.KnightForkFacts;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** The facts of a finding, read by its motif (ADR 0006), against what the analysis service really sends. */
class AnalyzeApiTest {

    static final JsonMapper JSON = JsonMapper.builder().build();

    /** The analysis service's golden responses: real games, analysed with the pinned engine. */
    static final Path GOLDEN = Path.of("../analysis-service/tests/golden");

    @Test
    void theAnalysisServicesGoldenFindingsReadAsHangingPieceFactsAndWriteBackUnchanged() throws IOException {
        List<Path> files;
        try (Stream<Path> listed = Files.list(GOLDEN)) {
            files = listed.filter(p -> p.getFileName().toString().endsWith(".json")).sorted().toList();
        }
        assertThat(files).isNotEmpty();

        int findings = 0;
        for (Path file : files) {
            JsonNode response = JSON.readTree(Files.readString(file)).get("response");
            for (FindingDto finding : JSON.treeToValue(response, AnalyzeResponse.class).findings()) {
                FindingFacts facts = FindingFacts.read(Motif.valueOf(finding.motif()), finding.facts(), JSON);

                assertThat(facts).as(file.toString()).isInstanceOf(HangingPieceFacts.class);
                assertThat(((HangingPieceFacts) facts).consequenceOfPly()).isNull();
                // What the backend stores is what the service sent: no key added (not even a null
                // consequenceOfPly), none dropped.
                assertThat(JSON.readTree(JSON.writeValueAsString(facts))).as(file.toString())
                        .isEqualTo(finding.facts());
                findings++;
            }
        }
        assertThat(findings).isPositive();
    }

    @Test
    void knightForkFactsWriteBackUnchanged() {
        JsonNode sent = JSON.readTree(AnalysisServiceTest.FORK_FACTS);

        FindingFacts facts = FindingFacts.read(Motif.ALLOWED_KNIGHT_FORK, sent, JSON);

        assertThat(facts).isInstanceOf(KnightForkFacts.class);
        KnightForkFacts fork = (KnightForkFacts) facts;
        assertThat(fork.forkType()).isEqualTo(KnightForkFacts.ForkType.ROYAL);
        assertThat(fork.cause()).isEqualTo(KnightForkFacts.Cause.WALKED_INTO);
        assertThat(fork.targets()).extracting(KnightForkFacts.Target::piece).containsExactly("king", "queen");
        assertThat(JSON.readTree(JSON.writeValueAsString(facts))).isEqualTo(sent);
    }
}
