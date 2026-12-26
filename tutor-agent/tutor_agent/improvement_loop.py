from abc import ABC, abstractmethod


class ValidationHarness(ABC):
    """Interface for an independent validation run."""

    @abstractmethod
    def run(self): ...


class LocalMockValidationHarness(ValidationHarness):
    """Offline stand-in. Always reports mock=True, so it can never approve a promotion."""

    def __init__(self, passed=False):
        self.passed = passed is True

    def run(self):
        return {'passed': self.passed, 'mock': True, 'external': False}


class ContinuousImprovementLoop:
    dimensions = ('lesson_ordering', 'example_types', 'quiz_formats', 'gamification_intensity')

    def __init__(self, harness):
        self.harness = harness
        self.index = 0

    def next_candidate(self):
        dimension = self.dimensions[self.index % len(self.dimensions)]
        self.index += 1
        return {'dimension': dimension, 'changes': {dimension: 'candidate'}, 'status': 'UNVERIFIED'}

    def evaluate_promotion(self, review_score, blocking_high, safety_failures, quiz_delta, major_curriculum_shift=False):
        result = self.harness.run()
        if not isinstance(result, dict):
            result = {}
        # Fail closed: only an explicitly external, explicitly non-mock validator counts.
        external = result.get('mock') is False and result.get('external') is True
        validated = external and result.get('passed') is True
        score_ok = isinstance(review_score, (int, float)) and not isinstance(review_score, bool) and review_score >= 85
        gate_met = validated and score_ok and blocking_high is False
        safety_ok = isinstance(safety_failures, (int, float)) and not isinstance(safety_failures, bool) and safety_failures == 0
        delta_ok = isinstance(quiz_delta, (int, float)) and not isinstance(quiz_delta, bool) and quiz_delta > 0
        allowed = gate_met and safety_ok and delta_ok and major_curriculum_shift is False
        return {
            'allowed': bool(allowed),
            'validation_passed': bool(validated),
            'review_gate_met': bool(gate_met),
            'mock': not external,
            'human_review_required': major_curriculum_shift is not False,
        }

    def authorize_release(self, action, owner_approved=False):
        if action not in ('pilot', 'deployment', 'publication'):
            raise ValueError('Unknown action')
        return owner_approved is True
