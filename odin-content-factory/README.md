# Odin Content Production Project

**An agent-assisted content assembly line with mechanical QA, source and asset provenance, bounded model use, and human release gates.**

Status: private operational pilot verified December 26, 2026; public reference demonstration is offline, synthetic, and substantially smaller than the private system.

## Why it exists

Producing multiple campaign variants from a brand kit requires both creative judgment and operational discipline. Unbounded prompting consumes context and budget; a visually plausible draft can still contain unsupported claims, wrong-account branding, unlicensed source material, or a premature publish action.

Odin separates creative work from authority to release it. Models contribute research, copy, visual direction and critique. Ordinary deterministic tools handle composition, hashing, validation and packaging. The intended outcome is human-reviewable, differentiated content, not maximum asset count.

## Workflow

```text
Brand kit + rights + audience + offer + source claims
                        |
                scoped run and queue
                        |
       research -> script -> visual direction
                        |
       local composition / captions / asset render
                        |
       mechanical verifier + editorial review
                        |
     integrity manifest -> private review package
                        |
          exact owner and human authorization
                        |
        optional external release (not in demo)
```

Each run has isolated stage folders and receipts. Scoped per-role context replaces repeatedly loading an entire business knowledge base. Missing source support, incorrect destination, broken provenance, failed technical QA, or missing human permission blocks handoff. The research, writing and critique routes can be differentiated by task; rendering and routine checks don't need model calls. The private pilot used local deterministic media tooling, including FFmpeg and stock narration, plus supervised writing and visual direction.

### Reproducible historical evidence (reviewed December 27, 2026)

| December 26 evidence | What was actually checked |
|---|---|
| Hybrid pilot V4 | Independent read-only inspection of the delivered MP4 reported 54.191333 sec; 1280 × 720; H.264 video and AAC audio. |
| Transcript fidelity | Stored Whisper comparison: 160 reference words, 160 recognized words, sequence similarity 1.0. Caption approval remains false. |
| Review and scope | Stored critic verdict PASS; final manifest records approved=false, publish=false, external_sends=0. Critic assessed source/script/metadata, not visuals. |
| Independent historical red team | Private dated QA report records seven ordinary fault cases and eight adversarial re-sealing/root-injection cases rejected after hardening. Those results are historical, not rerun here. |
| Private batch production | Separately counted 18 review PNGs and six MP4s. All 121 listed file hashes matched the saved receipt on December 27. Stored ASR comparison reported exact normalized-word matches for each of the six videos. |
| Cost observation | The hybrid pilot records 1,102 input + 135 output tokens for a fresh local critic and 469 input + 261 output for reused earlier local research. No double-counting: 1,237 fresh tokens vs 730 reused historical tokens. Stored provider fees were $0; failed and unmeasured attempts and electricity are excluded. |

Evidence was inspected directly from the original private run manifests, media metadata, file inventory hashes, ASR receipts and its dated QA report. No proprietary campaign assets, raw client data, historic keys or private implementation source are published here. The original manifests are retained privately; the demo tests below reproduce the illustrated mechanism, not those original production numbers.

## What the private pilot does **not** prove

- Not an autonomous, general-purpose writing or editing service. A local writer failed a fictional-disclosure gate; the successful hybrid run used supervised writing and visual direction. The sample has stock narration and static cards rather than authentic founder performance or a fully edited long-form episode.
- No independent visual creative success, audience retention, booked calls, sales or ROI established. Exact ASR words do not prove caption timing or voice quality. Human creative review remains necessary.
- No live publishing, paid rendering, production deployment or autonomous customer engagement is claimed for these pilot runs. The batch receipt is private-review-only. The source authentication flag in that batch receipt is false; hash integrity is not proof that claims or rights are independently authenticated.
- Canonical Meter integration was not connected on the pilot host, and measured token savings from the folder system are not established. The canonical harness verifier was not available there. Local harness structure checks are not a full canonical endorsement.

## Public reference demonstration

This is newly authored, synthetic teaching code, not extracted private runtime code. It demonstrates separate role-held review and human approval receipts, an HMAC-bound exact bundle and manifest, independent content hash checks, and fail-closed checks for a private review handoff. The gate requires three distinct 32-byte HMAC keys, rejecting variable-length trailing-zero aliases. The example derives public, deterministic role keys solely for reproducibility; real deployments require independently generated, privately held keys. HMAC only authenticates possession of the relevant key; it does not identify a real reviewer or protect against a fully privileged local process. Human authority and technical passing evidence are distinct. Nothing here renders media, contacts providers, changes client data, or publishes externally.

Requires Python 3.10+; no dependencies, accounts or network.

```sh
python3 -m unittest -v test_odin_demo.py
python3 odin_demo.py
```

The CLI prints a private-export-disabled synthetic review result, then a valid simulated handoff decision and a blocked altered-asset decision. No output is actually sent anywhere, even on a passing decision.
