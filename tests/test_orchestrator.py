import sys, tempfile, unittest
from tools import ufd_orchestrator as orch

class OrchestratorTests(unittest.TestCase):
    def spec(self):
        return {"objective":"sphere","dimension":2,"bounds":[-2,2],"algorithms":["random","differential_evolution"],"population_size":4,"pilot_budget":8,"allocation_chunk":8,"total_budget":40,"seed":17}
    def test_portfolio_and_replay(self):
        artifact=orch.run_portfolio(self.spec())
        self.assertEqual(artifact["evaluations_used"],40)
        self.assertEqual(orch.verify_portfolio(artifact),[])
        self.assertGreaterEqual(artifact["allocation_counts"]["random"],1)
        self.assertGreaterEqual(artifact["allocation_counts"]["differential_evolution"],1)
    def test_budget_validation(self):
        with self.assertRaises(ValueError): orch.normalize_portfolio({"objective":"sphere","dimension":2,"pilot_budget":4,"total_budget":8})
    def test_candidate_validation(self):
        good=orch.validate_candidate([1.,2.],[[0,3],[0,3]],"sphere",claimed_value=5.)
        self.assertTrue(good["passed"])
        bad=orch.validate_candidate([1.,4.],[[0,3],[0,3]])
        self.assertFalse(bad["passed"])
    def test_subprocess_json_adapter(self):
        result=orch.run_simulator([sys.executable,"-c","import json,sys; d=json.load(sys.stdin); print(json.dumps({'twice':2*d['n']}))"],{"n":3})
        self.assertEqual(result["output"]["twice"],6)
        self.assertIn("no sandbox",result["execution_note"])
    def test_immutable_memory_keeps_failed_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            record={"domain":"math","outcome":"failed","source_artifact_sha256":"a"*64}
            a=orch.add_memory_record(tmp,record); b=orch.add_memory_record(tmp,record)
            self.assertEqual(a,b); self.assertEqual(a["epistemic_status"],"unverified_observation")
            self.assertEqual(len(orch.query_memory(tmp,"math")),1)
            with self.assertRaises(ValueError): orch.add_memory_record(tmp,{"outcome":"established","source_artifact_sha256":"a"*64})

if __name__=="__main__": unittest.main()
