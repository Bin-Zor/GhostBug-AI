# GhostBug AI — Adaptive Logical Bug Discovery

Portfolio project 02 · Bin-Zor · v0.2.0

GhostBug is an explainable search-based software testing prototype. Given a bounded integer input domain, a candidate implementation and a trusted reference expression (oracle), it generates counterexamples to the candidate. It uses no LLM, external service, or paid API. The custom search combines established techniques (branch distance, boundary-value generation, feedback-guided mutation and differential testing); it is not a claim of a novel scientific algorithm or a trained neural network.

## V0.2: Interactive search lab

Run locally from the repository root:

```bash
python -m ghostbug.dashboard
```

Open http://127.0.0.1:8090. Configure integer input bounds, target, oracle, strategy, seed and budget. The browser streams progress events, shows the first counterexample and can export a JSON report or a Python regression test. The regression test is intentionally red for the original buggy implementation; edit its embedded target expression to test a fix.

The optional **Adaptive policy** strategy learns within a search run: an epsilon-greedy multi-armed bandit selects random exploration, boundary mutation or local mutation according to observed comparison coverage, distance improvements and first mismatch. It starts afresh for each run; no persistent training, neural model or claim of improved accuracy. CLI: `--strategy learned`.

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

The report identifies input `weight=731, orders=417`, actual `0`, expected `5`, and the evaluated comparisons with their distances. The oracle is supplied by the user; it is not automatically inferred from code. The CLI reports a counterexample in JSON, including reproducible seed and test number. `--output result.json` saves the report. Finding a discrepancy is a normal result and does not change the process exit code.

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

- Supports bounded integer/Boolean expressions only, not arbitrary source files, Python functions, full C# programs, loops or stateful code. A limited C# expression adapter is available in the dashboard.
- Inputs are 1–8 bounded integers; expression size, AST nodes, arithmetic and test budget are capped. This is a local prototype, not a security sandbox for hostile multi-user workloads.
- Counterexamples are relative to the reference implementation and supported interpreter semantics, which may differ from C# (e.g. negative division).
- A clean test run does not prove absence of bugs. Oracle correctness is the user's responsibility.
- Not a trained ML model. Future work: persistent learning, real-world benchmarks, exact language adapters, counterexample minimization and CI exit codes.

## Deutsch

GhostBug erzeugt gezielt Testdaten für logische Fehler. Die Anwendung vergleicht eine Implementierung mit einer Referenz und liefert reproduzierbare Gegenbeispiele. Mithilfe von Grenzwerten, Verzweigungsabständen und adaptiver Mutation werden seltene Eingabekombinationen untersucht. Die Testabdeckung bezieht sich auf ausgewertete Vergleichsbedingungen, nicht auf alle möglichen Programmpfade.

Technologien: Python, AST-Analyse, Softwaretest, Algorithmen, JSON, GitHub Actions. Das Projekt ist ein KI-unterstützt entwickelter Portfolio-Prototyp; es enthält keinen trainierten ML-Algorithmus.
