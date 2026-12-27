# Reproduction receipt

- Date: 2026-12-27. Portfolio worktree base: `d5b748c`. Scope: new isolated public-reference directory only. No production adapter, live model, install, deployment, spend or private records.
- Objective: explain the distinct Meter and ICM layers from the dated internal case-study evidence, and demonstrate deterministic context selection and usage accounting on synthetic data.
- Decision: **PILOT**. The existing single-response ledger match and staged-workflow evidence are useful but not enough to claim fleet coverage or savings. A small offline reference is reversible; a provider-connected rewrite is outside scope.
- Sources: December 23 staged Meter case study and portfolio build blueprint, December 15 ICM dry-run routing map and verification instructions. Historical observations are qualified as saved evidence, not a current provider rerun.
- Acceptance: exact manifest hashes and selected paths; fail closed on tampered/missing context or reservations outside cap; duplicate receipt replay accepted without double-counting, changed replay rejected; unavailable usage remains unresolved; deterministic paired baseline/staged work units with identical oracle; no provider credentials, network or payloads in ledger.
- Execution boundary: three bounded corrective passes at most; stop on verified scope success, blocked acceptance or independent reviewer failure. Independent review is separate from builder tests and pending.

## Builder execution and observed checks

- Pass 1: created a manifest-backed synthetic fixture, local ledger and paired offline benchmark. Baseline 264 input proxy units, staged 67; both 6 output proxy units with identical deterministic oracle outputs. Initial 16 tests passed.
- Pass 2: anchored the fixture manifest digest to prevent resealing a changed context as approved; normalized invalid-root errors and bounded integer counts. Re-ran all 17 tests: PASS. Repeated demo output matched.
- God Mode builder receipt: checked that fixture values are synthetic, historical claims are limited to the dated case-study and ICM receipts, and no prompts or private records are stored in the ledger. This is builder validation, not a separate red-team verdict.
- Pass 3 (independent feedback): same-total input/output allowance drift previously passed replay; unresolved pending work did not block another reservation with sufficient budget. Store both limits separately, reject drift, hold sequential dispatch until receipt reconciliation, and enforce both allowances independently. Added three regressions; all 20 tests PASS. The unchanged paired fixture still reports 264 vs 67 estimated input units, 6 outputs in both modes, identical oracle.
- Release gate: independent re-review of this corrected revision before publication.
