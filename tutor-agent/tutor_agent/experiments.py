import hashlib
import uuid


def _is_number(value):
    """True only for real ints/floats; booleans are not numbers here."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)

VARIANTS = {'A1': ('lesson_order', 'six-step flow', 'explain-it-back before example'), 'A2': ('channel', 'text', 'voice'), 'A3': ('feedback_timing', 'end of session', 'after each task'), 'A4': ('quiz_style', 'multiple choice', 'open answer')}


class ExperimentManager:
    def __init__(self, seed=0):
        self.seed = seed
        self.experiments = {}
        self.assignments = {}

    def create_experiment(self, variant, test_card):
        if variant not in VARIANTS or not all(test_card.get(k) for k in ('hypothesis', 'primary_metric', 'decision_rule')):
            raise ValueError('Valid variant and complete test card required')
        dimension, control, choice = VARIANTS[variant]
        item = {'id': str(uuid.uuid4()), 'name': variant, 'dimension': dimension, 'control': control, 'variant': choice, 'test_card': dict(test_card)}
        self.experiments[item['id']] = item
        return item.copy()

    def assign(self, experiment_id, learner_id):
        experiment = self.experiments[experiment_id]
        key = (experiment_id, learner_id)
        if key not in self.assignments:
            n = int.from_bytes(hashlib.sha256(f'{self.seed}:{experiment_id}:{learner_id}'.encode()).digest(), 'big')
            self.assignments[key] = experiment['variant' if n % 2 else 'control']
        return self.assignments[key]

    def can_enroll(self, synthetic=False, client_agreement=False, owner_approved=False):
        """Denied by default. Synthetic demo learners may enroll only when synthetic=True is explicit.

        Real employees need both approvals as real booleans.
        """
        if synthetic is True:
            return True
        if synthetic is not False:
            return False
        return client_agreement is True and owner_approved is True

    def can_promote(self, quiz_delta, safety_failures):
        return _is_number(safety_failures) and safety_failures == 0 and _is_number(quiz_delta) and quiz_delta > 0
