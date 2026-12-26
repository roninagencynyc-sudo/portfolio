import copy
import json
from pathlib import Path

class CurriculumStore:
    def __init__(self):
        directory = Path(__file__).with_name('curriculum')
        self._levels = [json.loads(p.read_text(encoding='utf-8')) for p in sorted(directory.glob('*.json'))]
    def list_levels(self): return copy.deepcopy(self._levels)
    def get_level(self, level):
        if not isinstance(level, int) or not 1 <= level <= len(self._levels): raise ValueError('Invalid level')
        return copy.deepcopy(self._levels[level - 1])
