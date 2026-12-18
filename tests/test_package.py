import unittest
from tools.ufd_check import check, referenced_paths

class PackageTests(unittest.TestCase):
    def test_skill_resources_exist(self):
        self.assertEqual(check(), [])

    def test_path_extractor_finds_nested_resources(self):
        self.assertEqual(
            referenced_paths("See references/QUALITY_GATE.md and tools/ufd_engine.py."),
            ["references/QUALITY_GATE.md", "tools/ufd_engine.py"],
        )

    def test_experiment_schema_resources_are_checked(self):
        self.assertIn("schemas/experiment-protocol.schema.json",
                      referenced_paths("Use schemas/experiment-protocol.schema.json."))

    def test_schema_resources_are_checked(self):
        self.assertIn("schemas/evidence-graph.schema.json",
                      referenced_paths("Validate using schemas/evidence-graph.schema.json."))

if __name__ == "__main__":
    unittest.main()
