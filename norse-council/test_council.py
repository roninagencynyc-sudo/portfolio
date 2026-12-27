"""Behavioral tests of the offline reference implementation."""
import json
import subprocess
import sys
import threading
import unittest
from collections import Counter
from pathlib import Path

from council import Advisor, Critique, deliberate, demo_advisors


class CouncilTests(unittest.TestCase):
    def test_proposals_and_reviews_are_parallel_and_separate(self):
        proposals_ready = threading.Barrier(3)
        critiques_ready = threading.Barrier(3)
        proposed = set()
        lock = threading.Lock()
        received = []

        def proposal(i):
            def propose(question):
                proposals_ready.wait(timeout=2)
                with lock:
                    proposed.add(i)
                return f"plan {i}"
            return propose

        def review(question, candidates):
            with lock:
                self.assertEqual(proposed, {0, 1, 2})
                received.append(candidates)
            critiques_ready.wait(timeout=2)
            self.assertTrue(all(set(p.__dataclass_fields__) == {"label", "text"} for p in candidates))
            return Critique(candidates[0].label, "A concrete reason")

        advisors = tuple(Advisor(f"model{i}", proposal(i), review) for i in range(3))
        result = deliberate("Synthetic decision", advisors, seed=9)
        self.assertEqual(result.status, "recommendation")
        self.assertEqual(len(received), 3)
        self.assertTrue(all(x == received[0] for x in received))
        self.assertTrue(all(p.text.startswith("plan ") for p in received[0]))
        self.assertEqual(set(result.provenance.values()), {"model0", "model1", "model2"})
        self.assertEqual(result.recommended_advisor, result.provenance[result.recommended_label])

    def test_seed_reproducible_and_mapping_varies(self):
        advisors = demo_advisors()
        first = deliberate("Synthetic decision", advisors, seed=7)
        self.assertEqual(first, deliberate("Synthetic decision", advisors, seed=7))
        mappings = {tuple(deliberate("Synthetic decision", advisors, seed=i).provenance.items()) for i in range(10)}
        self.assertGreater(len(mappings), 1)
        self.assertEqual(first.status, "recommendation")
        self.assertTrue(first.human_approval_required)

    def test_failed_and_empty_proposals_are_removed_before_review(self):
        good = demo_advisors()
        def fail(_):
            raise RuntimeError("private-provider-error-should-not-leak")
        for bad in (fail, lambda _: "   "):
            with self.subTest(bad=bad):
                result = deliberate("Synthetic decision", (Advisor("fault", bad, good[0].review), good[1], good[2]), seed=3)
                self.assertEqual(len(result.proposals), 2)
                self.assertEqual(set(result.provenance.values()), {good[1].name, good[2].name})
                self.assertEqual(result.failures[0].stage, "proposal")
                self.assertNotIn("private-provider-error", repr(result))
                self.assertIn(result.status, {"recommendation", "unresolved"})

    def test_proposal_quorum_stops_before_any_review(self):
        def cannot_review(*args):
            self.fail("review must not run")
        def fail(_):
            return None
        advisors = (Advisor("a", fail, cannot_review), Advisor("b", fail, cannot_review),
                    Advisor("c", lambda _: "one plan", cannot_review))
        result = deliberate("Synthetic decision", advisors)
        self.assertEqual(result.status, "blocked_proposal_quorum")
        self.assertFalse(result.reviews)
        self.assertIsNone(result.recommended_label)
        self.assertEqual(len(result.failures), 2)

    def test_invalid_review_or_exception_cannot_satisfy_review_quorum(self):
        def fail(*_):
            raise ValueError("error")
        def bad(*_):
            return Critique("Z", "nonsense")
        originals = demo_advisors()
        advisors = (Advisor("a", originals[0].propose, fail),
                    Advisor("b", originals[1].propose, bad), originals[2])
        result = deliberate("Synthetic decision", advisors)
        self.assertEqual(result.status, "blocked_review_quorum")
        self.assertEqual(len(result.reviews), 1)
        self.assertIsNone(result.recommended_label)
        self.assertEqual(Counter(f.stage for f in result.failures), {"review": 2})

    def test_disagreement_is_reported_not_hidden(self):
        advisors = tuple(Advisor(str(i), lambda _, i=i: f"plan{i}",
                                lambda _, ps, i=i: Critique(ps[i].label, f"reason{i}"))
                         for i in range(3))
        result = deliberate("Synthetic decision", advisors)
        self.assertEqual(result.status, "unresolved")
        self.assertEqual(set(result.vote_counts.values()), {1})
        self.assertIsNone(result.recommended_advisor)
        self.assertTrue(result.human_approval_required)

    def test_two_concordant_reviews_and_one_invalid_can_recommend(self):
        proposal = lambda _, i: f"proposal {i}"
        good = lambda _, ps: Critique(ps[0].label, "reason")
        advisors = (Advisor("a", lambda q: proposal(q, 0), good),
                    Advisor("b", lambda q: proposal(q, 1), good),
                    Advisor("c", lambda q: proposal(q, 2), lambda *_: Critique("Z", "invalid")))
        result = deliberate("Synthetic decision", advisors, seed=4)
        self.assertEqual(result.status, "recommendation")
        self.assertEqual(result.vote_counts[result.recommended_label], 2)
        self.assertEqual(len(result.failures), 1)
        self.assertTrue(result.human_approval_required)

    def test_duplicate_names_and_wrong_count_rejected(self):
        advisor = demo_advisors()[0]
        for bad in ((advisor,), (advisor, advisor, advisor)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                deliberate("Synthetic decision", bad)

    def test_cli_outputs_only_synthetic_recommendation(self):
        process = subprocess.run([sys.executable, str(Path(__file__).with_name("council.py"))],
                                 check=True, capture_output=True, text=True, timeout=10)
        receipt = json.loads(process.stdout)
        self.assertEqual(receipt["status"], "recommendation")
        self.assertTrue(receipt["human_approval_required"])
        self.assertEqual(len(receipt["proposals"]), 3)
        self.assertEqual(len(receipt["reviews"]), 3)


if __name__ == "__main__":
    unittest.main()
