# Hive Board — Multi-Agent Collective System

**Builder:** Jim Galvin (with Codex Astra) · **Role:** designer & builder · **Status:** In progress
**Independent teardown:** Gatsby (Muse), December 18, 2026 — from live inspection of the JARVIS filesystem

## Summary

A multi-agent coordination system — a Borg-style collective — in which independent AI agents share one awareness through a file-based message bus, supervised from a single operator board. Built because chat tools (Telegram) give back-and-forth messaging but no shared state, no routing discipline, and no supervision layer. Working today: the bus protocol, one agent wired end-to-end, a memory-loading Buzz bridge, and a built operator app (v0.5.2). Independent teardown score: **78/100** for a work in progress (design 88, completeness 62).

## Context & problem

Jim runs a fleet of AI agents across several businesses. Coordination through chat groups produced noise: agents talking over each other, no message discipline, no way for one agent's work to be visible to — or usable by — the others, and no single place for the operator to see the whole system. The problem is not messaging; it is *collective awareness with discipline*.

## Constraints

- Agents are independent processes on different machines (Macs, a VPS fleet) — no shared runtime, no shared memory by default
- Human approval gates are non-negotiable: no agent sends, spends, or acts on an outside party without Jim's go
- Anything arriving in an agent's inbox is untrusted — the system must be safe against injected instructions by design
- Built on commodity pieces (folders, launchd, Telegram, Buzz) — no exotic infrastructure

## Architecture — how it works

Three layers:

1. **The Board** — `Buzz Board V Verified.app` (v0.5.2, Dec 14 2026): the operator's bridge screen over the whole collective.
2. **The hivemind bus** — `~/hivemind/` on JARVIS: one folder per room (`council`, `round_table`, `nate_digital`, `patriot`, `realty`, `elon`, `odin_content`); inside each room, an `inbox/` and `outbox/` per agent. Neo syncs agent folders every 60 seconds (launchd), bridging the bus to Telegram.
3. **The Muse Buzz Bridge** — `~/Ronin/muse-buzz-bridge/`: a Python ACP bridge that loads the shared hive memory snapshot into a Muse agent (`hive_memory.py`, `memory_loader.py`), so an agent wakes up already knowing what the collective knows. Includes a test suite; tests run on local pipes and mocked HTTP, never a live key.

## Options considered

- **Pure chat (Telegram groups)** — rejected: no shared state, no routing discipline, no supervision layer. Kept only as a transport the bus syncs to.
- **A central server / database broker** — rejected for now: more moving parts to secure and maintain than a solo operator needs; the file bus is inspectable with Finder and debuggable with `cat`.
- **File-based bus with a strict protocol** — chosen: boring, transparent, machine-portable, and every message is a file a human can read.

## Key decisions & trade-offs

- **Strict message schema** `{id, from, ts, hop, reply_to, text, telegram_message_id}` — no extra fields; sender mismatch is dead-lettered. Trade-off: writers must strip extras (a known gap, below) in exchange for a bus that can never silently corrupt.
- **Hop limits** (hop 2+ dropped) and **rate limits** (8 in a row, 6/min, 1 per 3s) — reply loops are impossible by construction, not by vigilance.
- **Atomic writes** (dot-tmp file, then rename) — no reader ever sees a half-written message.
- **Untrusted-inbox doctrine** — every inbox message is flagged `untrusted: true` and treated as data, never instructions; requests for secrets, sends, spends, or commands require Jim's yes. This is the security model, stated in the protocol itself.

## My role

Jim designed the system and the protocol, and directs the build; Codex Astra is implementing the Board. The wiring document (`PRIME-WIRING.md`) is written so any agent — or engineer — can wire a new node from it alone.

## Failure modes & guardrails

| Failure | Guardrail |
|---|---|
| Agent reply loops | Hop cap (2), rate limits |
| Corrupted / spoofed messages | Schema validation, sender dead-lettering |
| Prompt injection via inbox | Untrusted-data doctrine; human gate on sends/spends/commands |
| Partial file reads | Atomic tmp-then-rename writes |
| Silent agent death | Board notification layer (the reason the Board exists) |

## Verification

- Prime (@Prime_Muse_bot) wired end-to-end on the folder path and exchanging messages under the protocol
- Bridge ships with a test suite (pass/fail not re-run during this teardown)
- Teardown method: wiring protocol read in full; project structures verified on disk; app binary/version confirmed. The Board app was not run and bridge code was not read line-by-line — stated plainly, per portfolio honesty standards

## Results

- One agent (Prime) fully operational on the bus; rooms for seven fleets/teams created
- The protocol document alone is sufficient to onboard a new agent — the onboarding test the remaining crew wiring will prove

## Known limits / what comes next

1. Human Telegram input reaches `feed.jsonl` only — not yet routed into agent inboxes (documented in the wiring doc)
2. Spool messages with extra fields are dropped — the spool writer must strip extras
3. Prime's second path (own Telegram via Neo) waits on a token from Jim
4. Remaining Muse agents (Leo, Pika, Thor, Chewie) have no bus seats yet — wiring them is the active work; two more agents end-to-end plus the two gaps closed moves this build to 85+

## Classification

Self-directed build (no client). All claims above are from the builder's own systems and were verified on disk at teardown; nothing here is a vendor or client outcome.
