# Rotating Brain — policy-governed multi-model routing

**Built:** June 2026 · **Portfolio reconstruction:** December 2026 · **Status:** historical implementation documented; offline reference router tested. Not a live service or a claim of current heterogeneous routing.

## Problem

As automation spread across multiple machines and projects, choosing one LLM permanently per agent made reliability and cost depend on that one provider. Existing callers also had their own fallback logic. A provider outage, unexpected authentication error or expensive route could interrupt a workflow or silently increase cost. I wanted agents to retain their assigned responsibility while their reasoning back end could change.

## Decision

Rather than replace the existing provider adapter layer, I built a policy layer over it. A task class selects an ordered route list. Each candidate passes availability, budget and model-independence rules; failed candidates are logged and the next route is attempted. One compatibility adapter maps legacy helper calls into the same policy layer.

```text
                  TASK CLASS + PRODUCER FAMILY (for review)
                                   │
                 routing policy / ordered candidate list
                                   │
           ┌────────────── admission gates ──────────────┐
           │ independent family │ breaker │ budget limit │
           └─────────────────────────┬───────────────────┘
                                     │
                          provider adapter boundary
                           │                    │
                      valid response       classified failure
                           │                    │
                 result + structured trace     └──► next candidate
                                     │
                           no eligible candidates
                                     ↓
                           explicit unavailable result
```

Providers and cost semantics are separated from application responsibilities. This is routing (choose the right candidate), not the Norse Council deliberation workflow (ask several advisors independently, critique, synthesize). Independent verification means a different **model family**, not just a second invocation of the same model. The original governance goals were:

- Configurable task-specific sequences across local models, subscription-backed CLIs, and explicitly permitted API tiers.
- Fallback on rate limits, timeouts and empty responses; authentication failure opens a per-model circuit breaker.
- Per-run and per-day cost governors; restricted provider access rules.
- Route provenance, fallback depth, latency, estimated token cost and structured operational logs.
- Separate producer and reviewer model families when verification was requested.

## What the original evidence shows

These are **historical internal verification receipts**, reviewed for this public case study, not measurements from the demo below or renewed provider tests. Raw records contain private operations and are not distributed.

| Date | Evidence recorded | What is not established |
|---|---|---|
| Jun 13, 2026 | Six named proof categories passed; ten task-class checks passed. Categories included forced primary failure, cost downgrade, authentication breaker, dual-family review and log checks. An empty-response defect was discovered and corrected. | Current provider availability and current model cost. |
| Jun 14, 2026 | Static migration on two runtimes and shared mirror: scanned 323 agent + 317 workflow files on the primary runtime, 315 compatibility imports; second runtime 8 + 15 files, 6 imports. | Full live-provider end-to-end behavior was not rerun. |
| Jun 18, 2026 | Primary runtime migration scan: 705 files, 320 compatibility imports; three synthetic task mappings exercised across the runtimes. | 12 direct provider bypass findings remained on the primary runtime; not complete operational adoption. |
| Jun 21, 2026 | Primary runtime: 708 files scanned, 320 compatibility imports, five router eval cases passed; dry-run panel path passed. | 12 unallowed direct text-provider bypass findings remained. No live provider panel validation. |
| Dec 27, 2026 | Static inspection of current version-2 policy: 21 of 22 task classes each list only GPT-5.5; one lists Claude Opus. | Present-day diverse fallback and independent verification are not proven by historical success. |

The related **Ronin Rotating Mind** dispatcher also exists: a June 27 bridge routes chat-agent tasks into the same shared Brain layer. A September 15 design proposed loading local model weights on demand from a separate model warehouse and evicting idle models. The design record labels that extension **proposed, not built or validated**; it is not included in the offline router.

The migration counts come from dated verification notes. They indicate what was scanned and what import patterns were found, not the number of agents running or a performance benchmark. The latest routing policy illustrates the difference between architectural capability and enabled behavior. It currently concentrates routes; I would not market that configuration as autonomously switching between multiple model families.

## Design tradeoffs and improvements

| Decision | Benefit | Cost / limitation |
|---|---|---|
| Governance layer rather than rewrite | Existing workflows preserve their interfaces | Old direct provider paths must be inventoried and migrated separately |
| Ordered fallback rather than a single model | Degradation can complete a workflow | No guarantee every fallback can fulfill the same task or quality bar |
| Family-independent verification | Avoid treating a same-family recheck as independent | Fewer eligible reviewers, and different family is not proof of factual correctness |
| Conservative pre-admission budget | Refuse an invocation whose reserved maximum exceeds a cap | May underutilize allowance; live usage reconciliation is not implemented in this demo |

Two important edge cases surfaced during source inspection: the historical router preserved the original candidate list if family exclusion produced no eligible route, and its budget downgrade could preserve the original paid list if there was no free candidate. It also checked earlier spending against the cap rather than reserving estimated worst-case usage before the next call. These create failure modes under a single-family configuration or an exhausted budget. **The demo deliberately tightens them:** a missing independent reviewer must return unavailable; a budget-denied candidate is never called; each paid attempt reserves a maximum charge before invocation. These are portfolio reference design improvements, not patches to the live router.

## Run the offline demonstration

The included implementation uses Python 3.10+ and only the standard library. There are no network calls, accounts, provider credentials or real client records. Adapters are synthetic Python functions. Routes carry hypothetical integer budget units; nothing here quotes or meters a provider's real prices.

From this directory:

```sh
python3 -m unittest discover -s tests -v
python3 demo.py
```

The demo produces three short JSON trace entries: a failed primary build route with a successful fallback; a verification call explicitly refusing the producer's family; then a new request skipping the tripped primary and budget-denied paid route, selecting a zero-unit local mock instead. It ends with the budget totals. Tests cover 17 distinct policy behaviors, including ordered degradation, circuit reset, each budget independently, exact boundary, same-family-only and unknown-producer denial, reviewer exhaustion, unknown task, and trace privacy. The only demo task classes are `BUILD`, `ROUTINE`, `VERIFY` and `REVIEW`. Configuration and calls share canonicalization (case-insensitive, trimmed); `VERIFICATION` and `VALIDATION` alias `VERIFY`, `CRITIC_REVIEW` aliases `REVIEW`. Unknown tasks and duplicate canonical policies are rejected instead of falling through.

### What's included

- `router.py` — small typed reference implementation with an injected clock and synchronous mock adapters.
- `demo.py` — deterministic synthetic trace output, without prompts or raw exception messages.
- `tests/test_router.py` — standard-library behavior and regression tests.
- `BUILD_RECEIPT.md` — preparation and validation scope.

## Known limitations / next step

This intentionally is not a production gateway. It supports one process and sequential requests with in-memory state, mock-configured cost ceilings, and a synthetic family taxonomy. Family identifiers are trusted administrator policy, restricted to simple ASCII tokens and normalized for case; different labels are not proof of different model lineages. `Result.output` is an unsanitized adapter response, not an audit log: never blindly serialize the entire result or expose its output. The demo emits only policy metadata and attempt reasons. A route's success means a nonempty reply was returned, not that it was correct or constituted a passed review. Real deployment requires trusted model-family metadata, adapter-bound credentials, atomic distributed budget reservations and settlement, durable breaker and audit state, content-safety and data-governance checks, and representative quality evaluations. Historical direct-provider bypass debt must be addressed before claiming fleet-wide enforcement. The next measured milestone is a controlled heterogeneous-route pilot using permitted interfaces with fixed tasks, recorded actual costs, failure injection, and separate review; the offline tests alone cannot authorize it.
