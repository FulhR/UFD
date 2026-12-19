#!/usr/bin/env python3
"""Check skill resource paths, JSON resources and repository/package mirror parity."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH_PATTERN = re.compile(r"(?<![A-Za-z0-9_.-])((?:references|integrations|tools|templates|schemas|skills)/[A-Za-z0-9_./-]+)")
MIRROR_DIRS = ("tools", "tests", "schemas", "templates", "references", "integrations", "skills")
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


def _relative_files(folder):
    if not folder.is_dir():
        return set()
    return {
        item.relative_to(folder).as_posix()
        for item in folder.rglob("*")
        if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc"
    }


def mirror_issues(package_root):
    """Compare the development tree with the distributable skill when both exist."""
    package_root = Path(package_root)
    if package_root.name != "universal-form-discovery":
        return []
    repository_root = package_root.parent
    # A copied/installed skill is allowed to stand alone without its development repository.
    if not (repository_root / "tools" / "ufd_check.py").is_file():
        return []
    issues = []
    for dirname in MIRROR_DIRS:
        source = repository_root / dirname
        packaged = package_root / dirname
        source_files = _relative_files(source)
        package_files = _relative_files(packaged)
        for relative in sorted(source_files - package_files):
            issues.append(f"package is missing mirrored file: {dirname}/{relative}")
        for relative in sorted(package_files - source_files):
            issues.append(f"package has an unmirrored file: {dirname}/{relative}")
        for relative in sorted(source_files & package_files):
            source_path = source / relative
            package_path = packaged / relative
            if hashlib.sha256(source_path.read_bytes()).digest() != hashlib.sha256(package_path.read_bytes()).digest():
                issues.append(f"repository/package mismatch: {dirname}/{relative}")
    return issues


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
    issues.extend(mirror_issues(package_root))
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
