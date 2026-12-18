#!/usr/bin/env python3
"""Check that local resources referenced by the Agent Skill exist in this bundle."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH_PATTERN = re.compile(r"(?<![A-Za-z0-9_.-])((?:references|integrations|tools|templates)/[A-Za-z0-9_./-]+)")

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

def check(root=ROOT):
    root = resolve_skill_root(root)
    skill = root / "SKILL.md"
    if not skill.is_file():
        return ["missing: SKILL.md"]
    issues = []
    for rel in referenced_paths(skill.read_text(encoding="utf-8")):
        if not (root / rel).exists():
            issues.append("missing referenced resource: " + rel)
    return issues

def main():
    issues = check()
    if issues:
        print("UFD package check: FAIL")
        for issue in issues:
            print("- " + issue)
        return 1
    print("UFD package check: PASS")
    return 0

if __name__ == "__main__":
    sys.exit(main())
