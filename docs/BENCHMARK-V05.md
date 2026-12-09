# Comparative discovery benchmark

Five methods: Ghost Search (guided), adaptive bandit (learned, fresh per run), uniform random without replacement, static boundary Cartesian sampling, and the actual Hypothesis library (pinned version in requirements-benchmark.txt).

All methods receive the same input domains, seeded trials and maximum number of target/oracle evaluations. Ghost Search and the boundary baseline both inspect the same target constants; Hypothesis and uniform random only receive input bounds. This is intentionally a comparison of white-box and black-box generators, not a claim of identical access to source code. The static boundary baseline helps isolate the contribution of feedback beyond simply using constants.

Hypothesis runs only its generation phase, with no saved examples, no shrink, and no assertion failures during generation. The generated inputs are then evaluated by the same oracle. This measures discovery under a fixed cap rather than the full Hypothesis property-testing workflow; normal Hypothesis with shrinking and other phases may perform differently. Hypothesis may emit fewer inputs or duplicates; actual and unique execution counts are reported. Runtime includes generation and evaluation; timing is descriptive, not a controlled speed benchmark.

Ten synthetic scenarios include eight seeded defects and two equivalent negative controls. The suite includes boundary, exception, nonlinear, relational, arithmetic, remainder and multi-condition cases. No real-world generalization is claimed. A hit means a mismatch relative to a valid oracle. Invalid oracle evaluations are counted. Median first-hit counts exclude misses and must be read with discovery rate.

## Reproduce

    python -m pip install -r requirements-benchmark.txt
    python -m ghostbug.benchmark examples/benchmark-suite.json --budget 150 --trials 10 --seed 7 --output benchmark-v05.json

The workflow uploads the generated JSON with all individual trials, version metadata and summaries. No prefilled outcome is committed. A successful CI job confirms execution, not dominance of any method.

References: https://hypothesis.readthedocs.io/en/latest/settings.html and https://pypi.org/project/hypothesis/6.135.9/
