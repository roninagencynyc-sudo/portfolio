import copy
import unittest
from odin_demo import evaluate, example, signed, manifest, digest, canonical


class OdinGate(unittest.TestCase):
    def setUp(self):
        self.bundle, self.run, self.scope, self.m, self.qa, self.approval, self.keys = example()

    def decision(self, **overrides):
        data = dict(bundle=self.bundle, run=self.run, expected_scope=self.scope,
                    sealed_manifest=self.m, technical_review=self.qa, approval=self.approval,
                    **self.keys)
        data.update(overrides)
        return evaluate(**data)

    def test_passing_private_policy(self):
        self.assertTrue(self.decision().allowed)

    def test_missing_approval(self):
        self.assertFalse(self.decision(approval=None).allowed)

    def test_altered_asset(self):
        self.assertFalse(self.decision(bundle={**self.bundle, "script": b"changed"}).allowed)

    def test_missing_or_extra_assets(self):
        for bundle in ({"script": b"x"}, {**self.bundle, "unapproved": b"extra"}):
            self.assertFalse(self.decision(bundle=bundle).allowed)

    def test_forbidden_scope(self):
        self.assertFalse(self.decision(expected_scope=("other-brand", self.scope[1], self.scope[2])).allowed)
        self.assertFalse(self.decision(expected_scope=(*self.scope[:2], "public-social")).allowed)

    def test_stale_run(self):
        self.assertFalse(self.decision(run="new-run").allowed)

    def test_failed_signed_qa(self):
        qa = {**self.qa["message"], "verdict": "REVISE"}
        self.assertFalse(self.decision(technical_review=signed(self.keys["reviewer_key"], qa)).allowed)

    def test_forged_qa(self):
        self.assertFalse(self.decision(technical_review=signed(self.keys["producer_key"], self.qa["message"])).allowed)

    def test_changed_manifest_and_resealed_with_producer(self):
        bundle = {**self.bundle, "visual": b"new"}
        m = signed(self.keys["producer_key"], manifest(bundle, self.run))
        self.assertFalse(self.decision(bundle=bundle, sealed_manifest=m).allowed)

    def test_changed_bundle_and_new_qa_needs_new_human_permission(self):
        bundle = {**self.bundle, "visual": b"new"}
        m = manifest(bundle, self.run)
        qa = {**self.qa["message"], "manifest_sha256": digest(canonical(m))}
        self.assertFalse(self.decision(bundle=bundle, sealed_manifest=signed(self.keys["producer_key"], m),
                                       technical_review=signed(self.keys["reviewer_key"], qa)).allowed)

    def test_resealed_wrong_destination(self):
        m = copy.deepcopy(self.m["message"])
        m["scope"][-1] = "public-social"
        self.assertFalse(self.decision(sealed_manifest=signed(self.keys["producer_key"], m)).allowed)

    def test_approval_signed_for_different_action(self):
        a = {**self.approval["message"], "action": "publish"}
        self.assertFalse(self.decision(approval=signed(self.keys["approver_key"], a)).allowed)

    def test_no_shared_role_key(self):
        self.assertFalse(self.decision(reviewer_key=self.keys["producer_key"]).allowed)

    def test_reject_trailing_zero_hmac_key_alias(self):
        # Variable-length HMAC-SHA256 keys with trailing NULs can be equivalent.
        base = b"x" * 16
        alias_proof = {"producer_key": base, "reviewer_key": base + b"\0",
                       "approver_key": base + b"\0\0"}
        # Distinct byte strings produce identical HMACs under the old length rule.
        self.assertEqual(signed(base, self.qa["message"]),
                         signed(alias_proof["reviewer_key"], self.qa["message"]))
        self.assertFalse(self.decision(
            **alias_proof, sealed_manifest=signed(base, self.m["message"]),
            technical_review=signed(base, self.qa["message"]),
            approval=signed(base, self.approval["message"])).allowed)

    def test_missing_stage(self):
        m = copy.deepcopy(self.m["message"])
        m["stages"].pop()
        self.assertFalse(self.decision(sealed_manifest=signed(self.keys["producer_key"], m)).allowed)

    def test_malformed_receipt(self):
        for bad in (None, {}, [], {"message": 2, "hmac_sha256": 0},
                    {"message": self.approval["message"], "hmac_sha256": "é" * 64}):
            self.assertFalse(self.decision(approval=bad).allowed)


    def test_malformed_scope_bundle_and_key(self):
        for data in ({"run": 12}, {"bundle": None}, {"reviewer_key": []}, {"run": "   "}):
            self.assertFalse(self.decision(**data).allowed)


if __name__ == "__main__":
    unittest.main()
