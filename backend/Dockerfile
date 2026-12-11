# Build stage
# Build stage. JDK 25 (LTS), the version the code targets; pinned by digest so the build
# image only changes through an explicit Dependabot PR. Tag changes are ignored there (see
# .github/dependabot.yml), because the JDK hides in the tag suffix.
FROM maven:3.9-eclipse-temurin-25@sha256:93b8a14ea2f412782e4e842651273b4d903e35cc496284f178fbbe2d67d00976 AS build
WORKDIR /build
COPY pom.xml .
# Up to three retries after 60, 120 and 240 s, with -U to get past Maven's cached "not found": Maven Central
# has briefly answered "not found" (#70) and "429 Too Many Requests" (#155) for existing artifacts. A 429
# outlasted one retry after 30 s (Maven's own retries plus the pause, about 90 s), so the pauses grow.
RUN mvn -B -q dependency:go-offline || { \
      for pause in 60 120 240; do \
        echo "Dependency resolution failed; retrying in ${pause} s with -U (#70, #155)"; \
        sleep "$pause"; \
        mvn -B -q -U dependency:go-offline && exit 0; \
      done; \
      echo "Dependency resolution still failed after 3 retries (#155)"; \
      exit 1; \
    }
COPY src ./src
RUN mvn -B -q package -DskipTests

# Runtime stage
FROM eclipse-temurin:25-jre@sha256:945247f9d092703e0c6be92243ef3c51640229e23ab34d353c8dcdc73e6cd4e6
WORKDIR /app
RUN useradd --system --uid 1001 app
COPY --from=build /build/target/*.jar app.jar
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
