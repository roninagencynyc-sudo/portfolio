from dataclasses import replace
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from meter import Hold, Meter, ROOT, benchmark, plan_context, sha


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"context"
        shutil.copytree(ROOT,self.root)

    def test_scoped_and_baseline_same_oracle_less_context(self):
        report=benchmark(self.root)
        self.assertTrue(report["output_oracle_equal"])
        full=report["runs"]["full_baseline"]["ledger"]["usage"]["estimated"]
        scoped=report["runs"]["stage_scoped"]["ledger"]["usage"]["estimated"]
        self.assertEqual((full["input"],scoped["input"]),(264,67))
        self.assertEqual((full["output"],scoped["output"]),(6,6))
        self.assertEqual(full["attempts"],scoped["attempts"])
        self.assertEqual(report,benchmark(self.root))

    def test_unselected_corruption_not_loaded(self):
        (self.root/"reference"/"irrelevant.txt").write_text("tampered")
        plan=plan_context(self.root,"build")
        self.assertNotIn("reference/irrelevant.txt",plan.names)
        with self.assertRaises(Hold):
            plan_context(self.root,"build",full=True)

    def test_selected_tamper_is_hold(self):
        (self.root/"reference"/"schema.txt").write_text("tampered")
        with self.assertRaises(Hold):
            plan_context(self.root,"build")

    def test_missing_required_is_hold(self):
        (self.root/"02-build"/"instructions.txt").unlink()
        with self.assertRaises(Hold):
            plan_context(self.root,"build")

    def test_symlink_is_hold_even_if_hash_valid(self):
        actual=self.root/"reference"/"schema.txt"
        backup=Path(self.tmp.name)/"copy"
        shutil.copy(actual,backup)
        actual.unlink()
        actual.symlink_to(backup)
        with self.assertRaises(Hold):
            plan_context(self.root,"build")

    def test_traversal_is_hold(self):
        p=self.root/"manifest.json"
        m=json.loads(p.read_text())
        m["files"]["../copy"]=m["files"]["reference/schema.txt"]
        m["stages"]["build"].append("../copy")
        p.write_text(json.dumps(m))
        with self.assertRaises(Hold):
            plan_context(self.root,"build",manifest_digest=sha(p.read_bytes()))

    def test_resealed_context_cannot_replace_approved_manifest(self):
        p=self.root/"manifest.json"
        actual=self.root/"reference"/"schema.txt"
        actual.write_text("changed schema checksum")
        m=json.loads(p.read_text())
        m["files"]["reference/schema.txt"]=sha(actual.read_bytes())
        p.write_text(json.dumps(m))
        with self.assertRaises(Hold):
            plan_context(self.root,"build")

    def test_unknown_stage_is_hold(self):
        with self.assertRaises(Hold):
            plan_context(self.root,"name")


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.m=Meter()
        self.addCleanup(self.m.close)
        self.c=plan_context(ROOT,"intake")
        self.m.start("run",self.c.units+8)

    def test_pending_reserves_budget_and_replayed_attempt_not_dispatched(self):
        self.assertTrue(self.m.reserve("run","a",self.c,8))
        self.assertFalse(self.m.reserve("run","a",self.c,8))
        with self.assertRaises(Hold):
            self.m.reserve("run","b",self.c,1)
        self.assertEqual(self.m.summary("run")["usage"]["pending"]["attempts"],1)

    def test_pre_dispatch_planning_cap_checks_first_and_subsequent_attempts(self):
        with self.assertRaisesRegex(Hold,"planning cap"):
            self.m.reserve("run","over",self.c,9)
        self.assertTrue(self.m.reserve("run","a",self.c,8))
        self.m.settle("a","estimated",self.c.units,2)
        with self.assertRaisesRegex(Hold,"planning cap"):
            self.m.reserve("run","b",self.c,1)

    def test_conflicting_attempt_replay(self):
        self.m.reserve("run","a",self.c,8)
        with self.assertRaises(Hold):
            self.m.reserve("run","a",self.c,7)

    def test_same_total_different_reservation_split_is_conflict(self):
        self.m.reserve("run","a",self.c,8)
        changed=replace(self.c,units=self.c.units+1)
        with self.assertRaisesRegex(Hold,"conflicting attempt replay"):
            self.m.reserve("run","a",changed,7)

    def test_observed_output_exceeds_own_limit_even_if_total_fits(self):
        self.m.reserve("run","a",self.c,8)
        self.m.settle("a","observed",self.c.units-1,9)
        self.assertEqual(self.m.summary("run")["state"],"HOLD")

    def test_observed_and_estimated_distinct_replay_safe(self):
        self.m.start("both",1000)
        self.m.reserve("both","a",self.c,8)
        self.assertTrue(self.m.settle("a","observed",14,4))
        self.assertFalse(self.m.settle("a","observed",14,4))
        self.m.reserve("both","b",self.c,8)
        self.m.settle("b","estimated",12,3)
        ledger=self.m.summary("both")["usage"]
        self.assertEqual(ledger["observed"]["attempts"],1)
        self.assertEqual(ledger["observed"]["input"],14)
        self.assertEqual(ledger["estimated"]["input"],12)
        with self.assertRaises(Hold):
            self.m.settle("a","observed",14,5)

    def test_unavailable_not_zero_and_holds(self):
        self.m.reserve("run","a",self.c,8)
        self.m.settle("a","unavailable")
        summary=self.m.summary("run")
        self.assertEqual(summary["state"],"HOLD")
        self.assertIsNone(summary["usage"]["unavailable"]["input"])
        self.assertIsNone(summary["usage"]["unavailable"]["output"])
        with self.assertRaises(Hold):
            self.m.reserve("run","b",self.c,1)

    def test_observed_overage_is_preserved_and_holds(self):
        self.m.reserve("run","a",self.c,8)
        self.m.settle("a","observed",self.c.units,9)
        summary=self.m.summary("run")
        self.assertEqual(summary["state"],"HOLD")
        self.assertEqual(summary["usage"]["observed"]["output"],9)
        with self.assertRaises(Hold):
            self.m.reserve("run","b",self.c,1)

    def test_invalid_counts(self):
        self.m.reserve("run","a",self.c,8)
        for kind,i,o in [("observed",-1,2),("estimated",True,2),
                         ("observed",1.0,2),("unavailable",0,0)]:
            with self.subTest(kind=kind,input=i):
                with self.assertRaises(Hold):
                    self.m.settle("a",kind,i,o)
        self.assertEqual(self.m.summary("run")["usage"]["pending"]["attempts"],1)

    def test_settle_cannot_invent_attempt(self):
        with self.assertRaises(Hold):
            self.m.settle("not_reserved","observed",1,1)

    def test_run_cap_replay_drift_is_hold(self):
        self.m.start("run",self.c.units+8)
        with self.assertRaises(Hold):
            self.m.start("run",1000)

    def test_restart_preserves_receipt_and_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"ledger.sqlite"
            m=Meter(p)
            m.start("restart",1000)
            m.reserve("restart","attempt",self.c,8)
            m.close()
            m=Meter(p)
            try:
                self.assertEqual(m.summary("restart")["state"],"PENDING")
                self.assertFalse(m.reserve("restart","attempt",self.c,8))
                with self.assertRaisesRegex(Hold,"prior attempt unresolved"):
                    m.reserve("restart","new_attempt",self.c,8)
                self.assertTrue(m.settle("attempt","estimated",self.c.units,2))
            finally:
                m.close()
            m=Meter(p)
            try:
                self.assertFalse(m.settle("attempt","estimated",self.c.units,2))
                self.assertEqual(m.summary("restart")["usage"]["estimated"]["attempts"],1)
                self.assertEqual(m.summary("restart")["state"],"OPEN")
                self.assertTrue(m.reserve("restart","new_attempt",self.c,8))
                sql=" ".join(m.db.iterdump())
                self.assertNotIn(self.c.instruction,sql)
            finally:
                m.close()


if __name__=="__main__":
    unittest.main()
