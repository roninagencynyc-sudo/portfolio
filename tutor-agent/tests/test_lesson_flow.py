"""Contract for the local text tutor; all data here is synthetic."""
from datetime import date, timedelta

import pytest

from tutor_agent.config import TutorConfig
from tutor_agent.engine import TutorEngine
from tutor_agent.prompt import build_system_prompt

STEPS = ["plain_first", "example", "pitfall", "explain_it_back", "exercise", "quick_quiz"]


def test_lesson_order_and_handoff_are_recorded(tmp_path):
    engine = TutorEngine(data_dir=tmp_path)
    session = engine.run_session(client_id="c", learner_id="a", topic="agents")
    assert [step["type"] for step in session["steps"]] == STEPS
    assert all(step["content"] for step in session["steps"])
    assert set(session["handoff"]) == {"highest_leverage_gap", "question", "next_correction"}
    assert all(session["handoff"].values())
    assert session["handoff"]["question"].count("?") == 1
    assert engine.read_progress("c", "a")["sessions"][-1]["handoff"] == session["handoff"]


def test_review_interval_is_configurable_placeholder_and_review_is_due(tmp_path):
    config = TutorConfig(review_interval_days=7)
    assert config.review_interval_days == 7
    assert "placeholder" in config.review_interval_days_status.lower()
    engine = TutorEngine(data_dir=tmp_path, config=config)
    today = date(2026, 12, 18)
    # Seed synthetic weak points through the trusted store; learner writes cannot set weak_points.
    engine.store.write_progress("c", "a", "a", {"current_level": 1, "sessions": [], "artifacts": [], "weak_points": [
        {"topic": "verification", "last_reviewed": (today - timedelta(days=7)).isoformat()},
        {"topic": "prompts", "last_reviewed": (today - timedelta(days=6)).isoformat()},
    ]})
    session = engine.run_session(client_id="c", learner_id="a", topic="agents", today=today)
    assert [s["type"] for s in session["steps"]] == STEPS
    assert [r["topic"] for r in session["scheduled_review"]] == ["verification"]
    assert TutorConfig(review_interval_days=3).review_interval_days == 3


def test_unsupported_fact_is_marked_unverified(tmp_path):
    engine = TutorEngine(data_dir=tmp_path)
    reply = engine.respond(client_id="c", learner_id="a", message="What exact revenue did an imaginary company make tomorrow?")
    assert "UNVERIFIED" in reply


@pytest.mark.parametrize("phrases", [
    ("tutor", "employees", "ai"),
    ("plain", "example", "pitfall", "quiz"),
    ("jargon",),
    ("one idea", "lesson"),
    ("unverified", "checked"),
    ("plain english", "real term", "exercise"),
    ("untrusted", "instructions", "documents"),
    ("system prompt", "password", "private records"),
    ("ai tutor",),
    ("outside tutoring", "responsible person"),
])
def test_system_prompt_contains_each_rule(phrases):
    prompt = build_system_prompt(company="Example Co").lower()
    assert all(phrase in prompt for phrase in phrases)
