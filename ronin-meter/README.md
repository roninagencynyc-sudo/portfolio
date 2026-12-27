# Ronin Meter + ICM: auditable usage and stage-scoped context

**Jim Galvin · private implementation documented December 23, 2026; offline public-reference pilot December 27, 2026.**

I built these as two related controls for an agent fleet. **Ronin Meter** makes usage traceable to a workflow rather than just a provider-wide quota. **ICM** (Interpretable Context Methodology) uses folder and stage boundaries to decide which instructions and evidence a worker needs. Meter observes usage; ICM selects context. Neither, on its own, proves a reduction in model consumption.

## Architecture and engineering trade-offs

```text
task manifest ──> approved stage context + content hash ──> work adapter
                        │                                    │
                        └─ planning-budget reservation        └─ usage receipt
                                      │                           │
                                      └───── local ledger <───────┘
                                               │
                                operator: proceed / hold / review
```

- A normalized SQLite ledger can distinguish measured, estimated and unavailable usage. Provider quota counters alone cannot attribute work to stages.
- A stage reads explicit instructions and versioned evidence instead of an entire folder. Required evidence is held if missing or changed, never silently truncated.
- Usage is accounted for independently of the task payload. IDs, counts, states and content hashes suffice for this reference; prompts, customer data and credentials are excluded.
- A budget reservation is a new public-reference control, not a claim about the private system's enforcement. Idempotent attempt and receipt processing makes retries observable without counting the same event twice.

## Historical evidence (saved records, not a new live run)

The December 23 staged portfolio case study records the following:

| Source evidence | Recorded result | Boundary |
|---|---|---|
| One-shot approved provider canary | 14 input + 4 output = 18 observed tokens, matched to one ledger row; response-reported cost $0.000003 | One response; no fleet or spend claims |
| Read-only ledger inspection | 24,128 advisory routing records, one measured usage event | Advisory records are not provider calls or measured tokens |
| Independent activation audit | 65 isolated checks in saved evidence | Historical; not a current deployment verification |
| Primary behavioral fixtures | 28 tests in saved evidence | Not a production rerun |

The December 15 ICM dry-run evidence independently describes stage-specific instructions, sealed packets and verification. Its final saved summary records **3 consecutive fixture passes, 15 negative checks and 0 live actions**. That is evidence about packet integrity and local handoffs, not actual provider-token savings.

The private Meter remained an observation prototype; complete fleet ingestion, provider-price reconciliation, atomic cross-worker budgets and production enforcement have not been demonstrated here. The original evidence is privately retained; this portfolio includes sanitized aggregates only.

## Run the reference

Python 3.10+ standard library; no account, dependency install or network is required.

```sh
cd ronin-meter
python3 -m unittest -v test_meter.py
python3 meter.py
```

Folder layout:

```
fixtures/context/
  manifest.json             # stage allowlist + required file digests
  01-intake/instructions.txt
  02-build/instructions.txt
  03-review/instructions.txt
  reference/schema.txt
  reference/irrelevant.txt  # unrelated synthetic history
```

The code pins the approved fixture manifest hash. Each stage verifies its selected paths and file bytes; the full-context baseline instead loads every declared file. The ledger reserves a bounded input-size proxy plus an output allowance before dispatch. It records normalized receipt counts by category, stores input and output allowances separately, rejects conflicting duplicate attempts or receipts, and holds on missing or over-reservation usage. An unresolved attempt keeps its run in PENDING and blocks any new dispatch until reconciled, including after restart; exact attempt replay returns false and is never a new dispatch. Unknown usage stays unknown, not zero.

## Reproducible offline benchmark

The three-stage fixture runs the same deterministic oracle, once with all declared context and once with stage-specific context. Whitespace-delimited units are a **synthetic context-size proxy**, not model tokenizer counts.

| Metric | Full-context baseline | Stage-scoped |
|---|---:|---:|
| Attempted stages | 3 | 3 |
| Input proxy units | 264 | 67 |
| Output proxy units | 6 | 6 |
| Oracle output equivalence | identical | identical |

This is a narrow structural demonstration of selective loading with unchanged synthetic outputs. It is **not** an LLM benchmark, accuracy estimate, billed cost comparison, enterprise savings percentage or provider budget guarantee.

The 20 offline tests cover the paired fixture, required context missing/tampered, unapproved resealed manifest, path traversal and symlinks; they also exercise persistent replay records, conflicting receipts, pre-dispatch budget limits, unavailable usage, independent allowance enforcement, same-total reservation drift, unresolved restart recovery and strict integer validation.

## What remains

A production extension needs trusted manifest approval externally, provider-specific token accounting, authenticated normalized receipts, actual model-token estimates and caps, pricing snapshots, concurrency and crash-reconciliation tests, and a quality-equivalent benchmark across representative tasks including retries. Real providers must be deliberately opted in. This demo assumes a trusted local process and controlled fixture directory; it is not a hostile-filesystem or multi-tenant security boundary. It has no paid-model adapter, web UI or automatic deployment.

Next test: feed identical task sets to full and staged context under identical model settings; measure actual input/output, cache usage, retries, cost, latency, correct holds and task quality. Report all attempts, not just successful ones.
