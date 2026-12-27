import json
import unittest
from dataclasses import asdict
from router import AuthFailure, Budget, Route, Router


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.clock = 100
        self.calls = []
        self.budget = Budget(5, 5)
        def make(key, output=None, error=None):
            def call(prompt):
                self.calls.append(key)
                if error:
                    raise error
                return output
            return call
        self.routes = {
            "a": Route("A", 1, make("a", error=AuthFailure("private provider detail"))),
            "a2": Route("A", 0, make("a2", "same family")),
            "timeout": Route("B", 1, make("timeout", error=TimeoutError())),
            "empty": Route("B", 1, make("empty", "  ")),
            "error": Route("B", 1, make("error", error=RuntimeError("private provider detail"))),
            "b": Route("B", 2, make("b", "independent")),
            "local": Route("C", 0, make("local", "offline fallback")),
        }

    def router(self, **policies):
        return Router(self.routes, policies, self.budget, lambda: self.clock, cooldown=10)

    def test_task_classes_choose_different_models(self):
        r = self.router(BUILD=("b",), ROUTINE=("local",))
        self.assertEqual(r.run("BUILD", "synthetic").route, "b")
        self.assertEqual(r.run("ROUTINE", "synthetic").route, "local")

    def test_fallback_in_order_and_failed_attempts_charged(self):
        r = self.router(BUILD=("a", "timeout", "empty", "error", "b", "local"))
        out = r.run("BUILD", "synthetic")
        self.assertEqual(out.route, "local")
        self.assertEqual(self.calls, ["a", "timeout", "empty", "error", "local"])
        self.assertEqual([a.reason for a in out.attempts], ["auth_failure_breaker_tripped", "timeout", "empty_or_invalid", "provider_error", "budget_denied", "success"])
        self.assertEqual((self.budget.day_used, self.budget.run_used), (4, 4))

    def test_breaker_skips_then_allows_retry_after_cooldown(self):
        r = self.router(BUILD=("a", "local"))
        r.run("BUILD", "synthetic")
        out = r.run("BUILD", "synthetic")
        self.assertEqual(out.attempts[0].reason, "circuit_open")
        self.assertEqual(self.calls.count("a"), 1)
        self.clock += 10
        self.assertEqual(r.run("BUILD", "synthetic").attempts[0].reason, "auth_failure_breaker_tripped")
        self.assertEqual(self.calls.count("a"), 2)

    def test_run_cap_denies_paid_only_without_invoking(self):
        self.budget.run_used = 4
        r = self.router(BUILD=("b",))
        out = r.run("BUILD", "synthetic")
        self.assertFalse(out.ok)
        self.assertEqual(out.attempts[0].reason, "budget_denied")
        self.assertEqual(self.calls, [])

    def test_day_cap_independently_denies_and_keeps_free_fallback(self):
        self.budget.day_used = 5
        r = self.router(BUILD=("b", "local"))
        self.assertEqual(r.run("BUILD", "synthetic").route, "local")
        self.assertEqual(self.calls, ["local"])

    def test_cap_exact_boundary_accepts_and_no_further_paid_call(self):
        self.budget.run_used = 3
        self.budget.day_used = 3
        r = self.router(BUILD=("b",))
        self.assertTrue(r.run("BUILD", "synthetic").ok)
        self.assertFalse(r.run("BUILD", "synthetic").ok)
        self.assertEqual(self.calls, ["b"])
        self.assertEqual((self.budget.run_used, self.budget.day_used), (5, 5))

    def test_independent_family_not_merely_different_model(self):
        r = self.router(VERIFY=("a2", "b"))
        out = r.run("VERIFY", "synthetic", produced_by="a")
        self.assertEqual(out.route, "b")
        self.assertEqual(out.attempts[0].reason, "same_family")
        self.assertEqual(self.calls, ["b"])

    def test_same_family_only_fails_closed(self):
        r = self.router(VERIFY=("a2", "a"))
        out = r.run("VERIFY", "synthetic", produced_by="a")
        self.assertEqual(out.status, "independent_verifier_unavailable")
        self.assertFalse(out.ok)
        self.assertEqual(self.calls, [])

    def test_unknown_or_missing_producer_fails_closed(self):
        r = self.router(VERIFY=("b",))
        for producer in (None, "unknown"):
            self.assertEqual(r.run("VERIFY", "synthetic", produced_by=producer).status, "missing_producer")
        self.assertEqual(self.calls, [])

    def test_independent_route_exhaustion_never_reuses_producer(self):
        r = self.router(REVIEW=("timeout", "a2"))
        out = r.run("REVIEW", "synthetic", produced_by="a")
        self.assertEqual(out.status, "independent_verifier_unavailable")
        self.assertEqual(self.calls, ["timeout"])

    def test_verification_alias_configuration_and_invocation_fail_closed(self):
        r = self.router(VERIFICATION=("a2",))
        for task in ("VERIFICATION", "VERIFY", " verification ", " validation "):
            with self.subTest(task=task):
                out = r.run(task, "synthetic", produced_by="a")
                self.assertEqual(out.task, "VERIFY")
                self.assertEqual(out.status, "independent_verifier_unavailable")
        self.assertEqual(self.calls, [])

    def test_lowercase_review_in_configuration_and_caller_has_same_gate(self):
        r = self.router(**{" review ": ("a2",)})
        for task in ("review", " review ", "REVIEW", "critic_review"):
            with self.subTest(task=task):
                self.assertEqual(r.run(task, "synthetic", produced_by="a").status,
                                 "independent_verifier_unavailable")
                self.assertEqual(r.run(task, "synthetic").status, "missing_producer")
        self.assertEqual(self.calls, [])

    def test_duplicate_and_unknown_configured_tasks_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate canonical"):
            self.router(VERIFY=("a2",), VERIFICATION=("b",))
        with self.assertRaisesRegex(ValueError, "unsupported configured"):
            self.router(VERIFCATION=("b",))
        with self.assertRaisesRegex(ValueError, "unsupported configured"):
            self.router(**{"  ": ("b",)})
        self.assertEqual(self.calls, [])

    def test_family_labels_reject_whitespace_and_serialize_case_consistently(self):
        for family in ("", "  ", " A", "A ", "A B", "A\tB", "Ａ"):
            with self.subTest(family=family):
                with self.assertRaises(ValueError):
                    Route(family, 0, lambda _: "never")
        self.routes["lower"] = Route("a", 0, lambda _: self.fail("same-family call"))
        r = self.router(VERIFY=("lower", "b"))
        self.assertEqual(r.run("VERIFY", "synthetic", produced_by="a").route, "b")
        self.assertEqual(self.calls, ["b"])

    def test_unknown_task_does_not_default_to_paid_route(self):
        r = self.router(BUILD=("b",))
        self.assertEqual(r.run("BUG", "synthetic").status, "unknown_task")
        self.assertEqual(self.calls, [])

    def test_trace_excludes_raw_prompt_and_error(self):
        r = self.router(BUILD=("error", "local"))
        out = r.run("BUILD", "not-for-trace")
        trace = json.dumps([asdict(a) for a in out.attempts])
        self.assertNotIn("not-for-trace", trace)
        self.assertNotIn("private provider detail", trace)

    def test_budget_input_validation(self):
        for invalid in (-1, True, 0.5):
            with self.assertRaises(ValueError):
                Budget(invalid, 5)
            with self.assertRaises(ValueError):
                Route("A", invalid, lambda _: "test")


if __name__ == "__main__":
    unittest.main()
