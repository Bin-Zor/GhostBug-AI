# Reproducible benchmark — synthetic examples

Local execution; 30 seeds per example (7–36). Same test budget per method within each example.

| Example | Budget | Guided hits | Random hits | Guided median (hits only) | Random median (hits only) |
|---|---:|---:|---:|---:|---:|
| Rare shipping discount boundary bug | 200 | 30/30 | 0/30 | 72.5 | — |
| Off-by-one discount threshold | 100 | 30/30 | 1/30 | 11.0 | 99 |
| Unhandled division by zero | 100 | 30/30 | 1/30 | 5.0 | 73 |

These are small, intentionally seeded examples that favor boundary-oriented search. No real-world generalization or statistical significance is claimed. Random misses are not proof that the guided strategy will always win. The benchmark excludes the cost of code parsing and uses executed unique inputs rather than wall-clock time.

Reproduce using the commands in README and the respective JSON specifications.
