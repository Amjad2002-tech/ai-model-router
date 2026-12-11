#!/usr/bin/env python3
"""Check that the repo's routing settings agree with each other.

Checks:
1. Every agent in .claude/agents/ has valid YAML frontmatter and uses the model and effort that routing.yaml sets.
2. Every effort value is a known level.
3. ai-model-router.zip holds exactly the files in skills/ai-model-router/.

Run from the repo root:  python scripts/check_routing.py
Exits 1 and lists every problem when something does not match.
"""
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
SKILL_DIR = ROOT / "skills" / "ai-model-router"
ZIP_PATH = ROOT / "ai-model-router.zip"

# agent file name -> path to its settings in routing.yaml
AGENT_MAP = {
    "router": ["router"],
    "spec-writer": ["stages", "spec-writer"],
    "builder": ["stages", "builder"],
    "designer": ["stages", "designer"],
    "debugger": ["stages", "debugger"],
    "hard-part": ["stages", "hard-part"],
    "reviewer-security": ["stages", "reviewers", "security"],
    "reviewer-ux": ["stages", "reviewers", "ux"],
    "reviewer-ui": ["stages", "reviewers", "ui-design"],
    "reviewer-code": ["stages", "reviewers", "code"],
    "approver": ["stages", "approver"],
}


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    try:
        return yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError as err:
        mark = getattr(err, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark else ""
        return f"frontmatter is not valid YAML{where}: {getattr(err, 'problem', err)}"


def lookup(data, keys):
    for key in keys:
        if not isinstance(data, dict) or key not in data:
            return None
        data = data[key]
    return data


def check_agents(routing, problems):
    agents_dir = ROOT / ".claude" / "agents"
    found = {p.stem for p in agents_dir.glob("*.md")}
    for name in sorted(found - AGENT_MAP.keys()):
        problems.append(f"agent '{name}' has no entry in AGENT_MAP; add it to scripts/check_routing.py")
    for name in sorted(AGENT_MAP.keys() - found):
        problems.append(f"routing expects agent '{name}', but .claude/agents/{name}.md is missing")
    for name in sorted(found & AGENT_MAP.keys()):
        path = agents_dir / f"{name}.md"
        meta = frontmatter(path)
        if meta is None:
            problems.append(f"{path.relative_to(ROOT)}: no YAML frontmatter")
            continue
        if isinstance(meta, str):
            problems.append(f"{path.relative_to(ROOT)}: {meta}")
            continue
        want = lookup(routing, AGENT_MAP[name])
        if want is None:
            problems.append(f"routing.yaml has no settings at {'.'.join(AGENT_MAP[name])}")
            continue
        for field in ("model", "effort"):
            if meta.get(field) != want.get(field):
                problems.append(
                    f"{path.relative_to(ROOT)}: {field} is '{meta.get(field)}' "
                    f"but routing.yaml says '{want.get(field)}'"
                )
        if meta.get("name") != name:
            problems.append(f"{path.relative_to(ROOT)}: name is '{meta.get('name')}', expected '{name}'")


def check_efforts(routing, problems):
    def walk(node, where):
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{where}.{key}" if where else key
                if key == "effort" and value not in EFFORTS:
                    problems.append(f"routing.yaml {here}: unknown effort '{value}'")
                if key == "ladder":
                    for level in value:
                        if level not in EFFORTS:
                            problems.append(f"routing.yaml {here}: unknown effort '{level}'")
                    if value != sorted(value, key=EFFORTS.index):
                        problems.append(f"routing.yaml {here}: ladder must go up one level at a time")
                walk(value, here)

    walk(routing, "")


def check_zip(problems):
    if not ZIP_PATH.exists():
        problems.append("ai-model-router.zip is missing; run python scripts/build_zip.py")
        return
    expected = {}
    for path in sorted(SKILL_DIR.rglob("*")):
        if path.is_file():
            arc = "ai-model-router/" + path.relative_to(SKILL_DIR).as_posix()
            expected[arc] = path.read_bytes()
    with zipfile.ZipFile(ZIP_PATH) as zf:
        actual = {i.filename: zf.read(i) for i in zf.infolist() if not i.is_dir()}
    for arc in sorted(expected.keys() - actual.keys()):
        problems.append(f"zip is missing {arc}; run python scripts/build_zip.py")
    for arc in sorted(actual.keys() - expected.keys()):
        problems.append(f"zip has {arc}, which is not in skills/; run python scripts/build_zip.py")
    for arc in sorted(expected.keys() & actual.keys()):
        if expected[arc] != actual[arc]:
            problems.append(f"zip copy of {arc} is out of date; run python scripts/build_zip.py")


def main():
    routing = yaml.safe_load((ROOT / "routing.yaml").read_text(encoding="utf-8"))
    problems = []
    check_agents(routing, problems)
    check_efforts(routing, problems)
    check_zip(problems)
    if problems:
        print(f"{len(problems)} problem(s) found:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("All routing settings, agents and the skill zip agree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
