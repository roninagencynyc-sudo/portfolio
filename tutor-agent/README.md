# Employee Tutor Agent (offline demo)

An offline, standard-library Python demo of an employee tutor for workplace
workflow and AI-literacy training. It shows the architecture of a tutoring
service: lesson flow, a versioned curriculum, an input safety gate, per-client
progress storage, gamification, a read-only dashboard, and gates for
experiments and curriculum changes.

## Important: what this demo is not

- **No live AI model.** Tutor replies are fixed, deterministic placeholder
  strings. There is no call to any language model.
- **Stubbed grading.** Artifact grading checks the shape of the submission and a
  strict boolean flag. It does not evaluate quality.
- **No live voice.** Voice uses mock speech-to-text and text-to-speech adapters
  that pass bytes through unchanged.
- **No production authentication.** The local dashboard binds to loopback
  (127.0.0.1), rejects non-loopback Host headers, and uses a fixed synthetic
  demo identity. Role checks in the dashboard handler are demonstrated with
  caller-supplied roles in tests only.
- **Synthetic data only.** No accounts, network APIs or real employee data.
- The persona in `tutor_agent/prompt.py` and the five curriculum levels in
  `tutor_agent/curriculum/` are a generic demo sample.

## Architecture

| Module | Responsibility |
|---|---|
| `tutor_agent/engine.py` | Lesson sessions, spaced review rotation, server-graded level advancement, optional client/learner session binding |
| `tutor_agent/prompt.py` | Generic demo system prompt |
| `tutor_agent/curriculum.py`, `curriculum/*.json` | Read-only, versioned five-level demo curriculum |
| `tutor_agent/input_gate.py` | Heuristic secret redaction and prompt-injection detection; all input marked untrusted |
| `tutor_agent/storage.py` | Per-client directories, identifier validation, symlink refusal, atomic writes, protected progress fields |
| `tutor_agent/tools.py` | Least-privilege toolbox scoped to one client and one learner |
| `tutor_agent/gamification.py` | Per-client XP, streaks, ordered badges, opt-in leaderboard, PDF certificates |
| `tutor_agent/dashboard.py` | Read-only, role-checked, per-client dashboard and loopback HTTP demo |
| `tutor_agent/voice.py` | Voice session adapters (mock only in this demo) |
| `tutor_agent/experiments.py` | A/B experiment cards with fixed assignment and approval checks |
| `tutor_agent/improvement_loop.py` | Rotating improvement candidates and a fail-closed promotion gate |

### Structural guards enforced in code

These checks are enforced by the code itself:

- Learners cannot write `current_level`, `artifacts`, `sessions`, `weak_points`
  or `completed_levels`, including when a key is disguised with look-alike
  (for example fullwidth) characters, different letter case or extra spaces.
- Learner progress is stored in a `learners/` subfolder, separate from the
  per-client gamification file, so a learner ID cannot collide with it.
- A learner submission (`submit_artifact`) is stored as pending. A verdict
  supplied with the submission is ignored. A level advances only after the
  separate grader call (`record_grade`) records the boolean `True` for a
  pending artifact of the current level.
- Badges are awarded only for levels recorded as completed in the learner's
  stored progress, and only in level order. A caller-supplied artifact or
  verdict does not earn a badge.
- Experiment enrollment is denied by default. Synthetic demo learners must be
  marked explicitly, and real employees need both approvals.
- The local mock validation harness always reports `mock: true` and can never
  approve a promotion. Promotion requires a validator that explicitly reports
  `mock: false` and `external: true`.
- Spaced review schedules at most one due weak point per session, oldest first,
  and marks it reviewed so it rotates.
- Release actions (pilot, deployment, publication) require an explicit owner
  approval boolean.

### What is stubbed in this demo

- **Grading is a stub.** `record_grade` passes the verdict it is given through
  a stub grader that checks the artifact's shape and a strict boolean flag. It
  does not judge the quality of the work, and it trusts whoever calls it. In a
  real deployment the grader call must be restricted to a trusted grader, which
  this demo does not implement.
- **Identity is not authenticated.** Session binding to a client and learner is
  optional, and roles are supplied by the caller in tests. Nothing here proves
  who the caller is.
- **Detectors are heuristics.** They aim to catch common secret formats and
  injection phrasings while letting ordinary lesson questions through, but they
  are not a guarantee.

## Install and test

Requires Python 3.11 or newer (developed and tested on Python 3.13).

From the root of the portfolio repository:

```sh
cd tutor-agent
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -v
python3 -m compileall -q tutor_agent run_dashboard.py tests
```

Run the local dashboard demo:

```sh
python3 run_dashboard.py --port 8080
```

Then open http://127.0.0.1:8080. Do not expose the local demo to a network.

## Limitations

- The secret and injection detectors are heuristics and cannot guarantee
  detection of every secret or prompt injection. Never enter secrets or private
  records.
- Review interval, XP values, the learning-day rule and experiment sizes are
  placeholders marked UNVERIFIED.
- Dashboard progress is for learning, not HR scoring.
- Local data files are plain files; protect the data directory with operating
  system permissions. `.gitignore` excludes local data and environment files.
- This demo is not a production security boundary or identity provider.

## License

All Rights Reserved. See [LICENSE](LICENSE).
No permission to use, copy or modify this code is granted without prior written
permission.
