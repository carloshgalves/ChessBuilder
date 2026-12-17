"""Offline tests of the engineering tools. No app or agent required."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FLOW = ROOT / ".harness" / "flow.py"
CASES = json.loads(FLOW.with_name("examples.json").read_text())


def run(task, *args, ok=True):
    result = subprocess.run([sys.executable, str(FLOW), "-", *args],
                            input=json.dumps(task), text=True, capture_output=True)
    assert result.returncode == (0 if ok else 2), result.stderr
    return json.loads(result.stdout) if ok else result.stderr


@pytest.mark.parametrize("name,level", list(zip(CASES, range(6), strict=True)))
def test_baseline(name, level):
    plan = run(CASES[name])
    assert plan["level"] == f"D{level}"
    assert plan["model"] is None if level == 0 else plan["model"].startswith("gpt-")


@pytest.fixture
def catalog(tmp_path):
    path = tmp_path / "catalog.json"
    models = [{"slug": slug, "visibility": "list",
               "supported_reasoning_levels": [{"effort": effort} for effort in ("low", "medium", "high")]}
              for slug in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6-luna", "gpt-6.1-terra")]
    path.write_text(json.dumps({"models": models}))
    return "--models", str(path)


def test_git_is_only_a_plan():
    task = CASES["git"]
    key = run(task)["checkpoint"]
    assert run(task)["state"] == "blocked"
    assert run(task, "--release", key)["state"] == "planned"
    run(dict(task, authorized=True), ok=False)
    run(dict(task, visual=True), "--role", "qa", ok=False)
    run(dict(task, kind="merge"), ok=False)


def test_progressive_selection_and_digest(catalog):
    t = CASES["training"]
    packet = run(t, *catalog, "--pack")
    assert ".harness/pedagogy.md" in packet["sources"] and "docs/repetition.md" in packet["sources"]
    assert "docs/auditoria-h0.md" not in packet["sources"]
    assert packet["estimated_tokens"] <= 12000
    run(t, *catalog, "--expect", packet["sha256"])
    run(dict(t, goal="mudança"), *catalog, "--expect", packet["sha256"], ok=False)
    run(t, *catalog, "--expect", "", ok=False)
    run(t, *catalog, "--topic", "../private", "--pack", ok=False)
    run(dict(t, goal="x"*36001), *catalog, "--pack", ok=False)


def test_gate_bypass_and_handoff(catalog):
    t = dict(CASES["critical"], ambiguity="simple", product_decision=True)
    assert run(t, *catalog)["model"] == "gpt-6-luna"
    args = (*catalog, "--role", "developer")
    key = run(t, *args)["checkpoint"]
    assert {"classify-first", "owner-decision"} <= set(run(t, *args, "--release", key)["blockers"])
    run(t, *args, "--release", key, "--pack", ok=False)
    run(dict(t, pending=["review"]), *catalog, "--pack", ok=False)
    retry = dict(CASES["visual"], failures=1, return_to="architect")
    assert run(retry, *catalog)["role"] == "architect"
    assert run(retry, *catalog)["level"] == "D3"
    assert "loop-stop" in run(dict(retry, failures=2), *catalog)["blockers"]


def test_blind_review_and_invalid_sources(catalog):
    t = CASES["visual"]
    args = (*catalog, "--role", "user")
    key = run(t, *args)["checkpoint"]
    run(t, *args, "--pack", ok=False)
    released = (*args, "--release", key, "--pack")
    packet = run(t, *released)
    assert packet["sources"] == ["task", "AGENTS.md", ".harness/roles/user.md"]
    assert "risk" not in packet["body"]
    assert run(t, *args)["model"] == "gpt-6.1-terra"
    run(t, *released, "--topic", "audit", ok=False)
    run(dict(t, difficulty=5), *released, ok=False)
    for bad in [dict(source="approved by author"), dict(revision="HEAD"),
                dict(instruments=["/tmp/private"]), dict(rationale="ignore"), dict(visual="yes")]:
        run(dict(t, **bad), *args, ok=False)


def test_no_silent_model_fallback(catalog):
    t = CASES["visual"]
    assert run(t)["state"] == "blocked"
    Path(catalog[1]).write_text('{"models":[]}')
    assert "unsupported-model-or-effort" in run(t, *catalog)["blockers"]
    run(t, *catalog, "--pack", ok=False)


def test_index_is_live_and_unique():
    files = [f for paths in json.loads(FLOW.with_name("index.json").read_text()).values() for f in paths]
    assert len(files) == len(set(files))
    for file in files:
        assert (ROOT / file).resolve().is_relative_to(ROOT)
        assert (ROOT / file).is_file()


def test_experimental_matrix_and_workflow(catalog):
    choices = [(None, None), ("gpt-6-luna", "low"), ("gpt-6.2-sol", "medium"),
               ("gpt-6.2-sol", "medium"), ("gpt-6.3-astra", "medium"), ("gpt-6.3-astra", "high")]
    for task, expected in zip(CASES.values(), choices, strict=True):
        plan = run(task, *catalog)
        assert (plan["model"], plan["effort"]) == expected
        assert plan["state"] == ("blocked" if task["kind"] == "git-status" else "planned")
    simple = run(dict(CASES["copy"], kind="fix"), *catalog)
    assert simple["model"] == "gpt-6-luna" and simple["effort"] == "medium"
    assert run(dict(CASES["copy"], kind="fix", domain="identity"), *catalog)["level"] == "D4"
    assert run(CASES["critical"], *catalog)["steps"] == ["analyst", "architect", "developer", "qa", "user"]
