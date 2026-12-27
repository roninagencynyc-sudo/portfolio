"""A provider-free reference for the Norse Council orchestration pattern.

The CLI uses only in-memory synthetic callbacks. No provider clients, files,
credentials, or actions are connected. The returned recommendation is advisory.
"""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from typing import Callable
import argparse
import json
import random


@dataclass(frozen=True)
class Proposal:
    """Only these two fields cross the blinded review boundary."""
    label: str
    text: str


@dataclass(frozen=True)
class Critique:
    preferred_label: str
    rationale: str


@dataclass(frozen=True)
class Advisor:
    name: str
    propose: Callable[[str], str]
    review: Callable[[str, tuple[Proposal, ...]], Critique]


@dataclass(frozen=True)
class Failure:
    stage: str
    advisor: str
    reason: str


@dataclass(frozen=True)
class ReviewReceipt:
    advisor: str
    critique: Critique


@dataclass(frozen=True)
class Verdict:
    status: str
    proposals: tuple[Proposal, ...]
    provenance: dict[str, str]
    reviews: tuple[ReviewReceipt, ...]
    failures: tuple[Failure, ...]
    vote_counts: dict[str, int]
    recommended_label: str | None
    recommended_advisor: str | None
    human_approval_required: bool = True


def _parallel(advisors: tuple[Advisor, ...], stage: str, invoke, validate):
    """Submit a whole stage before collecting results in stable advisor order."""
    successes, failures = [], []
    with ThreadPoolExecutor(max_workers=len(advisors)) as pool:
        futures = [pool.submit(invoke, advisor) for advisor in advisors]
        for advisor, future in zip(advisors, futures):
            try:
                value = future.result()
                if not validate(value):
                    failures.append(Failure(stage, advisor.name, "invalid_output"))
                    continue
            except Exception:
                # Error message content may contain secrets or private inputs.
                failures.append(Failure(stage, advisor.name, "callback_error"))
                continue
            successes.append((advisor.name, value))
    return successes, failures


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def deliberate(question: str, advisors: tuple[Advisor, ...], *, seed: int = 0) -> Verdict:
    """Fan out, blind, review, restore attribution, then summarize. No execution.

    Only the callback input is blinded; the content could still self-identify.
    The two quorum gates and majority rule are deliberately conservative demo
    choices, not a claim of equivalence to the original model-based chairman.
    The callbacks are trusted, finite-duration functions supplied by the caller.
    """
    if not _text(question):
        raise ValueError("question must be non-empty")
    if len(advisors) != 3 or len({a.name for a in advisors}) != 3 or not all(_text(a.name) for a in advisors):
        raise ValueError("exactly three uniquely named advisors required")

    answers, failures = _parallel(advisors, "proposal", lambda a: a.propose(question), _text)
    random.Random(seed).shuffle(answers)
    proposals = tuple(Proposal(chr(65 + i), text.strip()) for i, (_, text) in enumerate(answers))
    provenance = {p.label: answers[i][0] for i, p in enumerate(proposals)}

    def blocked(status, reviews=()):
        return Verdict(status, proposals, provenance, reviews, tuple(failures), {}, None, None)

    if len(proposals) < 2:
        return blocked("blocked_proposal_quorum")

    labels = frozenset(provenance)
    def valid_review(value):
        return isinstance(value, Critique) and isinstance(value.preferred_label, str) \
            and value.preferred_label in labels and _text(value.rationale)

    # Only surviving proposal contributors receive the blinded packet. Each
    # review is an independent callback; no review is fed to another reviewer.
    active = tuple(a for a in advisors if a.name in provenance.values())
    reviews, review_failures = _parallel(active, "review", lambda a: a.review(question, proposals), valid_review)
    failures.extend(review_failures)
    receipts = tuple(ReviewReceipt(name, critique) for name, critique in reviews)
    if len(receipts) < 2:
        return blocked("blocked_review_quorum", receipts)

    counts = Counter(r.critique.preferred_label for r in receipts)
    votes = {p.label: counts[p.label] for p in proposals}
    # Offline chairman: report every ballot/rationale and suggest only a strict
    # majority. A tie or split does not invent consensus. No action is taken.
    winning_label, vote_count = counts.most_common(1)[0]
    recommendation = winning_label if vote_count * 2 > len(receipts) else None
    return Verdict("recommendation" if recommendation else "unresolved", proposals,
                   provenance, receipts, tuple(failures), votes, recommendation,
                   provenance[recommendation] if recommendation else None)


def demo_advisors() -> tuple[Advisor, ...]:
    """Three fixed synthetic perspectives; these are not live LLM responses."""
    def evaluate(_question, proposals):
        candidate = next((p for p in proposals if "limited pilot" in p.text), proposals[0])
        return Critique(candidate.label, "Prefer a reversible first step with a testable checkpoint.")

    return (
        Advisor("Odin (mock)", lambda _: "Run a limited pilot with a measurable checkpoint.", evaluate),
        Advisor("Tyr (mock)", lambda _: "Implement the full workflow now to maximize throughput.", evaluate),
        Advisor("Heimdall (mock)", lambda _: "Defer the rollout until monitoring is proven.", evaluate),
    )


def main():
    parser = argparse.ArgumentParser(description="Offline mock debate; no provider access.")
    parser.add_argument("--seed", type=int, default=7, help="Reproducible label shuffling")
    options = parser.parse_args()
    result = deliberate("Expand a synthetic workflow or pilot it first?", demo_advisors(), seed=options.seed)
    print(json.dumps(asdict(result), indent=2))


if __name__ == "__main__":
    main()
