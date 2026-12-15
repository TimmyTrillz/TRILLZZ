import json
import tempfile
import unittest
import subprocess
from pathlib import Path
from unittest.mock import patch
import autopilot
import offline_handoff as handoff
import offline_research as offline
from test_offline_research import OfflineResearchTests

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.fx = OfflineResearchTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.root = self.fx.root
        self.cfg = self.root / "config"
        self.cfg.mkdir()
        self.job = self.fx.job
        self.fx.put_data()
        self.workers = self.root / "workers"
        self.workers.mkdir()
        for f in ("offline_research.py", "research_engine.py"):
            (self.workers / f).write_bytes(Path(offline.__file__).with_name(f).read_bytes())
        offline.publish(self.cfg / "offline-research.json", self.fx.plan | {"jobs": []})
        offline.publish(self.cfg / "autopilot.json", {k:False for k in ("enabled", "live_trading", "broker_access", "demo_orders")})
        self.grant = {
            "trial_id": "FAKE_TRIAL",
            "authority_ref": "Synthetic fixture only",
            "job_sha256": offline.digest(offline.encoded(self.job)),
            "scope": "EXACT_FULL_FILE_DEVELOPMENT",
            "files": {str(y): [handoff.hash_file(self.root / f"data/evtradelabs/canonical/EURUSD_{y}_M15.csv"),
                                handoff.hash_file(self.root / f"evidence/ev-canonical/EURUSD_{y}.json")]
                      for y in (2015, 2016)},
            "approved_utc_dates": {str(y): [f"{y}-02-02"] for y in (2015, 2016)},
            "registry_sha256": handoff.hash_file(self.root / "closed.csv"),
            "runner_sha256": handoff.hash_file(self.workers / "offline_research.py"),
            "engine_sha256": handoff.hash_file(self.workers / "research_engine.py"),
        }

    def queue(self, jobs):
        offline.publish(self.cfg / "tradez-offline-inbox.json", {"format": handoff.FORMAT, "jobs":jobs})

    def approve(self, grants):
        offline.publish(self.cfg / "tradez-offline-approvals.json", {"format": handoff.FORMAT, "grants":grants})

    def test_empty_and_missing_approval_do_not_run_prices(self):
        self.queue([])
        self.assertEqual(handoff.run(self.root)["status"], "EMPTY")
        self.queue([self.job])
        self.approve({})
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected price replay")):
            self.assertEqual(handoff.run(self.root)["actions"][0]["decision"], "BLOCKED")

    def test_fixture_receipt_cached(self):
        self.queue([self.job])
        self.approve({"NEW01":self.grant})
        first = handoff.run(self.root)["actions"][0]
        self.assertEqual(first["decision"], "DEVELOPMENT_PASS")
        self.assertTrue((self.root / "evidence/offline-research/tradez-allocations/FAKE_TRIAL.json").is_file())
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected price replay")):
            second = handoff.run(self.root)["actions"][0]
        self.assertEqual(second["decision"], "CACHED")
        self.assertEqual(first["receipt"], second["receipt"])

    def test_missing_and_changed_input_never_score(self):
        self.queue([self.job])
        self.approve({"NEW01":self.grant})
        self.fx.put_data(end_bid=1.0930)
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected price replay")):
            self.assertEqual(handoff.run(self.root)["actions"][0]["decision"], "APPROVED_INPUT_CHANGED")

    def test_scope_and_incompatible_cache_never_score(self):
        self.queue([self.job])
        wrong = dict(self.grant, approved_utc_dates={"2015":["2015-02-03"],"2016":["2016-02-02"]})
        self.approve({"NEW01": wrong})
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected price replay")):
            self.assertEqual(handoff.run(self.root)["actions"][0]["decision"], "DATE_SCOPE_MISMATCH")
        self.approve({"NEW01":self.grant})
        first = handoff.run(self.root)["actions"][0]
        self.assertEqual(first["decision"], "DEVELOPMENT_PASS")
        receipt = self.root / "evidence/offline-research" / first["receipt"] / "receipt.json"
        offline.publish(receipt, dict(offline.read(receipt), engine_sha256="0" * 64))
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected price replay")):
            self.assertEqual(handoff.run(self.root)["actions"][0]["decision"], "INCOMPATIBLE_RECEIPT_ENGINE")

    def test_two_distinct_jobs_do_not_share_a_receipt(self):
        import copy
        second = copy.deepcopy(self.job)
        second.update(mechanism_id="LOCAL-GBP-REVERSAL", rationale="Different synthetic instrument and reversal rule")
        second["spec"].update(candidate_id="OTHER01", adapter="two_bar_reversal_v1",
                              pair="GBPUSD", direction="reversal")
        for y in (2015, 2016):
            price = self.root / f"data/evtradelabs/canonical/GBPUSD_{y}_M15.csv"
            base = self.root / f"data/evtradelabs/canonical/EURUSD_{y}_M15.csv"
            price.write_text(base.read_text().replace("1.102", "1.093"))
            offline.publish(self.root / f"evidence/ev-canonical/GBPUSD_{y}.json",
                            {"canonical_sha256": handoff.hash_file(price)})
        second_grant = dict(self.grant, trial_id="FAKE_SECOND", job_sha256=offline.digest(offline.encoded(second)),
            files={str(y): [handoff.hash_file(self.root / f"data/evtradelabs/canonical/GBPUSD_{y}_M15.csv"),
                            handoff.hash_file(self.root / f"evidence/ev-canonical/GBPUSD_{y}.json")] for y in (2015, 2016)})
        self.queue([self.job, second])
        self.approve({"NEW01": self.grant, "OTHER01": second_grant})
        with patch.object(offline, "replay", wraps=offline.replay) as scored:
            first = handoff.run(self.root)["actions"]
        self.assertEqual(scored.call_count, 2)
        self.assertNotEqual(first[0]["receipt"], first[1]["receipt"])
        self.assertNotEqual(first[0]["decision"], first[1]["decision"])
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected duplicate replay")):
            again = handoff.run(self.root)["actions"]
        self.assertEqual([a["decision"] for a in again], ["CACHED", "CACHED"])
        self.assertEqual([a["receipt"] for a in again], [a["receipt"] for a in first])

    def test_inbox_pass_reaches_hook_with_global_dispatch_disabled(self):
        with patch.object(autopilot,"ROOT",self.root), patch.object(autopilot,"CONFIG",self.cfg / "autopilot.json"), patch.object(autopilot,"RUNTIME",self.root/"runtime"), patch.object(autopilot.subprocess,"run") as invoke:
            invoke.return_value = subprocess.CompletedProcess([],0,stdout='{"status":"EMPTY"}',stderr='')
            self.assertEqual(autopilot.run_once(),0)
            commands = [call.args[0] for call in invoke.call_args_list]
            self.assertTrue(any(str(c[2]).endswith("offline_handoff.py") for c in commands if len(c)>2))
            self.assertFalse(any("--allow-api" in c for c in commands))
            self.assertEqual(offline.read(self.root/"runtime/heartbeat.json")["offline_handoff"]["status"], "EMPTY")

    def test_only_one_trusted_allocation_and_next_candidate_after_block(self):
        other = dict(self.job, spec=dict(self.job["spec"], candidate_id="BAD01"))
        self.queue([other, self.job])
        self.approve({"NEW01":self.grant})
        self.assertEqual([r["decision"] for r in handoff.run(self.root)["actions"]], ["BLOCKED","DEVELOPMENT_PASS"])

if __name__ == "__main__":
    unittest.main()
