import json
import unittest
from pathlib import Path

import lab

ROOT = Path(__file__).parent


class OperationalRagTests(unittest.TestCase):
    def test_search_uses_two_close_markdown_sources_with_stable_ranking(self):
        first = lab.run()
        second = lab.run()
        candidates = first["scenarios"][0]["candidates"]
        self.assertGreaterEqual(len(candidates), 2)
        self.assertEqual(candidates, second["scenarios"][0]["candidates"])
        self.assertEqual([c["id"] for c in candidates], ["report-restore", "policy-retention"])
        self.assertIn("The restore succeeded", candidates[0]["excerpt"])
        self.assertIn("retention note", candidates[1]["excerpt"])
        self.assertTrue(all("score" not in c for c in candidates))
        self.assertTrue(all(c["source"].endswith(".md") for c in candidates))

    def test_question_terms_keep_the_punctuated_last_word(self):
        self.assertEqual(lab.QUESTION, "Is the verified backup still available?")
        self.assertEqual(lab._terms(lab.QUESTION), ["verified", "backup", "still", "available"])

    def test_same_ranked_candidates_for_both_modes(self):
        scenarios = [s for s in lab.run()["scenarios"] if s["id"] != "rebuild"]
        ranking = scenarios[0]["candidates"]
        self.assertTrue(ranking)
        self.assertTrue(all(s["candidates"] == ranking for s in scenarios))
        withdrawn = next(s for s in scenarios if s["id"] == "withdrawn")
        self.assertEqual(withdrawn["candidates"][0]["id"], "report-restore")
        self.assertEqual(withdrawn["outcome"]["naive"]["evidence_ids"], ["report-restore"])
        self.assertEqual(withdrawn["outcome"]["verified"]["evidence_ids"], ["catalog-withdrawn"])

    def test_historical_yes_catalog_withdrawn(self):
        outcome = next(s for s in lab.run()["scenarios"] if s["id"] == "withdrawn")["outcome"]
        self.assertEqual(outcome["naive"]["state"], "available")
        self.assertEqual(outcome["verified"]["state"], "withdrawn")
        self.assertIn("catalog-withdrawn", outcome["verified"]["evidence_ids"])

    def test_catalog_available(self):
        scenario = next(s for s in lab.run()["scenarios"] if s["id"] == "available")
        self.assertEqual(scenario["outcome"]["verified"]["state"], "available")
        self.assertEqual(scenario["outcome"]["catalog"]["state"], "available")

    def test_catalog_failure_modes_do_not_confirm(self):
        scenarios = {s["id"]: s for s in lab.run()["scenarios"]}
        expected_reasons = {
            "missing": "catalog-record-missing",
            "invalid-record": "catalog-record-invalid",
            "wrong-id": "catalog-id-mismatch",
            "unavailable": "catalog-unavailable",
        }
        for scenario_id, reason in expected_reasons.items():
            with self.subTest(scenario=scenario_id):
                verified = scenarios[scenario_id]["outcome"]["verified"]
                self.assertEqual(verified, {"state": "unconfirmed", "reason": reason, "evidence_ids": []})
                self.assertIsNone(scenarios[scenario_id]["outcome"]["catalog"])

    def test_malformed_catalog_records_never_confirm(self):
        for raw in ('[]', '{', '{"id":"backup-aurora","state":"available","revision":4,"evidence_id":"x"}',
                    '{"id":"backup-aurora","state":"available","revision":"v1","evidence_id":" "}'):
            with self.subTest(raw=raw):
                result, record = lab.verify_current("backup-aurora", lambda _: json.loads(raw))
                self.assertEqual(result, {"state": "unconfirmed", "reason": "catalog-record-invalid", "evidence_ids": []})
                self.assertIsNone(record)

    def test_catalog_is_separate_read_only_lookup_by_id(self):
        requested = []
        result, record = lab.verify_current("backup-aurora", lambda copy_id: requested.append(copy_id) or {
            "id": copy_id, "revision": "catalog-v1", "state": "available", "evidence_id": "catalog-available"
        })
        self.assertEqual(requested, ["backup-aurora"])
        self.assertEqual(result["evidence_ids"], ["catalog-available"])
        self.assertEqual(record["revision"], "catalog-v1")

    def test_rebuild_updates_revision_not_state(self):
        before = {p.name: p.read_bytes() for p in (ROOT / "fixtures").rglob("*") if p.is_file()}
        scenario = next(s for s in lab.run()["scenarios"] if s["id"] == "rebuild")
        before_report = next(c for c in scenario["outcome"]["before"] if c["id"] == "report-restore")
        after_report = next(c for c in scenario["outcome"]["after"] if c["id"] == "report-restore")
        self.assertEqual(before_report["revision"], "v1")
        self.assertIn("The restore succeeded", before_report["excerpt"])
        self.assertEqual(after_report["revision"], "v2")
        self.assertIn("was withdrawn", after_report["excerpt"])
        self.assertEqual(after_report["verdict"]["state"], "unconfirmed")
        self.assertEqual(before, {p.name: p.read_bytes() for p in (ROOT / "fixtures").rglob("*") if p.is_file()})

    def test_expected_export_is_fixed(self):
        self.assertEqual(lab.export(), json.loads((ROOT / "fixtures/expected.json").read_text()))


if __name__ == "__main__":
    unittest.main()
