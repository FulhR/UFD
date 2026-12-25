import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from tools import ufd_memory as memory, ufd_orchestrator as orch

ROOT = Path(__file__).resolve().parents[1]


def record(outcome="supported", source="a", **changes):
    return {"domain": "math", "question": "Is f convex?", "conditions": {"n": 3},
            "outcome": outcome, "source_artifact_sha256": source * 64, **changes}


class MemoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "memory"

    def pair(self, left, right):
        memory.add_record(self.store, record("supported", "a", **left))
        return memory.add_record(self.store, record("refuted", "b", **right))["conflicts"]

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = memory.main([str(a) for a in args])
        return code, json.loads(out.getvalue()) if out.getvalue() else None, err.getvalue()

    def test_direct_conflict_keeps_both_records(self):
        found = self.pair({}, {"question": "  Is f\n convex? ", "conditions": {"n": 3.0}})
        self.assertEqual([c["category"] for c in found], ["direct"])
        self.assertFalse(found[0]["same_source"])
        self.assertEqual(len(memory.load_records(self.store)), 2)

    def test_changed_condition_is_not_direct(self):
        found = self.pair({}, {"conditions": {"n": 4}})
        self.assertEqual(found[0]["category"], "different_conditions")
        self.assertEqual(found[0]["reasons"], ["condition differs: n"])

    def test_missing_information_is_never_called_direct(self):
        cases = [
            {"conditions": None}, {"conditions": {}}, {"conditions": {"n": 3, "m": 1}},
            {"conditions": {"n": "3"}}, {"conditions": {"n": True}},
            {"question": "is F convex?"}, {"domain": "logic"},
        ]
        for i, change in enumerate(cases):
            with self.subTest(change=change):
                self.store = self.root / str(i)
                self.assertEqual(self.pair({}, change)[0]["category"], "underspecified")

    def test_true_is_not_the_number_one(self):
        found = self.pair({"conditions": {"n": 1}}, {"conditions": {"n": True}})
        self.assertEqual(found[0]["category"], "underspecified")

    def test_unrelated_records_do_not_conflict(self):
        for outcome in ("failed", "inconclusive"):
            memory.add_record(self.store, record(outcome, "c"))
        self.assertEqual(self.pair({"question": "Is x² convex?"}, {"question": "Is x2 convex?"}), [])

    def test_opposite_readings_of_one_source_are_flagged(self):
        memory.add_record(self.store, record("supported"))
        found = memory.add_record(self.store, record("refuted"))["conflicts"]
        self.assertTrue(found[0]["same_source"])

    def test_repeated_add_is_idempotent(self):
        first = memory.add_record(self.store, record())
        again = memory.add_record(self.store, record())
        self.assertTrue(first["created"])
        self.assertFalse(again["created"])
        self.assertEqual(first["record"], again["record"])
        self.assertEqual([p.suffix for p in (self.store / "records").iterdir()], [".json"])

    def test_v1_and_v2_records_share_a_store(self):
        orch.add_memory_record(self.store, {"domain": "math", "question": "Is f convex?",
                                            "outcome": "refuted", "source_artifact_sha256": "b" * 64})
        found = memory.add_record(self.store, record())["conflicts"]
        self.assertEqual(found[0]["category"], "underspecified")
        self.assertEqual(found[0]["reasons"], ["conditions not declared"])
        self.assertEqual(len(orch.query_memory(self.store, "math")), 2)

    def test_v1_records_without_a_question_are_not_paired(self):
        for outcome in ("supported", "refuted"):
            orch.add_memory_record(self.store, {"outcome": outcome, "source_artifact_sha256": "b" * 64})
        self.assertEqual(memory.find_conflicts(memory.load_records(self.store)), [])

    def test_invalid_records_are_rejected_before_writing(self):
        bad = [{"question": " "}, {"question": "x" * 2001}, {"outcome": "established"},
               {"source_artifact_sha256": "A" * 64}, {"extra": 1}, {"conditions": {"n": [1]}},
               {"conditions": {"n": float("nan")}}, {"conditions": {"n": 1, " n": 2}},
               {"created_at": "2026-12-25T00:00:00"}, {"created_at": 5}]
        for change in bad:
            with self.subTest(change=change), self.assertRaises(ValueError):
                memory.add_record(self.store, dict(record(), **change))
        self.assertFalse(self.store.exists())

    def test_tampering_is_reported_and_blocks_reads(self):
        rid = memory.add_record(self.store, record())["record"]["record_id"]
        path = self.store / "records" / (rid + ".json")
        item = json.loads(path.read_text(encoding="utf-8"))
        item["outcome"] = "refuted"
        # Recomputing only the outer hash must not be enough.
        item["record_sha256"] = orch.sha256({k: v for k, v in item.items() if k != "record_sha256"})
        path.write_text(json.dumps(item), encoding="utf-8")
        code, output, _ = self.cli("verify", self.store)
        self.assertEqual((code, output["valid_records"], len(output["errors"])), (1, 0, 1))
        self.assertEqual(self.cli("search", self.store, "convex")[0], 2)
        with self.assertRaises(ValueError):
            memory.add_record(self.store, record("failed"))

    def test_search_ranks_filters_and_shows_opposition(self):
        memory.add_record(self.store, record(notes="annealing schedule"))
        self.pair({"question": "Does annealing help?"}, {"question": "Does annealing help?"})
        hits = memory.search(memory.load_records(self.store), "annealing")
        self.assertEqual([h["score"] for h in hits], [2, 2, 1])
        self.assertEqual(hits[0]["opposed_by"], {"direct": [hits[1]["record"]["record_id"]]})
        self.assertEqual(hits[2]["opposed_by"], {})
        self.assertEqual(len(memory.search(memory.load_records(self.store), "annealing", outcome="refuted")), 1)
        self.assertEqual(memory.search(memory.load_records(self.store), "annealing", domain="logic"), [])
        with self.assertRaises(ValueError):
            memory.search([], "???")

    def test_command_line_contract(self):
        source = self.root / "result.json"
        source.write_text("{}", encoding="utf-8")
        for name, outcome in (("a", "supported"), ("b", "refuted")):
            raw = record(outcome)
            del raw["source_artifact_sha256"]
            (self.root / name).write_text(json.dumps(raw), encoding="utf-8")
            code, output, _ = self.cli("add", self.store, self.root / name, "--artifact", source)
            self.assertEqual(code, 0)
        self.assertEqual(output["record"]["source_artifact_sha256"], hashlib.sha256(b"{}").hexdigest())
        code, output, _ = self.cli("conflicts", self.store)
        self.assertEqual((code, output["counts"]["direct"]), (1, 1))
        self.assertEqual(self.cli("verify", self.store)[0], 0)
        code, output, _ = self.cli("search", self.store, "convex", "--limit", 1)
        self.assertEqual((code, output["total"], len(output["results"])), (0, 2, 1))
        code, output, error = self.cli("search", self.root / "missing", "x")
        self.assertEqual((code, output), (2, None))
        self.assertIn("does not exist", error)

    def test_example_matches_schema_fields(self):
        raw = json.loads((ROOT / "templates/discovery-memory.example.json").read_text(encoding="utf-8"))
        schema = json.loads((ROOT / "schemas/discovery-memory.schema.json").read_text(encoding="utf-8"))
        memory.normalize_record(raw)
        self.assertEqual(set(schema["properties"]), memory.FIELDS)
        self.assertEqual(schema["properties"]["outcome"]["enum"], list(orch.OUTCOMES))
        for name, limit in memory.LIMITS.items():
            self.assertEqual(schema["properties"][name]["maxLength"], limit)


if __name__ == "__main__":
    unittest.main()
