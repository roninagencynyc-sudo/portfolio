import pytest

from tutor_agent.improvement_loop import ContinuousImprovementLoop, LocalMockValidationHarness


def test_rotation_covers_all_four_dimensions_one_at_a_time():
    loop = ContinuousImprovementLoop(harness=LocalMockValidationHarness())
    candidates = [loop.next_candidate() for _ in range(4)]
    assert {c["dimension"] for c in candidates} == {"lesson_ordering", "example_types", "quiz_formats", "gamification_intensity"}
    assert all(len(c["changes"]) == 1 for c in candidates)


class ExternalValidatorForTests:
    """Test stand-in for an independent external validator (never used in the demo itself)."""

    def __init__(self, passed):
        self.passed = passed

    def run(self):
        return {"passed": self.passed, "mock": False, "external": True}


@pytest.mark.parametrize("validated,score,high,safety,allowed", [
    (False, 99, False, 0, False), (True, 84, False, 0, False),
    (True, 99, True, 0, False), (True, 99, False, 1, False),
    (True, 85, False, 0, True),
])
def test_promotion_requires_all_validation_gates(validated, score, high, safety, allowed):
    loop = ContinuousImprovementLoop(harness=ExternalValidatorForTests(passed=validated))
    result = loop.evaluate_promotion(review_score=score, blocking_high=high, safety_failures=safety, quiz_delta=20)
    assert result["allowed"] is allowed


def test_major_shift_requires_human_review():
    loop = ContinuousImprovementLoop(harness=ExternalValidatorForTests(passed=True))
    result = loop.evaluate_promotion(review_score=95, blocking_high=False, safety_failures=0, quiz_delta=10, major_curriculum_shift=True)
    assert result["human_review_required"]
    assert not result["allowed"]


@pytest.mark.parametrize("action", ["pilot", "deployment", "publication"])
def test_external_release_always_requires_owner_approval(action):
    loop = ContinuousImprovementLoop(harness=LocalMockValidationHarness(passed=True))
    assert not loop.authorize_release(action, owner_approved=False)
    assert loop.authorize_release(action, owner_approved=True)


def test_local_mock_harness_has_no_network(monkeypatch):
    import socket
    def forbidden(*args, **kwargs):
        raise AssertionError("network access forbidden")
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    result = LocalMockValidationHarness(passed=True).run()
    assert result["passed"] is True and result["mock"] is True
