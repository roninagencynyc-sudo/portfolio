from datetime import date

import pytest

from tutor_agent.dashboard import DashboardService, DashboardHTTPHandler
from tutor_agent.engine import TutorEngine
from tutor_agent.gamification import GamificationService


@pytest.fixture
def dashboard(tmp_path):
    service = DashboardService(data_dir=tmp_path, department="[COMPANY DEPARTMENT]")
    service.seed_employee("alice", team="red", metrics={"lessons_completed": 2, "quiz_scores": [80], "time_spent": 30, "skills_by_level": {"Workflow basics": 1}, "stuck_points": ["agents"], "engagement_trends": [1, 2]}, transcript="ALICE_TRANSCRIPT", transcript_opt_in=False)
    service.seed_employee("bob", team="blue", metrics={"lessons_completed": 3}, transcript="BOB_TRANSCRIPT", transcript_opt_in=True)
    return service


def request(service, role=None, actor=None, team=None, path="/employees/alice", method="GET"):
    return DashboardHTTPHandler(service).handle(method=method, path=path, role=role, actor_id=actor, team=team)


def test_server_rbac_for_every_dashboard_request(dashboard):
    assert request(dashboard).status == 401
    assert request(dashboard, "employee", "alice").status == 200
    assert request(dashboard, "employee", "alice", path="/employees/bob").status == 403
    assert request(dashboard, "manager", "m", "red", "/teams/red").status == 200
    assert request(dashboard, "manager", "m", "red", "/employees/alice").status == 200
    assert request(dashboard, "manager", "m", "red", "/employees/bob").status == 403
    assert request(dashboard, "manager", "m", "red", "/teams/blue").status == 403
    assert request(dashboard, "admin", "admin", path="/employees/bob").status == 200
    assert request(dashboard, "admin", "admin", path="/teams/blue").status == 200


def test_metrics_placeholder_and_transcript_consent(dashboard):
    alice = request(dashboard, "manager", "m", "red").body
    assert "[COMPANY DEPARTMENT]" in str(alice)
    for key in ("lessons_completed", "quiz_scores", "time_spent", "skills_by_level", "stuck_points", "engagement_trends"):
        assert key in alice
    assert "ALICE_TRANSCRIPT" not in str(alice)
    bob = request(dashboard, "admin", "admin", path="/employees/bob").body
    assert "BOB_TRANSCRIPT" in str(bob)


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_dashboard_rejects_mutations(dashboard, method):
    assert request(dashboard, "admin", "admin", method=method).status in (403, 405)


def test_each_dashboard_view_is_audited(dashboard):
    before = len(dashboard.audit_log())
    request(dashboard, "employee", "alice")
    request(dashboard, "manager", "m", "red", "/employees/bob")
    request(dashboard)
    assert len(dashboard.audit_log()) == before + 3


def test_streak_and_xp_use_configurable_placeholder_rules(tmp_path):
    game = GamificationService(data_dir=tmp_path, learning_day_rule="completed_lesson", lesson_xp=11, quiz_xp=4)
    assert "placeholder" in game.config_status.lower()
    game.record_activity("alice", "lesson", date(2026, 12, 17))
    game.record_activity("alice", "quiz", date(2026, 12, 18))
    game.record_activity("alice", "lesson", date(2026, 12, 18))
    assert game.progress("alice")["streak"] == 2
    assert game.progress("alice")["xp"] == 26
    game.record_activity("alice", "lesson", date(2026, 12, 20))
    assert game.progress("alice")["streak"] == 1


def _complete_level(tmp_path, learner, level):
    """Drive the engine through submit, grader verdict and advancement for one level."""
    engine = TutorEngine(data_dir=tmp_path)
    engine.submit_artifact("default", learner, level=level, content="A plain explanation.")
    engine.record_grade("default", learner, level=level, accepted=True)
    engine.advance_level("default", learner)


@pytest.mark.parametrize("level,name", list(enumerate(["Workflow basics", "Spot the repetitive work", "Ask AI clearly", "Check AI output", "Share a safe workflow"], 1)))
def test_badges_require_completed_level(tmp_path, level, name):
    game = GamificationService(data_dir=tmp_path)
    for earlier in range(1, level):
        _complete_level(tmp_path, "alice", earlier)
        game.award_badge("alice", level=earlier)
    # A caller-supplied accepted artifact is not enough; the level must be completed.
    with pytest.raises(ValueError):
        game.award_badge("alice", level=level, artifact={"content": "accepted artifact", "accepted": True})
    assert name not in game.progress("alice")["badges"]
    _complete_level(tmp_path, "alice", level)
    game.award_badge("alice", level=level)
    assert name in game.progress("alice")["badges"]


def test_leaderboard_requires_opt_in_and_respects_team_and_privacy(tmp_path):
    game = GamificationService(data_dir=tmp_path)
    game.register("alice", team="red", transcript="PRIVATE_TRANSCRIPT")
    game.register("bob", team="blue", transcript="BOB_TRANSCRIPT")
    assert game.leaderboard(team="red", role="manager", actor_team="red") is None
    game.set_team_opt_in("red", True)
    board = game.leaderboard(team="red", role="manager", actor_team="red")
    assert "alice" in str(board) and "bob" not in str(board)
    assert "TRANSCRIPT" not in str(board)
    with pytest.raises(PermissionError):
        game.leaderboard(team="red", role="manager", actor_team="blue")
    with pytest.raises(PermissionError):
        game.leaderboard(team="red", role="employee", actor_id="bob", actor_team="blue")


def test_certificate_contains_only_employee_completion_information(tmp_path):
    game = GamificationService(data_dir=tmp_path)
    game.register("alice", team="red")
    game.register("bob", team="blue")
    game.record_activity("alice", "lesson", date(2026, 12, 18))
    pdf = game.export_certificate("alice", actor_id="alice")
    assert pdf.startswith(b"%PDF-")
    assert b"alice" in pdf.lower()
    assert b"bob" not in pdf.lower()
    with pytest.raises(PermissionError):
        game.export_certificate("bob", actor_id="alice")
