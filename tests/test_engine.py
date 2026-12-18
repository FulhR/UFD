import json, tempfile, unittest
from pathlib import Path
from tools.ufd_engine import validate, init

class EngineTests(unittest.TestCase):
    def valid_plan(self):
        return {"title":"T","question":"Q?","objective":"O","domains":["math"],"constraints":["none"],"baseline":"B","success_criteria":["S"],"failure_criteria":["F"],"hypotheses":[{"id":"H1","mechanism":"A","prediction":"P","discriminating_test":"T","status":"proposed"},{"id":"H0","mechanism":"null","prediction":"P0","discriminating_test":"T0","status":"proposed"}]}
    def test_valid_plan(self): self.assertEqual(validate(self.valid_plan()), [])
    def test_requires_rival_hypotheses(self):
        p=self.valid_plan(); p["hypotheses"]=p["hypotheses"][:1]
        self.assertTrue(any("at least two" in e for e in validate(p)))
    def test_duplicate_ids(self):
        p=self.valid_plan(); p["hypotheses"][1]["id"]="H1"
        self.assertTrue(any("duplicate" in e for e in validate(p)))
    def test_init_creates_workspace(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"plan.json"; src.write_text(json.dumps(self.valid_plan()))
            out=Path(d)/"study"; init(src,out)
            self.assertTrue((out/"plan.json").exists())
            self.assertTrue((out/"claims.json").exists())

if __name__=="__main__": unittest.main()
