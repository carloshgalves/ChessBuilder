"""Build and verify one clean checkout, then compare both suites to the H2 inventory."""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from evidence import collect

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend/dist"
STAMP = DIST / ".revision.json"
FIXED = {"A1", "A2", "C3", "B1", "B2", "C1", "C2", "F1", "F2", "F3", "M3", "R1", "R2"}


def revision():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("dirty checkout")
    return git("rev-parse", "HEAD")


def artifacts():
    if not (DIST / "index.html").is_file():
        raise ValueError("missing build")
    return {str(p.relative_to(DIST)): sha256(p.read_bytes()).hexdigest()
            for p in DIST.rglob("*") if p.is_file() and p != STAMP}


def verify():
    rev = revision()
    if json.loads(STAMP.read_text()) != [rev, artifacts()]:
        raise ValueError("stale or modified build")
    return rev


def scenario(row):
    parts = [row["criterion"], row["task"].split("::")[-1]]
    if "epoch" in row:
        parts.extend([str(row["epoch"]), row["label"]])
    return " | ".join(parts)


def compare(rows, fixed=FIXED):
    baseline = {name: status for status, name in (
        line.split("\t") for line in (ROOT / "acceptance/h2.tsv").read_text().splitlines()
    )}
    seen = Counter(map(scenario, rows))
    if len(baseline) != 81 or seen != Counter(baseline.keys()):
        raise ValueError(f"missing, duplicate or unexpected scenarios: {seen - Counter(baseline.keys())}, "
                         f"{Counter(baseline.keys()) - seen}")
    return [scenario(r) for r in rows if r["result"] == "fail"
            and (r["criterion"] in fixed or baseline[scenario(r)] == "pass")]


def run():
    rev = verify()
    files = []
    for cmd in ([sys.executable, "-m", "pytest", "-q", "acceptance", "--tb=short"],
                ["node", "frontend/h2/journey.mjs"]):
        out = tempfile.mkdtemp(prefix="h3-")
        browser = cmd[0] == "node"
        code = subprocess.call(cmd, cwd=ROOT, env=dict(os.environ, TMPDIR=out))
        path, = Path(out).glob("h2-web-*/events.jsonl" if browser else "h2-accept-*/results.jsonl")
        rows = collect([path])["checks"]
        failures = [r["task"] for r in rows if r["result"] == "fail"]
        if code != int(bool(failures)):
            raise ValueError("executor failed or returned inconsistent status")
        if not browser and sorted(failures) != json.loads(path.with_name("failed.json").read_text()):
            raise ValueError("additional pytest failures")
        files.extend(rows)
    if verify() != rev or any(row["revision"] != rev for row in files):
        raise ValueError("revision changed")
    print(rev, Counter(row["result"] for row in files))
    regressions = compare(files)
    if regressions:
        raise SystemExit("\n".join(regressions))


if __name__ == "__main__":
    action, = sys.argv[1:]
    if action == "build":
        before = revision()
        subprocess.run(["npm", "run", "build"], cwd=ROOT / "frontend", check=True)
        STAMP.write_text(json.dumps([before, artifacts()]))
        verify()
    elif action == "verify":
        print(verify())
    elif action == "run":
        run()
    else:
        raise SystemExit("use build, verify or run")
