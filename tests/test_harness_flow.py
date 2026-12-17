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
    for ref in files:
        file = ref.partition("#")[0]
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


def test_specialist_knowledge(catalog):
    def sources(task):
        return " ".join(run(task, *catalog, "--pack")["sources"])
    analyst = sources(CASES["training"])
    assert all(s in analyst for s in ("pedagogy.md", "docs/coach.md", "coach-pedagogy.md"))
    ux = sources(CASES["visual"])
    assert all(s in ux for s in ("workspace.css", "navigation.ts", "Board.tsx", "Review.tsx"))
    assert "db.py" not in ux
    arch = sources(CASES["storage"])
    assert all(s in arch for s in ("db.py", "main.py", "my_profile.py", "docs/architecture.md"))
    developer = sources(dict(CASES["copy"], kind="fix"))
    assert "playwright.config.ts" in developer and "ci.yml" in developer
    assert ".harness/README.md" in sources(dict(CASES["copy"], ambiguity="simple"))


@pytest.fixture
def dispatcher(monkeypatch):
    monkeypatch.syspath_prepend(str(FLOW.parent))
    import dispatch
    return dispatch


def test_bounded_finding_return(catalog, dispatcher, monkeypatch):
    t = dict(CASES["copy"], independent=True)
    models = json.loads(Path(catalog[1]).read_text())
    review = dict(review=True, draft="A")
    plan, calls = dispatcher.prepare(t, models, **review)
    assert plan["max_sessions"] == 3
    assert dispatcher.prepare(t, models, review=True, draft="B")[0]["approval"] != plan["approval"]
    simple, _ = dispatcher.prepare(dict(t, kind="fix"), models, **review)
    assert [s["model"] for s in simple["stages"]] == ["gpt-6.2-sol"] * 3
    initial, _ = dispatcher.prepare(dict(t, kind="fix"), models, review=True)
    assert [s["model"] for s in initial["stages"]][::2] == ["gpt-6-luna", "gpt-6.2-sol"]
    seen = []

    def fake(step, data, images, material):
        seen.append((step["role"], step["effort"], dict(material)))
        if step["role"] == "qa":
            assert "finding" not in material
            result = dict(status="finding", observed=material["artifact"], result="AC1")
        else:
            result = dict(status="ok", result="B")
        return result, {}, "local"

    monkeypatch.setattr(dispatcher, "consult", fake)
    out = list(dispatcher.execute(t, calls, "A"))
    assert seen == [("qa", "medium", {"artifact": "A"}),
                    ("developer", "medium", {"artifact": "A", "finding": "AC1"}),
                    ("qa", "medium", {"artifact": "B"})]
    assert out[-1]["status"] == "finding" and out[1]["level"] == "D2"


def test_wrong_artifact_stops_and_gates_hold(catalog, dispatcher, monkeypatch):
    models = json.loads(Path(catalog[1]).read_text())
    task = dict(CASES["copy"], independent=True)
    _, calls = dispatcher.prepare(task, models, review=True, draft="A")
    monkeypatch.setattr(dispatcher, "consult", lambda *args: (dict(status="ok", observed="B", result="B"), {}, "id"))
    out = list(dispatcher.execute(task, calls, "A"))
    assert len(out) == 1 and out[0]["status"] == "blocked"
    for overrides in (dict(visual=True), dict(pending=["owner"]), dict(product_decision=True), dict(ambiguity="simple"),
                      dict(tools=["git"]), dict(kind="merge"), dict(failures=1, return_to="developer")):
        with pytest.raises(ValueError):
            dispatcher.prepare(dict(task, **overrides), models)
    with pytest.raises(ValueError):
        dispatcher.prepare(task, {"models": []})


def test_dispatch_opt_in_and_d0(dispatcher, monkeypatch):
    preview, steps = dispatcher.prepare(CASES["git"], None)
    assert preview["max_sessions"] == 0
    monkeypatch.setattr(dispatcher, "consult", lambda *args: pytest.fail("D0 cannot call a model"))
    result, = dispatcher.execute(CASES["git"], steps, None)
    assert result["sessions"] == 0 and len(result["entries"]) == result["changes"]
    script = str(FLOW.with_name("dispatch.py"))
    preview = subprocess.run([sys.executable, script, "@git"], capture_output=True, text=True, check=True)
    assert json.loads(preview.stdout)["max_sessions"] == 0
    bad = subprocess.run([sys.executable, script, "@git", "--run", "invalid"], capture_output=True)
    assert bad.returncode == 2


def test_real_cli_shape_without_service(dispatcher, catalog, monkeypatch):
    models = json.loads(Path(catalog[1]).read_text())
    t = dict(CASES["copy"], independent=True)
    _, stages = dispatcher.prepare(t, models, review=True)
    runs = []

    def cli(args, **kwargs):
        assert args[0:2] == ["codex", "exec"] and "read-only" in args
        assert "--output-schema" in args and "--json" in args and "resume" not in args
        runs.append(kwargs["cwd"])
        assert kwargs["cwd"] != str(ROOT)
        reply = ({"status": "ok", "result": "draft"} if len(runs) == 1 else
                 {"observed": "draft", "verdict": "ok", "evidence": "AC1"})
        events = [{"type": "thread.started", "thread_id": str(len(runs))},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(reply)}},
                  {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}}]
        return subprocess.CompletedProcess(args, 0, "\n".join(map(json.dumps, events)))

    monkeypatch.setattr(dispatcher.subprocess, "run", cli)
    out = list(dispatcher.execute(t, stages, None))
    assert len(set(runs)) == 2 and out[-1]["result"] == "AC1"
