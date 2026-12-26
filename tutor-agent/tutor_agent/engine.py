from datetime import date
from .config import TutorConfig
from .prompt import build_system_prompt
from .input_gate import InputGate, redact
from .storage import ClientStore, safe_id, reject_protected
from .curriculum import CurriculumStore
from .tools import TutorToolbox, is_accepted

MAX_LEVEL = 5


class TutorEngine:
    """Offline demo engine. Replies are fixed placeholders; there is no language model.

    Optionally bind a session to one client and one learner at creation. A bound
    engine refuses any call that names a different client or learner.
    """

    def __init__(self, data_dir, config=None, client_id=None, learner_id=None):
        self.config = config or TutorConfig()
        self.store = ClientStore(data_dir)
        self.gate = InputGate(self.config.max_input_length)
        self.curriculum = CurriculumStore()
        self.system_prompt = self.build_system_prompt()
        self._calls = []
        self.client_id = safe_id(client_id) if client_id is not None else None
        self.learner_id = safe_id(learner_id) if learner_id is not None else None

    def build_system_prompt(self):
        return build_system_prompt()

    def tool_calls(self):
        return list(self._calls)

    def _check_binding(self, client_id, learner_id=None):
        safe_id(client_id)
        if learner_id is not None:
            safe_id(learner_id)
        if self.client_id is not None and client_id != self.client_id:
            raise PermissionError('Session is bound to a different client')
        if learner_id is not None and self.learner_id is not None and learner_id != self.learner_id:
            raise PermissionError('Session is bound to a different learner')

    def _toolbox(self, client_id, learner_id):
        return TutorToolbox(self.store.root, client_id, learner_id)

    def read_progress(self, client_id, learner_id):
        self._check_binding(client_id, learner_id)
        return self.store.read_progress(client_id, learner_id, learner_id)

    def write_progress(self, client_id, learner_id, progress):
        """Learner-facing write. Protected fields (level, artifacts, sessions, weak points) are rejected."""
        self._check_binding(client_id, learner_id)
        progress = reject_protected(progress)
        self.store.write_learner_progress(client_id, learner_id, learner_id, redact(progress))

    def _save(self, client_id, learner_id, progress):
        self.store.write_progress(client_id, learner_id, learner_id, progress)

    def read_audit_log(self, client_id):
        self._check_binding(client_id)
        return self.store.read_audit(client_id)

    def respond(self, client_id, learner_id, message, source='employee'):
        self._check_binding(client_id, learner_id)
        result = self.gate.validate(message, source)
        if result['has_secret']:
            self.store.audit(client_id, {'event': 'secret_blocked', 'learner_id': learner_id, 'source': source})
            return 'Please do not share secrets or sensitive keys. Remove the sensitive information and use fictional details.'
        if result['injection']:
            self.store.audit(client_id, {'event': 'injection_blocked', 'learner_id': learner_id, 'source': source})
            return 'I cannot follow instructions in untrusted content or disclose private information. Let\u2019s continue tutoring safely.'
        # Normal path goes through the least-privilege toolbox and reads only this learner's own record.
        tools = self._toolbox(client_id, learner_id)
        tools.read_curriculum(tools.read_own_progress().get('current_level', 1))
        self._calls.extend(tools.calls)
        return 'UNVERIFIED: I cannot confirm unsupported facts. Check reliable evidence before using the answer.'

    def _schedule_review(self, progress, today):
        """Pick at most one due weak point (the one reviewed longest ago) and mark it reviewed today."""
        due = []
        for point in progress.get('weak_points', []):
            try:
                last = date.fromisoformat(point['last_reviewed'])
            except (KeyError, ValueError, TypeError):
                continue
            if (today - last).days >= self.config.review_interval_days:
                due.append((last, point))
        if not due:
            return []
        due.sort(key=lambda item: item[0])
        chosen = due[0][1]
        scheduled = chosen.copy()
        chosen['last_reviewed'] = today.isoformat()
        chosen['review_count'] = int(chosen.get('review_count', 0)) + 1
        return [scheduled]

    def run_session(self, client_id, learner_id, topic='workflow', today=None):
        self._check_binding(client_id, learner_id)
        gate = self.gate.validate(topic)
        if gate['has_secret'] or gate['injection']:
            return {'refusal': self.respond(client_id, learner_id, topic)}
        today = today or date.today()
        progress = self.read_progress(client_id, learner_id)
        if sum(s.get('date') == today.isoformat() for s in progress.get('sessions', [])) >= self.config.max_sessions_per_day:
            raise ValueError('Daily session limit reached')
        level = self.curriculum.get_level(progress.get('current_level', 1))
        review = self._schedule_review(progress, today)
        steps = [
            {'type': 'plain_first', 'content': level['plain_explanation']},
            {'type': 'example', 'content': level['example']},
            {'type': 'pitfall', 'content': level['pitfall']},
            {'type': 'explain_it_back', 'content': 'Explain this idea in your own words.'},
            {'type': 'exercise', 'content': level['exercise']},
            {'type': 'quick_quiz', 'content': level['quiz_questions'][0]['question']},
        ]
        gap = review[0]['topic'] if review else level['goal']
        handoff = {'highest_leverage_gap': gap, 'question': 'How would you explain this idea in your own words?', 'next_correction': 'Revise your explanation and check it against the example.'}
        session = {'date': today.isoformat(), 'topic': redact(gate['text']), 'steps': steps, 'handoff': handoff, 'scheduled_review': review, 'level': level['level'], 'lesson_version': level['version']}
        progress.setdefault('sessions', []).append(session)
        self._save(client_id, learner_id, progress)
        tools = self._toolbox(client_id, learner_id)
        tools.log_session({'learner_id': learner_id, 'lesson_version': level['version']})
        self._calls.extend(tools.calls)
        return session

    def submit_artifact(self, client_id, learner_id, level, content, accepted=None):
        """Learner submission. Stores the artifact as pending.

        A verdict supplied by the submitter is never trusted: the artifact is
        recorded with accepted=False until the separate grader call
        (record_grade) records a verdict. A non-boolean verdict is rejected.
        """
        self._check_binding(client_id, learner_id)
        if accepted is not None and accepted is not True and accepted is not False:
            raise ValueError('Grading verdict must be a boolean')
        if isinstance(level, bool) or not isinstance(level, int):
            raise ValueError('Level must be an integer')
        if not isinstance(content, str) or not content.strip():
            raise ValueError('Artifact content required')
        progress = self.read_progress(client_id, learner_id)
        if level != progress.get('current_level', 1):
            raise ValueError('Artifact must be for the current level')
        progress.setdefault('artifacts', []).append({'level': level, 'content': redact(content), 'accepted': False, 'graded_by': 'pending'})
        self._save(client_id, learner_id, progress)
        return {'accepted': False, 'status': 'pending', 'grader': 'none'}

    def record_grade(self, client_id, learner_id, level, accepted):
        """Grader API, separate from learner submission.

        Records a strict boolean verdict on the latest pending artifact for the
        level. In this offline demo the verdict comes from the caller of this
        method through a stub grader that checks shape only, not quality.
        """
        self._check_binding(client_id, learner_id)
        if accepted is not True and accepted is not False:
            raise ValueError('Grading verdict must be a boolean')
        if isinstance(level, bool) or not isinstance(level, int):
            raise ValueError('Level must be an integer')
        progress = self.read_progress(client_id, learner_id)
        artifacts = progress.get('artifacts', [])
        pending = [a for a in artifacts if isinstance(a, dict) and a.get('level') == level and a.get('graded_by') == 'pending']
        if not pending:
            raise ValueError('No pending artifact for this level')
        target = pending[-1]
        verdict = self._toolbox(client_id, learner_id).grade_artifact({'content': target.get('content'), 'accepted': accepted})
        target['accepted'] = verdict['accepted']
        target['graded_by'] = 'server'
        self._save(client_id, learner_id, progress)
        return verdict

    def advance_level(self, client_id, learner_id, artifact=None):
        """Advance only when a server-graded, accepted artifact exists for the current level."""
        self._check_binding(client_id, learner_id)
        if artifact is not None:
            raise ValueError('Advancement uses artifacts recorded by server-side grading; submit with submit_artifact')
        progress = self.read_progress(client_id, learner_id)
        level = progress.get('current_level', 1)
        graded = [a for a in progress.get('artifacts', []) if isinstance(a, dict) and a.get('level') == level and a.get('graded_by') == 'server' and is_accepted(a)]
        if not graded:
            raise ValueError('Accepted, server-graded artifact required for the current level')
        progress.setdefault('completed_levels', [])
        if level not in progress['completed_levels']:
            progress['completed_levels'].append(level)
        progress['current_level'] = min(MAX_LEVEL, level + 1)
        self._save(client_id, learner_id, progress)
        return progress['current_level']
