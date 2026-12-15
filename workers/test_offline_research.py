import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import offline_research as offline


class OfflineResearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "closed.csv").write_text("master_mechanism_id,overall_verdict\nM04,rejected\n")
        self.job = {
            "mechanism_id": "LOCAL-MOMENTUM", "rationale": "Fixture for the bar simulator.",
            "development_years": [2015, 2016], "min_trades_per_year": 1,
            "max_drawdown_pips": 50, "stress_extra_slippage_each_fill": 0.5,
            "spec": {"candidate_id": "NEW01", "adapter": "one_bar_direction_v1",
                     "pair": "EURUSD", "direction": "continuation", "entry_hour_utc": 8,
                     "pip_size": 0.0001, "commission_pips_round_trip": 1,
                     "slippage_pips_each_fill": 0.25},
        }
        self.plan = {"approved_development_years": [2015, 2016],
                     "do_not_retest_csv": "closed.csv", "jobs": [self.job]}

    def run_plan(self):
        return offline.run(self.plan, self.root)["actions"][0]

    def put_data(self, end_bid=1.1020):
        for year in (2015, 2016):
            data = self.root / f"data/evtradelabs/canonical/EURUSD_{year}_M15.csv"
            data.parent.mkdir(parents=True, exist_ok=True)
            data.write_text(
                "timestamp_utc,bid_open,bid_close,ask_open\n"
                f"{year}-02-02T07:30:00Z,1.1000,1.1000,1.1001\n"
                f"{year}-02-02T07:45:00Z,1.1000,1.1005,1.1001\n"
                f"{year}-02-02T08:00:00Z,1.1006,1.1006,1.1007\n"
                f"{year}-02-02T08:15:00Z,{end_bid},{end_bid},{end_bid + 0.0001}\n"
                f"{year}-02-02T08:30:00Z,{end_bid},{end_bid},{end_bid + 0.0001}\n")
            proof = self.root / f"evidence/ev-canonical/EURUSD_{year}.json"
            offline.publish(proof, {"canonical_sha256": offline.digest(data.read_bytes())})

    def test_historical_duplicate_and_related_rule_never_load_prices(self):
        legacy = dict(self.job["spec"], candidate_id="OLD01", max_hold_bars=1)
        offline.publish(self.root / "queue/research-specs/old.json", legacy)
        with patch.object(offline, "replay", side_effect=AssertionError("unexpected replay")):
            self.assertEqual(self.run_plan()["decision"], "ALREADY_REGISTERED")
            self.job["spec"]["entry_hour_utc"] = 9
            self.assertEqual(self.run_plan()["decision"], "REVIEW_RELATED_RULE")
            self.job["mechanism_id"] = "M04"
            self.assertEqual(self.run_plan()["decision"], "CLOSED_MECHANISM")

    def test_data_repair_retries_and_completed_outcome_stays_frozen(self):
        blocked = self.run_plan()
        self.assertEqual(blocked["decision"], "DATA_COVERAGE")
        self.assertEqual(self.run_plan()["receipt"], blocked["receipt"])
        self.put_data()
        finished = self.run_plan()
        self.assertEqual(finished["decision"], "DEVELOPMENT_PASS")
        path = self.root / "evidence/offline-research" / finished["receipt"] / "receipt.json"
        pooled = offline.read(path)["result"]["pooled"]
        self.assertEqual(pooled["base"]["net_pips"], 23)
        self.assertEqual(pooled["stress"]["net_pips"], 21)
        self.put_data(end_bid=1.0990)
        self.assertEqual(self.run_plan()["receipt"], finished["receipt"])
        self.job["max_drawdown_pips"] = 100
        self.assertEqual(self.run_plan()["decision"], "FROZEN_JOB_CHANGED")

    def test_cost_failure_requires_one_material_fix_and_retains_costs(self):
        self.put_data(end_bid=1.1008)
        failed = self.run_plan()
        self.assertEqual(failed["decision"], "COST_SENSITIVITY")
        changed = copy.deepcopy(self.job)
        self.plan["jobs"] = [changed]
        changed["spec"].update(candidate_id="FIX01", max_hold_bars=4)
        changed["correction"] = {"parent_receipt": failed["receipt"], "evidence": "Reviewed hold thesis.",
                                 "failure": "COST_SENSITIVITY"}
        changed["spec"]["commission_pips_round_trip"] = 0.1
        self.assertEqual(self.run_plan()["decision"], "REVIEW_RELATED_RULE")
        changed["spec"]["commission_pips_round_trip"] = 1
        self.assertEqual(self.run_plan()["decision"], "DATA_COVERAGE")
        changed["spec"].update(candidate_id="FIX02", max_hold_bars=8)
        self.assertEqual(self.run_plan()["decision"], "CORRECTION_ALREADY_USED")


if __name__ == "__main__":
    unittest.main()
