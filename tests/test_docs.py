import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^)#\s]+)")
SKIP = {
    "graphify-out",
    ".github",
    ".pytest_cache",
    ".venv",
    "node_modules",
}  # templates and generated folders


def _reachable():
    seen, todo = set(), [ROOT / "README.md"]
    while todo:
        md = todo.pop()
        if md in seen or not md.exists():
            continue
        seen.add(md)
        for target in LINK.findall(md.read_text(encoding="utf-8")):
            if "://" in target:
                continue
            path = (md.parent / target).resolve()
            if path.is_dir():
                todo += list(path.glob("*.md"))
            elif path.suffix == ".md":
                todo.append(path)
    return seen


def test_no_orphan_docs():
    reachable = _reachable()
    orphans = [
        p.relative_to(ROOT).as_posix()
        for p in ROOT.rglob("*.md")
        if ".git" not in p.parts and not SKIP & set(p.parts) and p.resolve() not in reachable
    ]
    assert orphans == []


def test_errors_are_one_line_not_tracebacks():
    script = ROOT / ".claude/skills/blender-cinema/scripts/plan.py"
    p = subprocess.run(
        [sys.executable, str(script), "missing_shotlist.json"], capture_output=True, text=True
    )
    assert p.returncode == 1
    assert "Traceback" not in p.stderr and "hint:" in p.stderr
