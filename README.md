# Jim Galvin | AI Systems & Agent Orchestration

**Forward-deployed engineering · Multi-agent architecture · Operational reliability**

I design agent systems around real business workflows: when to delegate, what context to supply, how to verify a result, when to stop, and how to make the next decision observable. My background as a retired New York City detective informs how I approach engineering: establish provenance, challenge assumptions, and distinguish evidence from inference.

## Selected engineering case studies

| Project | Engineering focus | Evidence |
|---|---|---|
| [Hive Board — Multi-Agent Collective](hive-board/README.md) | Shared agent awareness, message delivery, deduplication and fleet supervision | In-progress system; case study includes original teardown assessment |
| [Norse Council — Multi-Model Deliberation](norse-council/README.md) | Independent proposals, anonymous peer critique, quorum and synthesis | May 2026 implementation records; runnable offline reference |
| [Rotating Brain — Model Routing & Governance](rotating-brain/README.md) | Task-aware policies, fallback, cost ceilings, circuit breakers and independent review | June 2026 implementation and migration evidence; runnable offline reference |
| [Ronin Meter & ICM — Context and Token Governance](ronin-meter/README.md) | Stage-scoped context, usage receipts, budget reservation and reconciliation | December 2026 evidence; reproducible synthetic reference |
| [Odin Content Production Project](odin-content-factory/README.md) | Multi-stage media production, provenance, artifact integrity and release approval | Private media pilot and asset-verification receipts; runnable offline reference |
| [Employee Tutor Agent](tutor-agent/README.md) | Skills training, curriculum state, learner isolation and gated improvement | Runnable offline architecture demo; provider and grading adapters are mocked |

## Architecture perspective

These case studies explore complementary engineering problems across the agent lifecycle. The diagram is a conceptual map of the portfolio, **not a claim that all projects operate as one deployed system**.

```mermaid
flowchart TD
    A["Operator / mission"] --> B["Hive Board · coordination"]
    B --> C["ICM · scoped context"]
    C --> D["Rotating Brain · model policy"]
    D --> E["Execution"]
    E --> F["Norse Council · independent review"]
    D --> G["Ronin Meter · usage evidence"]
    E --> G
    F --> H["Human approval / next action"]
    E -. Example workflow .-> I["Odin · content production"]
    E -. Example workflow .-> J["Tutor · employee learning"]
```

### Design principles

- **Authority before execution.** Separate a recommendation from permission to spend, send, publish or modify production.
- **Provenance over confidence.** Record source, revision, run state and evidence; distinguish a verified output from a model's assertion.
- **Bounded resource use.** Route by task and cost policy; record actual usage separately from estimates and stop when a safety budget cannot be enforced.
- **Independent validation.** Challenge consequential output with a separate perspective; preserve dissent, failures and remaining uncertainty.
- **Recoverable operations.** Prefer isolated work, idempotent state changes and explicit stop conditions over uncontrolled retry loops.

## Reproduce the public references

The reconstructed Council, Router, Meter and Odin examples are Python standard-library exercises with deterministic synthetic inputs. They do not call any live model provider or require credentials. Their README files contain individual run and test commands. The Tutor Agent has its own test instructions and dependencies.

Each case study distinguishes the original system from the public reference, and verified historical outcomes from mock tests. Private client records, operational configuration, credentials and production assets are intentionally excluded.

## Reading the evidence

The most useful artifacts are the architecture decisions, failure modes, tests and limitations in each case study. Historical receipts are described with their original date and scope, while the runnable references can be checked independently. The repository is a portfolio of engineering work and controlled demonstrations, not a claim that every system is production-ready or that experimental results generalize.
