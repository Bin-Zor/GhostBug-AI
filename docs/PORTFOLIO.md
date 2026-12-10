# GhostBug AI — Portfolio project 02

**Author / repository owner:** Bin-Zor. AI-assisted implementation, to be reviewed and understood before presentation.

## Problem
Manual test selection can miss unusual combinations of input values. GhostBug proposes test inputs adaptively, compares candidate and reference logic and returns a reproducible counterexample.

## Technical contribution
Restricted AST interpreter, branch-distance archive, boundary-aware mutation, optional epsilon-greedy policy and greedy counterexample simplification. CLI, local dashboard, C# source-pair adapter, automated tests and CI reports.

## Verified baseline (V0.5)
[GitHub Actions evidence](https://github.com/Bin-Zor/GhostBug-AI/actions/runs/48398901047): 39 unit/integration tests; real CLR fixture verification; Chromium end-to-end checks; five-strategy benchmark over 500 trials.

| Strategy | Discoveries / 80 seeded-bug trials |
|---|---:|
| Ghost Search | 73 |
| Adaptive policy | 67 |
| Static boundary | 59 |
| Hypothesis generation-only | 29 |
| Random | 21 |

Zero discrepancies across 100 negative-control trials. Synthetic suite, not a proof of universal superiority; white-box strategies see target constants, and Hypothesis uses generation only.

[V0.6 installable package and CI gate evidence](https://github.com/Bin-Zor/GhostBug-AI/actions/runs/48545259079).

## Deutsch — Kurzbeschreibung für Bewerbungen
GhostBug AI ist ein KI-unterstützt entwickelter Portfolio-Prototyp zur gezielten Erkennung logischer Softwarefehler. Eine adaptive Suchstrategie erzeugt Testdaten anhand von Grenzwerten und Verzweigungsabständen und vergleicht die Ergebnisse mit einer Referenzimplementierung. Reproduzierbare Gegenbeispiele werden vereinfacht und als JSON-, JUnit- oder SARIF-Bericht ausgegeben. Die Qualitätssicherung umfasst automatisierte Unit-, Integrations- und Browsertests sowie einen Vergleich mehrerer Suchstrategien anhand synthetischer Testfälle.

## Scope of 1.0
First scoped version of the portfolio tool, not a production-certified enterprise product. Requires explicit references and bounded integer inputs. Full C# projects, real-world comparative evaluation and independent security review remain future work.
