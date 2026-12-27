# Norse Council — Independent Model Deliberation

**Original build: May 2026 · Portfolio release: deterministic offline reference · Status: prototype**

## Problem

A single agent can sound confident while missing a decision-critical concern. For expensive or difficult-to-reverse choices, I wanted a repeatable process that exposes dissent before a recommendation reaches a human operator. The objective was not to generate three versions of one answer, but to use genuinely different model lineages and structured review.

## Original design

| Role | Original implementation | Lens |
|---|---|---|
| Odin | Claude Opus | Strategic impact |
| Tyr | Codex CLI | Execution and feasibility |
| Heimdall | Gemini Pro | Risk and blind spots |
| Chairman | Separate synthesis stage | Evidence reconciliation and decision brief |

```text
                    Decision under review
                             |
          +------------------+------------------+
          |                  |                  |
        Odin                Tyr             Heimdall
          |                  |                  |
          +------------------+------------------+
                             |
                   Quorum -> shuffle labels
                             |
               Parallel blinded peer critiques
                             |
                  Chairman sees provenance
                             |
                Recommendation + dissent
                             |
                       HUMAN DECISION
```

The original council dispatched advisors concurrently with different roles, shuffled proposal attribution into anonymous labels for peer review, and restored attribution only for the synthesis and audit. It supported two surviving advisors when one proposal failed. The historical system retained a decision record and machine-readable session telemetry. The design notes credit earlier LLM Council work by Andrej Karpathy and a multi-agent skill pattern by Ole Lehmann; the three-role adaptation is mine.

## Decisions and trade-offs

- **Parallel independent proposals rather than serial consensus:** less waiting and less initial anchoring on another model's view; a failed or slow provider can still affect completion.
- **Shuffled labels rather than displayed model names:** limits explicit brand and positional bias, but prose may identify an author and common model training can still produce correlated mistakes. Anonymity is not guaranteed.
- **Quorum and explicit failures rather than fabricated votes:** partial results are useful when enough contributors survive; an absent voice is not evidence of agreement. The demo requires at least two usable proposals and two valid critiques.
- **Separate synthesis rather than automatic execution:** preserves disagreement and provenance for human judgment. Neither majority support nor a model-written verdict establishes truth or authorization.

## Evidence and limits

Historical private implementation records dated May 10–13, 2026 describe the stages and early tests. A May 11 first-run report recorded a partial-provider failure and continued with two advisors. A separate May 13 session record reports all three advisors responding in 78 seconds. Those are dated historical records, not a new benchmark; live provider availability, cost, model versions, and production behavior have not been revalidated for this portfolio entry. That session's own postmortem noted that synthesis did not fully surface a dissenting caveat: rereading original evidence remains necessary. No private questions, answers, operational logs, credentials, or provider integration code are published here.

## Run the public reference

Requires Python 3.10+; standard library only. From this directory:

```sh
python3 council.py --seed 7
python3 -m unittest -v test_council.py
```

This newly written, provider-free reconstruction demonstrates the orchestration contract with fixed synthetic inputs. Three mock proposal callbacks run concurrently; valid proposals are shuffled into labels with a reproducible seed. Surviving advisors receive an immutable tuple of label/text pairs, not the attribution map. Critiques are collected concurrently; malformed labels and provider-style exceptions are recorded as failures. The coordinator exposes the attribution map and each review in the final JSON receipt. Its deterministic chairman suggests only a strict majority or leaves the result unresolved. Every result requires human approval; no decision is executed.

Unlike the original implementation, this reference uses simple vote counting in place of LLM-based synthesis and a stricter review quorum. It demonstrates stage isolation and failure handling, not judgment quality. The included tests cover stage concurrency and separation, label mapping, deterministic replay, degradation on errors/empty output, both quorum gates, invalid critiques, divided review, two-review agreement, configuration validation and CLI output.

**Known limits:** all proposals and reviews are synthetic; there are no model calls or live provider credentials, no integration with production jobs, no persistence of real decisions, no deadlines/cancellation for arbitrary untrusted callbacks, no full secret or PII detector, and no independent model-quality or latency benchmark. Do not add client records or production credentials to the demo. Before connecting live providers, implement bounded deadlines, isolation, privacy screening, budget caps, refusal/fallback policies, reviewer conflict checks, and tests against independently graded real decisions.
