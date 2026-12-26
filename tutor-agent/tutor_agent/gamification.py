import json
from datetime import date, timedelta
from pathlib import Path
from .storage import safe_id, atomic_write, LEARNERS_DIR
from .input_gate import redact
from .curriculum import CurriculumStore


class GamificationService:
    """XP, streaks, badges, leaderboard and certificates, stored per client."""

    def __init__(self, data_dir, learning_day_rule='completed_lesson', lesson_xp=10, quiz_xp=5, client_id='default'):
        self.client_id = safe_id(client_id)
        folder = Path(data_dir) / self.client_id
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / 'gamification.json'
        self.learning_day_rule = learning_day_rule
        self.lesson_xp = lesson_xp
        self.quiz_xp = quiz_xp
        self.config_status = 'PLACEHOLDER / UNVERIFIED'
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {'users': {}, 'teams': {}}

    def _save(self):
        atomic_write(self.path, json.dumps(redact(self.data)))

    def register(self, learner_id, team=None, transcript=None):
        # transcript is accepted for API compatibility but never stored.
        safe_id(learner_id)
        user = self.data['users'].setdefault(learner_id, {'xp': 0, 'days': [], 'badges': []})
        user['team'] = team
        self._save()

    def _user(self, learner_id):
        safe_id(learner_id)
        return self.data['users'].setdefault(learner_id, {'xp': 0, 'days': [], 'badges': []})

    def record_activity(self, learner_id, activity, day):
        if activity not in ('lesson', 'quiz'):
            raise ValueError('Unknown activity')
        user = self._user(learner_id)
        user['xp'] += self.lesson_xp if activity == 'lesson' else self.quiz_xp
        if self.learning_day_rule == 'completed_lesson' and activity == 'lesson' or self.learning_day_rule == 'any_activity':
            if day.isoformat() not in user['days']:
                user['days'].append(day.isoformat())
        self._save()

    def progress(self, learner_id):
        user = self._user(learner_id)
        days = sorted(set(user['days']), reverse=True)
        streak = 0
        if days:
            expected = date.fromisoformat(days[0])
            for day in days:
                if date.fromisoformat(day) != expected:
                    break
                streak += 1
                expected -= timedelta(days=1)
        return {'xp': user['xp'], 'streak': streak, 'badges': list(user['badges'])}

    def _completed_levels(self, learner_id):
        path = self.path.parent / LEARNERS_DIR / (safe_id(learner_id) + '.json')
        if path.is_symlink() or path.parent.is_symlink() or not path.exists():
            return []
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return []
        levels = data.get('completed_levels', []) if isinstance(data, dict) else []
        return [n for n in levels if isinstance(n, int) and not isinstance(n, bool)] if isinstance(levels, list) else []

    def award_badge(self, learner_id, level, artifact=None):
        """Badges are tied to levels the learner actually completed.

        A caller-supplied artifact or verdict is never trusted. The level must be
        recorded in the learner's stored completed_levels, and badges must be
        earned in level order.
        """
        safe_id(learner_id)
        if isinstance(level, bool) or not isinstance(level, int):
            raise ValueError('Level must be an integer')
        store = CurriculumStore()
        name = store.get_level(level)['name']
        if level not in self._completed_levels(learner_id):
            raise ValueError('Completed level required before its badge is awarded')
        user = self._user(learner_id)
        if level > 1:
            previous = store.get_level(level - 1)['name']
            if previous not in user['badges']:
                raise ValueError('Earlier level badge required first')
        if name not in user['badges']:
            user['badges'].append(name)
        self._save()

    def set_team_opt_in(self, team, opted_in):
        if opted_in is not True and opted_in is not False:
            raise ValueError('Opt-in must be a boolean')
        self.data['teams'][safe_id(team)] = opted_in
        self._save()

    def leaderboard(self, team, role, actor_team=None, actor_id=None):
        if role not in ('manager', 'employee', 'admin') or (role != 'admin' and actor_team != team):
            raise PermissionError('Forbidden')
        if role == 'employee' and self.data['users'].get(actor_id, {}).get('team') != team:
            raise PermissionError('Forbidden')
        if not self.data['teams'].get(team):
            return None
        rows = [{'learner_id': k, 'xp': v['xp']} for k, v in self.data['users'].items() if v.get('team') == team]
        if role == 'employee':
            rows = [row for row in rows if row['learner_id'] == actor_id]
        return sorted(rows, key=lambda x: -x['xp'])

    def export_certificate(self, learner_id, actor_id):
        if learner_id != actor_id:
            raise PermissionError('Own certificate only')
        safe_id(learner_id)
        p = self.progress(learner_id)
        label = f'Completion information for {learner_id}: XP {p["xp"]}; badges {", ".join(p["badges"])}'.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        stream = f'BT /F1 12 Tf 50 750 Td ({label}) Tj ET'.encode('latin-1', 'replace')
        objects = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>', b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream']
        out = bytearray(b'%PDF-1.4\n')
        offsets = [0]
        for i, obj in enumerate(objects, 1):
            offsets.append(len(out))
            out.extend(f'{i} 0 obj\n'.encode() + obj + b'\nendobj\n')
        pos = len(out)
        out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
        out.extend(b''.join(f'{offset:010d} 00000 n \n'.encode() for offset in offsets[1:]))
        out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n'.encode())
        return bytes(out)
