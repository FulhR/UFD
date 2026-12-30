#!/usr/bin/env python3
"""Check skill resource paths, JSON resources and that no second copy exists."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH_PATTERN = re.compile(r"(?<![A-Za-z0-9_.-])((?:references|integrations|tools|templates|schemas|skills)/[A-Za-z0-9_./-]+)")
PACKAGE_DIRS = ("tools", "tests", "schemas", "templates", "references", "integrations", "skills")
JSON_DIRS = ("schemas", "templates", "integrations")


def resolve_skill_root(root):
    root = Path(root)
    if (root / "SKILL.md").is_file():
        return root
    nested = root / "universal-form-discovery"
    if (nested / "SKILL.md").is_file():
        return nested
    return root


def referenced_paths(skill_text):
    paths = {match.group(1).rstrip(".,;:") for match in PATH_PATTERN.finditer(skill_text)}
    return sorted(paths)


def duplicate_issues(package_root):
    """The skill folder is the only copy. Report development folders left beside it."""
    repository_root = Path(package_root).parent
    if Path(package_root).name != "universal-form-discovery" or not (repository_root / "benchmarks").is_dir():
        return []
    return [f"duplicate folder beside the package: {name}. Move its changes into universal-form-discovery/{name}"
            for name in PACKAGE_DIRS
            # An updated clone can keep an empty folder with old bytecode.
            if any(p.is_file() and p.suffix != ".pyc" for p in (repository_root / name).rglob("*"))]


def check(root=ROOT):
    package_root = resolve_skill_root(root)
    skill = package_root / "SKILL.md"
    if not skill.is_file():
        return ["missing: SKILL.md"]
    issues = []
    skill_text = skill.read_text(encoding="utf-8")
    for relative in referenced_paths(skill_text):
        if not (package_root / relative).exists():
            issues.append("missing referenced resource: " + relative)
    for folder in JSON_DIRS:
        directory = package_root / folder
        if not directory.is_dir():
            continue
        for json_path in sorted(directory.rglob("*.json")):
            try:
                json.loads(json_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                issues.append(
                    "invalid JSON resource: "
                    + json_path.relative_to(package_root).as_posix()
                    + ": " + str(exc)
                )
    issues.extend(duplicate_issues(package_root))
    return issues


def main():
    issues = check()
    if issues:
        print("Arjé package check: FAIL")
        for issue in issues:
            print("- " + issue)
        return 1
    print("Arjé package check: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
