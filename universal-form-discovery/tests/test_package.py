import re
import tempfile
import unittest
from pathlib import Path

from tools.ufd_check import check, duplicate_issues, referenced_paths


class PackageTests(unittest.TestCase):
    def test_skill_resources_exist_without_a_second_copy(self):
        self.assertEqual(check(), [])


    def test_repository_and_package_versions_match_release_header(self):
        location = Path(__file__).resolve().parents[1]
        repository = location if (location / "CHANGELOG.md").is_file() else location.parent
        package = repository / "universal-form-discovery"
        pattern = re.compile(r"(?:Development line|Package version|Version):\*\*\s*`?([0-9]+\.[0-9]+\.[0-9]+-dev)`?")
        version_sources = [
            repository / "README.md",
            package / "README.md",
            package / "SKILL.md",
        ]
        versions = []
        for path in version_sources:
            text = path.read_text(encoding="utf-8")
            match = pattern.search(text)
            self.assertIsNotNone(match, "version metadata missing from " + str(path))
            versions.append(match.group(1))
        changelog = (repository / "CHANGELOG.md").read_text(encoding="utf-8")
        release = re.search(r"^##\s+([0-9]+\.[0-9]+\.[0-9]+-dev)", changelog, re.MULTILINE)
        self.assertIsNotNone(release, "unreleased version missing from CHANGELOG.md")
        self.assertEqual(len(set(versions + [release.group(1)])), 1)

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

    def test_second_copy_beside_the_package_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            repository = Path(temp)
            package = repository / "universal-form-discovery"
            package.mkdir()
            (repository / "tools").mkdir()
            (repository / "tools" / "tool.py").write_text("x", encoding="utf-8")
            self.assertEqual(duplicate_issues(package), [])  # An installed skill can have any neighbors.
            (repository / "benchmarks").mkdir()
            (repository / "tools" / "tool.py").unlink()
            (repository / "tools" / "old.pyc").write_bytes(b"")
            self.assertEqual(duplicate_issues(package), [])
            (repository / "tools" / "tool.py").write_text("x", encoding="utf-8")
            self.assertEqual(len(duplicate_issues(package)), 1)

    def test_json_resources_are_parsed(self):
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp) / "universal-form-discovery"
            (package / "schemas").mkdir(parents=True)
            (package / "SKILL.md").write_text("Use schemas/bad.json.", encoding="utf-8")
            (package / "schemas" / "bad.json").write_text('{"ok":', encoding="utf-8")
            issues = check(package)
            self.assertTrue(any("invalid JSON resource: schemas/bad.json" in issue for issue in issues))

    def test_standalone_skill_does_not_require_development_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            package = Path(temp) / "universal-form-discovery"
            (package / "tools").mkdir(parents=True)
            (package / "SKILL.md").write_text("Self-contained.", encoding="utf-8")
            (package / "tools" / "tool.py").write_text("pass", encoding="utf-8")
            self.assertEqual(duplicate_issues(package), [])


if __name__ == "__main__":
    unittest.main()
