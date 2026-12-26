import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from .input_gate import redact

# Keys that only server-side grading may change. Learner-facing writes may never set them.
PROTECTED_KEYS = frozenset({'current_level', 'artifacts', 'sessions', 'weak_points', 'completed_levels'})

# Learner progress lives in <client>/learners/ so it can never share a file with
# per-client metadata such as gamification.json or audit.jsonl.
LEARNERS_DIR = 'learners'


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', value):
        raise ValueError('Invalid identifier')
    return value


def canonical_key(key):
    """NFKC folds look-alike characters (e.g. fullwidth letters); strip and casefold finish the job."""
    return unicodedata.normalize('NFKC', str(key)).strip().casefold()


def normalize_keys(value):
    """Return a copy with every dict key canonicalized. Keys that collide after normalization are rejected."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            canon = canonical_key(key)
            if canon in out:
                raise ValueError('Duplicate keys after normalization: ' + canon)
            out[canon] = normalize_keys(item)
        return out
    if isinstance(value, list):
        return [normalize_keys(item) for item in value]
    return value


def atomic_write(path, text):
    """Write to a temp file in the same directory, then rename, so readers never see a partial file."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name, suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _protected_anywhere(value):
    found = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key in PROTECTED_KEYS:
                found.add(key)
            found |= _protected_anywhere(item)
    elif isinstance(value, list):
        for item in value:
            found |= _protected_anywhere(item)
    return found


def reject_protected(progress):
    """Reject learner writes that touch protected fields, after normalizing keys.

    Returns the normalized copy so callers store canonical keys only.
    """
    if not isinstance(progress, dict):
        raise TypeError('Progress must be an object')
    normalized = normalize_keys(progress)
    blocked = _protected_anywhere(normalized)
    if blocked:
        raise PermissionError('Protected progress fields can only be changed by server-side grading: ' + ', '.join(sorted(blocked)))
    return normalized


class ClientStore:
    def __init__(self, data_dir):
        self.root = Path(data_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _client(self, client_id, create=True):
        path = self.root / safe_id(client_id)
        if path.is_symlink():
            raise ValueError('Symlinks forbidden')
        if create:
            path.mkdir(exist_ok=True)
        return path

    def _progress(self, client_id, actor_id, learner_id, create=True):
        if safe_id(actor_id) != safe_id(learner_id):
            raise PermissionError('Own progress only')
        folder = self._client(client_id, create=create) / LEARNERS_DIR
        if folder.is_symlink():
            raise ValueError('Symlinks forbidden')
        if create:
            folder.mkdir(exist_ok=True)
        path = folder / (safe_id(learner_id) + '.json')
        if path.is_symlink():
            raise ValueError('Symlinks forbidden')
        return path

    def read_progress(self, client_id, actor_id, learner_id):
        # Reads never create directories.
        path = self._progress(client_id, actor_id, learner_id, create=False)
        return json.loads(path.read_text()) if path.exists() else {'current_level': 1, 'sessions': [], 'weak_points': [], 'artifacts': []}

    def write_progress(self, client_id, actor_id, learner_id, progress):
        """Trusted, server-side write of the full progress record."""
        path = self._progress(client_id, actor_id, learner_id, create=True)
        atomic_write(path, json.dumps(redact(progress), ensure_ascii=False))

    def write_learner_progress(self, client_id, actor_id, learner_id, progress):
        """Learner-facing write: protected fields are rejected, other fields are merged."""
        normalized = reject_protected(progress)
        existing = self.read_progress(client_id, actor_id, learner_id)
        existing.update(normalized)
        self.write_progress(client_id, actor_id, learner_id, existing)

    def _audit_path(self, client_id, create):
        path = self._client(client_id, create=create) / 'audit.jsonl'
        if path.is_symlink():
            raise ValueError('Symlinks forbidden')
        return path

    def audit(self, client_id, event):
        path = self._audit_path(client_id, create=True)
        with path.open('a', encoding='utf-8') as f:
            f.write(json.dumps(redact(event), ensure_ascii=False) + '\n')

    def read_audit(self, client_id):
        path = self._audit_path(client_id, create=False)
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
