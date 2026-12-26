from dataclasses import dataclass

@dataclass
class TutorConfig:
    review_interval_days: int = 7
    lesson_xp: int = 10
    quiz_xp: int = 5
    learning_day_rule: str = 'completed_lesson'
    department: str = '[COMPANY DEPARTMENT]'
    max_input_length: int = 10000
    max_sessions_per_day: int = 20
    review_interval_days_status: str = 'PLACEHOLDER / UNVERIFIED'
    xp_status: str = 'PLACEHOLDER / UNVERIFIED'
    learning_day_rule_status: str = 'PLACEHOLDER / UNVERIFIED'
    department_status: str = 'PLACEHOLDER / UNVERIFIED'
