import unittest
from tools.ufd_check import check, referenced_paths

class PackageTests(unittest.TestCase):
    def test_skill_resources_exist(self):
        self.assertEqual(check(), [])

    def test_path_extractor_finds_nested_resources(self):
        self.assertEqual(
            referenced_paths("See `references/QUALITY_GATE.md` and `tools/ufd_engine.py`."),
            ["references/QUALITY_GATE.md", "tools/ufd_engine.py"],
        )

if __name__ == "__main__":
    unittest.main()
