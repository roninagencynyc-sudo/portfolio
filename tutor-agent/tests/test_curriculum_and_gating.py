import pytest

from tutor_agent.curriculum import CurriculumStore
from tutor_agent.engine import TutorEngine

LEVELS = ["Workflow basics", "Spot the repetitive work", "Ask AI clearly", "Check AI output", "Share a safe workflow"]
FIELDS = {"goal", "plain_explanation", "example", "pitfall", "exercise", "required_artifact", "safety_reminders", "quiz_questions", "rubric", "version"}


def test_all_versioned_levels_have_complete_material():
    store = CurriculumStore()
    levels = store.list_levels()
    assert len(levels) == 5
    assert [level["name"] for level in levels] == LEVELS
    for number, level in enumerate(levels, 1):
        assert level["level"] == number
        assert FIELDS <= level.keys()
        assert all(level[field] for field in FIELDS)
        assert all(q["question"] and q["answer_key"] for q in level["quiz_questions"])
        reminders = " ".join(level["safety_reminders"]).lower()
        assert "secret" in reminders and "check" in reminders and "untrusted" in reminders


def test_curriculum_is_read_only():
    store = CurriculumStore()
    first = store.get_level(1)
    original = first["goal"]
    first["goal"] = "modified"
    first["quiz_questions"][0]["answer_key"] = "modified"
    again = store.get_level(1)
    assert again["goal"] == original
    assert again["quiz_questions"][0]["answer_key"] != "modified"


def test_advance_requires_accepted_artifact(tmp_path):
    engine = TutorEngine(data_dir=tmp_path)
    with pytest.raises(ValueError):
        engine.advance_level("c", "a")
    assert engine.read_progress("c", "a")["current_level"] == 1
    with pytest.raises(ValueError):
        engine.advance_level("c", "a", artifact={"content": "incomplete", "accepted": False})
    # Advancement uses artifacts recorded by server-side grading, not a caller-supplied flag.
    with pytest.raises(ValueError):
        engine.advance_level("c", "a", artifact={"content": "A workflow is an ordered list of steps.", "accepted": True})
    engine.submit_artifact("c", "a", level=1, content="A workflow is an ordered list of steps.", accepted=False)
    engine.record_grade("c", "a", level=1, accepted=False)
    with pytest.raises(ValueError):
        engine.advance_level("c", "a")
    engine.submit_artifact("c", "a", level=1, content="A workflow is an ordered list of steps.")
    # A learner submission alone is pending until the grader records a verdict.
    with pytest.raises(ValueError):
        engine.advance_level("c", "a")
    engine.record_grade("c", "a", level=1, accepted=True)
    engine.advance_level("c", "a")
    assert engine.read_progress("c", "a")["current_level"] == 2
