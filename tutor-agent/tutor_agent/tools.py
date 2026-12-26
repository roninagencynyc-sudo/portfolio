from .storage import ClientStore, safe_id, reject_protected
from .curriculum import CurriculumStore


def is_accepted(artifact):
    """Only a real boolean True counts as accepted; strings such as "false" never do."""
    return isinstance(artifact, dict) and artifact.get('accepted') is True and isinstance(artifact.get('content'), str) and bool(artifact['content'].strip())


class TutorToolbox:
    def __init__(self, data_dir, client_id, learner_id):
        self.store = ClientStore(data_dir)
        self.client_id = safe_id(client_id)
        self.learner_id = safe_id(learner_id)
        self.calls = []

    def available_tools(self):
        return ['read_curriculum', 'read_own_progress', 'write_own_progress', 'grade_artifact', 'log_session']

    def _log(self, name):
        self.calls.append(name)
        self.store.audit(self.client_id, {'tool': name, 'learner_id': self.learner_id})

    def read_curriculum(self, level):
        self._log('read_curriculum')
        return CurriculumStore().get_level(level)

    def read_own_progress(self):
        self._log('read_own_progress')
        return self.store.read_progress(self.client_id, self.learner_id, self.learner_id)

    def write_own_progress(self, progress):
        """Learner-facing write. Keys are NFKC-normalized before protected fields are checked."""
        self._log('write_own_progress')
        normalized = reject_protected(progress)
        self.store.write_learner_progress(self.client_id, self.learner_id, self.learner_id, normalized)

    def grade_artifact(self, artifact, rubric=None):
        """Stub grader for the offline demo: checks shape and a strict boolean flag only.

        It does not evaluate the quality of the content. The flag is supplied by
        whoever calls the grader, so it is only as trustworthy as that caller.
        """
        self._log('grade_artifact')
        return {'accepted': is_accepted(artifact), 'rubric': rubric or [], 'grader': 'stub'}

    def log_session(self, session):
        self._log('log_session')
        self.store.audit(self.client_id, {'event': 'session', 'learner_id': self.learner_id, 'session': session})
