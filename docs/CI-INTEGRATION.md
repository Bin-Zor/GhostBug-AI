# CI integration / Integration in Unternehmensprojekte

V0.6 offers a batch CLI for explicitly configured bounded expression and C# source-pair checks. It is not a general project scanner or production security certification.

Run from the repository root:

    python -m ghostbug.integration examples/ci/config.json --json reports/ghostbug.json --junit reports/ghostbug.xml --sarif reports/ghostbug.sarif

The demo contains two deliberate discrepancies and should exit 1. A clean suite exits 0 (no discrepancy found within the budget, not proof of correctness). An incomplete analysis (invalid oracle evaluations or unselected target methods), configuration error or I/O error exits 2. Incomplete takes precedence over discrepancy. Invalid configuration can prevent report creation.

Config paths are relative to the config directory and cannot resolve outside it. Each case has a unique ID, a kind (expression or csharp), file paths and optional seed/budget/strategy overrides. See examples/ci/config.json. Total work is capped. Reports contain input values, observed results and source hashes; treat them as confidential when analyzing proprietary logic. No data is sent to any external AI service.

JSON is the detailed report; JUnit XML communicates discrepancies and incomplete checks to CI tools; SARIF 2.1.0 describes discrepancy findings only. SARIF paths are relative to the configuration directory; adjust to the consuming platform's source-root mapping. GitHub code scanning upload is not configured and depends on repository permissions and features.

## Integrating into a project

Install the wheel or install from a reviewed pinned commit. Copy a configuration into the project with reference logic and integer bounds. Run ghostbug-ci on pull requests, then upload reports even when the check fails. For an example see examples/ci/github-actions.yml. Review the referenced tool version before enabling the gate. The fixture workflow is an example, not installed into any third-party repository.

## V0.5 measured baseline

The successful CI run https://github.com/Bin-Zor/GhostBug-AI/actions/runs/48398901047 reported guided 73/80, learned 67/80, static boundary 59/80, Hypothesis generation-only 29/80, random 21/80. All five methods reported zero discrepancies on 20 negative-control trials each. These are synthetic data, not general real-world superiority. Guided remains the default.
