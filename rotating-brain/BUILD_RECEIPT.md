# Portfolio reconstruction receipt

**Decision: PILOT.** Scope is a self-contained, deterministic offline reference implementation and case study for the historical Rotating Brain. Baseline portfolio revision: `d5b748c`. Source inspection: original router source, routing policy and dated June verification records, inspected December 27, 2026. Source files and production configuration are unchanged.

The acceptance gates are ordered task routing; fallback on timeout, empty or failed response; auth-breaker skip and cooldown; pre-dispatch budget admission and conservative accounting; independent-family verification, with no silent same-family fallback; no prompt leakage in trace; no live provider calls, credentials or production contact data. Unknown task, exhausted route, missing/unknown producer and missing independent route must fail explicitly. Stop if any gate fails; fix and rerun. No external publication is part of this reconstruction step.

The original policy is not copied into this demo. The demo tightens two failure conditions visible in the original source, but is not deployed to the live router. Run `python3 -m unittest discover -s tests -v` and `python3 demo.py` from this directory. Independent re-review of the staged revision is a separate release gate.

**Independent review correction:** normalize and validate configured task aliases and invocation before family admission, reject duplicate canonical policies and malformed family labels, enforce a trusted case-normalized family taxonomy, and label the adapter output as unsanitized. Re-run the full suite after the repair.
