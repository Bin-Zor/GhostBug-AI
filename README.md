# GhostBug AI — Adaptive Logical Bug Discovery

Portfolio project 02 · Bin-Zor · v1.0.0

GhostBug is an explainable search-based software testing prototype. Given a bounded integer input domain, a candidate implementation and a trusted reference expression (oracle), it generates counterexamples to the candidate. It uses no LLM, external service, or paid API. The custom search combines established techniques (branch distance, boundary-value generation, feedback-guided mutation and differential testing); it is not a claim of a novel scientific algorithm or a trained neural network.

[![CI](https://github.com/Bin-Zor/GhostBug-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/Bin-Zor/GhostBug-AI/actions)

## V1.0: First scoped portfolio release

[Portfolio overview](docs/PORTFOLIO.md) · [Changelog](CHANGELOG.md) · [Security and limitations](SECURITY.md)

Install from source using `python -m pip install .`, or download the wheel from a successful GitHub Actions run. Then run `ghostbug --version` and `ghostbug-dashboard`. The wheel includes the local web UI. No external runtime dependencies are required. The optional benchmark and browser test dependencies are used for QA only. No PyPI publication or separate GitHub release is implied.

## V0.6: CI regression gate

Batch expression and C# source-pair analysis, with machine-readable JSON, JUnit XML and SARIF reports and explicit exit codes.

```bash
python -m pip install .
ghostbug-ci examples/ci/config.json --json reports/results.json --junit reports/results.xml --sarif reports/results.sarif
```

The example intentionally finds two discrepancies and exits 1. See [CI integration](docs/CI-INTEGRATION.md) for the configuration, privacy considerations, limitations and a sample workflow. This is a local/CI integration prototype, not a fully general enterprise scanner.

## V0.5: Comparative benchmark

Compare guided and learned Ghost Search, uniform random, static boundary testing and the real Hypothesis library over ten synthetic cases. The benchmark includes negative controls and reports discovery rates, actual/unique evaluations, first-hit counts, coverage and timing.

```bash
python -m pip install -r requirements-benchmark.txt
python -m ghostbug.benchmark examples/benchmark-suite.json --budget 150 --trials 10 --output benchmark-v05.json
```

See [benchmark methodology](docs/BENCHMARK-V05.md) for limitations and how to interpret the CI artifact. Hypothesis is optional and is only needed for benchmarking; the application remains dependency-free.

## V0.4: C# source-file adapter

Analyze a pair of source files with a JSON manifest mapping method names to parameter bounds:

```bash
python -m ghostbug.csharp_file examples/csharp/Target.cs examples/csharp/Oracle.cs examples/csharp/bounds.json --output csharp-report.json
```

The report contains method names, source line numbers, coverage, counterexamples and simplified inputs. A method absent from the manifest is listed as untested. Use `--fail-on-bug` to fail a CI step on discovered discrepancies.

Supported grammar: one static class per file, optional namespace, static methods with 1–8 int parameters and int/bool return type, expression-bodied methods, single return blocks, or a single if/return followed by else/return or a fallback return. Expression operators are the existing bounded C# subset. Comments are accepted; unsupported syntax, additional classes, overloads, loops, local variables, calls, fields, division and modulo are rejected explicitly. Both files need matching selected signatures and an explicit reference implementation. The adapter does not execute user-supplied C# or compile arbitrary projects.

CI additionally compiles the checked-in sample C# methods using .NET 10 and verifies the reported counterexamples against actual CLR results. This is a cross-check on the included fixture only, not a guarantee of exact C# semantics for arbitrary source. Arithmetic limits and overflow semantics still differ from the CLR.

## V0.3: Reproducible regression and learning

- Counterexample minimization: a bounded greedy search simplifies inputs while preserving the exact target and oracle results. The dashboard automatically applies it; the CLI uses `--shrink`. It has its own 200-attempt budget and is not guaranteed to find a global minimum.
- Persistent policy: explicitly opt in with `--strategy learned --policy-file .ghostbug/policy.json`. Stores aggregate action counts and rewards, not expressions or input data. The previous policy is reported via its usage count. Use a fresh policy file to reproduce a fresh run; archive the initial state for exact replay. Single-writer local use only. No guarantee that reuse improves accuracy.
- CI gate: `--fail-on-bug` returns exit status 1 when a discrepancy is discovered, or 2 when oracle evaluations are invalid (normal mode returns 0). Benchmark mode remains informational.
- CI now includes a real Chromium end-to-end test, report download and regression export.

Example:

```bash
python -m ghostbug examples/shipping.json --shrink --strategy learned --policy-file .ghostbug/policy.json
```

## Interactive search lab

Run locally from the repository root:

```bash
python -m ghostbug.dashboard
```

Open http://127.0.0.1:8090. Configure integer input bounds, target, oracle, strategy, seed and budget. The browser streams progress events, shows the first counterexample and can export a JSON report or a Python regression test. The regression test is intentionally red for the original buggy implementation; edit its embedded target expression to test a fix.

The optional **Adaptive policy** strategy learns within a search run: an epsilon-greedy multi-armed bandit selects random exploration, boundary mutation or local mutation according to observed comparison coverage, distance improvements and first mismatch. By default it starts afresh for each run; optional CLI policy persistence is described above. No neural model or claim of improved accuracy. CLI: `--strategy learned`.

C# mode accepts a restricted, typed expression syntax: integers, arithmetic + - *, comparisons, Boolean operators, parentheses and ternary conditionals. It does not compile C#, support statements/methods, division/modulo, or reproduce CLR overflow semantics. The integer interpreter uses its own bounded arithmetic. Use trusted local input only; the local HTTP server is not production hardened.

## Quick start

Python 3.10+; no third-party dependencies. From the repository root:

```bash
python -m ghostbug examples/shipping.json --budget 200 --seed 7
python -m unittest discover -s tests -v
python -m ghostbug examples/shipping.json --budget 200 --benchmark 30
```

Windows: use `py` instead of `python` if necessary.

## Example

```json
{
  "name": "Rare shipping discount boundary bug",
  "inputs": {"weight": [1, 1000], "orders": [0, 1000]},
  "target": "0 if weight == 731 and orders == 417 else 5",
  "oracle": "5"
}
```

The report identifies input `weight=731, orders=417`, actual `0`, expected `5`, and the evaluated comparisons with their distances. The oracle is supplied by the user; it is not automatically inferred from code. The CLI reports a counterexample in JSON, including reproducible seed and test number. `--output result.json` saves the report. Finding a discrepancy is a normal result unless the optional --fail-on-bug CI gate is enabled.

## Algorithm (Ghost Search (guided baseline, v0.1))

1. Parse both expressions into restricted Python ASTs; reject calls, imports, attributes, comprehensions, exponentiation and other unsupported nodes. No eval or exec.
2. Collect integer constants and neighboring values from the target plus domain bounds.
3. Evaluate each case in both implementations; record true/false distances for comparisons actually reached (short-circuit semantics).
4. Keep the best input for each comparison outcome. Select a frontier outcome not yet covered, mutate one input toward a boundary or with a small numerical step, or explore uniformly at random (25%). When no comparison is available, use boundary seeds and random exploration.
5. Report the first mismatch or unexpected arithmetic exception when the oracle returns a valid value. Report invalid oracle cases separately. Continue until the unique-input budget is exhausted or the finite domain is covered.

Example: for `x < k`, distance to true is `max(0, x-k+1)` and distance to false is `max(0, k-x)`. Distance 0 means the outcome was observed. Coverage measures comparison outcomes, not full program path coverage.

## Architecture

```mermaid
flowchart TD
  A[JSON specification] --> B[Restricted AST interpreter]
  B --> C[Adaptive candidate generator]
  C --> D[Target and oracle evaluation]
  D --> E[Branch distance archive]
  E --> C
  D --> F[Counterexample and coverage report]
```

## Benchmark

`benchmark.json` contains an actual local run: 30 seeds starting at 7, 200 unique inputs per trial, one synthetic equality/short-circuit bug. Both methods have identical input bounds and budgets. The guided strategy can exploit constants visible in the target; the random baseline does not. This is intentionally a favorable example for the heuristic, not evidence of superiority across real projects. The random baseline samples without replacement (deterministic fallback near domain exhaustion). `median_tests_to_first_hit_successful_runs_only` excludes unsuccessful trials; interpret it alongside hit count. See `BENCHMARK.md` for more cases.

## Safety and limitations

- Supports bounded integer/Boolean expressions only, not arbitrary source files, Python functions, full C# programs, loops or stateful code. A limited C# expression adapter is available in the dashboard, and a strict source-pair adapter via CLI.
- Inputs are 1–8 bounded integers; expression size, AST nodes, arithmetic and test budget are capped. This is a local prototype, not a security sandbox for hostile multi-user workloads.
- Counterexamples are relative to the reference implementation and supported interpreter semantics, which may differ from C# (e.g. negative division).
- A clean test run does not prove absence of bugs. Oracle correctness is the user's responsibility.
- Not a trained ML model. Future work: real-world benchmarks, general Roslyn-based project analysis and stronger minimization.

## Deutsch

GhostBug erzeugt gezielt Testdaten für logische Fehler. Die Anwendung vergleicht eine Implementierung mit einer Referenz und liefert reproduzierbare Gegenbeispiele. Mithilfe von Grenzwerten, Verzweigungsabständen und adaptiver Mutation werden seltene Eingabekombinationen untersucht. Die Testabdeckung bezieht sich auf ausgewertete Vergleichsbedingungen, nicht auf alle möglichen Programmpfade.

Technologien: Python, AST-Analyse, Softwaretest, Algorithmen, JSON, GitHub Actions. Das Projekt ist ein KI-unterstützt entwickelter Portfolio-Prototyp; es enthält keinen trainierten ML-Algorithmus.
