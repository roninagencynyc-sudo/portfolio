"""Deterministic policy-router demonstration; no external clients or I/O.

One process, sequential requests. Integer credits model a conservative maximum
charge per invocation; these are synthetic units, not provider prices.
"""
from dataclasses import dataclass
import re
from typing import Callable, Mapping


# Only the explicit typed demo tasks are accepted; aliases canonicalize before
# policy selection and verification-family checks.
TASK_ALIASES = {"BUILD": "BUILD", "ROUTINE": "ROUTINE", "VERIFY": "VERIFY",
                "VERIFICATION": "VERIFY", "REVIEW": "REVIEW",
                "CRITIC_REVIEW": "REVIEW", "VALIDATION": "VERIFY"}


def canonical_task(task: str) -> str | None:
    if not isinstance(task, str) or not task.isascii():
        return None
    return TASK_ALIASES.get(task.strip().upper())


class AuthFailure(Exception):
    """A mock provider rejected authorization."""


@dataclass(frozen=True)
class Route:
    family: str
    ceiling: int
    call: Callable[[str], str]

    def __post_init__(self):
        if (not isinstance(self.family, str) or
                re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", self.family) is None or
                type(self.ceiling) is not int or self.ceiling < 0):
            raise ValueError("invalid route metadata")
        # Family labels are trusted policy identifiers, not caller-provided tags.
        object.__setattr__(self, "family", self.family.lower())


@dataclass
class Budget:
    run_cap: int
    day_cap: int
    run_used: int = 0
    day_used: int = 0

    def __post_init__(self):
        if any(type(v) is not int or v < 0 for v in
               (self.run_cap, self.day_cap, self.run_used, self.day_used)):
            raise ValueError("budget values must be nonnegative integers")

    def reserve(self, amount: int) -> bool:
        """Charge the ceiling before invocation, including failed invocations."""
        if type(amount) is not int or amount < 0:
            raise ValueError("invalid reservation")
        if amount and (self.run_used + amount > self.run_cap or
                       self.day_used + amount > self.day_cap):
            return False
        self.run_used += amount
        self.day_used += amount
        return True


@dataclass(frozen=True)
class Attempt:
    route: str
    reason: str
    reserved: int = 0


@dataclass(frozen=True)
class Result:
    task: str
    route: str | None
    output: str | None
    attempts: tuple[Attempt, ...]
    status: str

    @property
    def ok(self) -> bool:
        return self.status == "success"


class Router:
    """Pick first safe route; verification cannot silently reuse producer family."""

    def __init__(self, routes: Mapping[str, Route], candidates: Mapping[str, tuple[str, ...]],
                 budget: Budget, now: Callable[[], int], cooldown: int = 60):
        if type(cooldown) is not int or cooldown <= 0:
            raise ValueError("cooldown must be positive")
        self.routes = dict(routes)
        self.candidates: dict[str, tuple[str, ...]] = {}
        for task, keys in candidates.items():
            canonical = canonical_task(task)
            if canonical is None:
                raise ValueError("unsupported configured task")
            if canonical in self.candidates:
                raise ValueError("duplicate canonical configured task")
            self.candidates[canonical] = tuple(keys)
        self.budget = budget
        self.now = now
        self.cooldown = cooldown
        self._blocked_until: dict[str, int] = {}

    def run(self, task: str, prompt: str, *, produced_by: str | None = None) -> Result:
        attempts: list[Attempt] = []
        canonical = canonical_task(task)
        if canonical is None:
            return Result("UNKNOWN", None, None, (), "unknown_task")
        task = canonical
        verify = task in {"VERIFY", "REVIEW"}
        if task not in self.candidates:
            return Result(task, None, None, (), "unknown_task")
        if verify and (not isinstance(produced_by, str) or produced_by not in self.routes):
            return Result(task, None, None, (), "missing_producer")
        family = self.routes[produced_by].family if verify else None
        for key in self.candidates[task]:
            model = self.routes.get(key)
            if model is None:
                attempts.append(Attempt(key, "unknown_route"))
                continue
            if verify and model.family == family:
                attempts.append(Attempt(key, "same_family"))
                continue
            if self.now() < self._blocked_until.get(key, 0):
                attempts.append(Attempt(key, "circuit_open"))
                continue
            if not self.budget.reserve(model.ceiling):
                attempts.append(Attempt(key, "budget_denied"))
                continue
            try:
                value = model.call(prompt)
            except AuthFailure:
                self._blocked_until[key] = self.now() + self.cooldown
                attempts.append(Attempt(key, "auth_failure_breaker_tripped", model.ceiling))
            except TimeoutError:
                attempts.append(Attempt(key, "timeout", model.ceiling))
            except Exception:
                # Deliberately suppress provider messages: they may contain input.
                attempts.append(Attempt(key, "provider_error", model.ceiling))
            else:
                if not isinstance(value, str) or not value.strip():
                    attempts.append(Attempt(key, "empty_or_invalid", model.ceiling))
                    continue
                attempts.append(Attempt(key, "success", model.ceiling))
                return Result(task, key, value, tuple(attempts), "success")
        status = "independent_verifier_unavailable" if verify else "exhausted"
        return Result(task, None, None, tuple(attempts), status)
