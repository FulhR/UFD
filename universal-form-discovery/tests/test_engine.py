import json
import tempfile
import unittest
from pathlib import Path

from tools.ufd_engine import validate, init
from tools.ufd_evidence import validate_graph, load_graph


class EngineTests(unittest.TestCase):
    def valid_plan(self):
        return {"title":"T","question":"Q?","objective":"O","domains":["math"],"constraints":["none"],"baseline":"B","success_criteria":["S"],"failure_criteria":["F"],"hypotheses":[{"id":"H1","mechanism":"A","prediction":"P","discriminating_test":"T","status":"proposed"},{"id":"H0","mechanism":"null","prediction":"P0","discriminating_test":"T0","status":"proposed"}]}

    def test_valid_plan(self):
        self.assertEqual(validate(self.valid_plan()), [])

    def test_requires_rival_hypotheses(self):
        plan=self.valid_plan(); plan["hypotheses"]=plan["hypotheses"][:1]
        self.assertTrue(any("at least two" in e for e in validate(plan)))

    def test_duplicate_ids(self):
        plan=self.valid_plan(); plan["hypotheses"][1]["id"]="H1"
        self.assertTrue(any("duplicate" in e for e in validate(plan)))

    def test_unhashable_hypothesis_id_rejected_without_crashing(self):
        plan=self.valid_plan(); plan["hypotheses"][0]["id"]=[]
        self.assertTrue(any("id must be" in e for e in validate(plan)))

    def test_init_creates_valid_evidence_graph(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/"plan.json"
            source.write_text(json.dumps(self.valid_plan()), encoding="utf-8")
            output=Path(directory)/"study"
            init(source, output)
            graph=load_graph(output/"claims.json")
            self.assertEqual(validate_graph(graph), [])
            self.assertEqual(graph["claims"], [])

    def test_non_object_plan_rejected_without_crash(self):
        self.assertTrue(validate(["not", "a", "plan"]))


if __name__=="__main__":
    unittest.main()
