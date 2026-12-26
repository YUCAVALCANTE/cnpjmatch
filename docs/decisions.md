# Protocol decisions

## 2026-12-26 - v0.1.0
- Commercial name CNPJMatch replaces planned Nexus / nexus-cnpj. Repository, package, import and CLI use cnpjmatch.
- Evidence, not asserted truth: unique checksum-valid key with no contradictory evidence is exact_key; all fuzzy/duplicate/conflicting cases require review. No registry validation or automatic identity assertion.
- Fuzzy blocking uses normalized municipality and shared meaningful name token; score is deterministic, not probability. Threshold and truncation recorded. No forced one-to-one assignment. No input mutation or telemetry.
- Checksum implementation follows ODE-Alfa's convention (Apache-2.0); no external reference dataset.
- All test and benchmark inputs are constructed fixtures. IDs/keys are illustrative and not verified against real companies. No real-data accuracy claims or benchmark comparison.
- CLI output stores source filename, bytes, SHA-256; no raw CNPJ or names in the output (source IDs may nevertheless include sensitive data). Users must protect reports and validate reference datasets separately.
- CI gates release; TestPyPI verification precedes manual approval in pypi environment.
