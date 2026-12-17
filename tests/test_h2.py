"""Regression checks for the harness only. Never starts Codex or a product server."""

import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".harness"))
from evidence import collect, usage
from interactive import GOALS
from flow import packet, route


def test_first_failure_preserved_and_no_mixed_revisions(tmp_path):
    path = tmp_path / "checks"
    event = dict(
        task="H2",
        journey="E2",
        criterion="B1",
        revision="a" * 40,
        expected=1,
        observed=0,
        result="fail",
    )
    with path.open("w") as f:
        print(json.dumps(event), file=f)
        print(json.dumps(dict(event, observed=1, result="pass")), file=f)
    result = collect([path])
    assert result["counts"] == {"fail": 1, "pass": 1}
    assert result["exercised"] == ["B1"]
    with path.open("a") as f:
        print(json.dumps(dict(event, revision="b" * 40)), file=f)
    with pytest.raises(ValueError):
        collect([path])


def test_cache_split_and_reasoning_subset(tmp_path):
    path = tmp_path / "usage"
    with path.open("w") as f:
        print(json.dumps(dict(type="thread.started")), file=f)
        print(
            json.dumps(
                dict(
                    type="turn.completed",
                    usage=dict(
                        input_tokens=30,
                        cached_input_tokens=20,
                        output_tokens=7,
                        reasoning_output_tokens=3,
                    ),
                )
            ),
            file=f,
        )
    summary = usage(path)
    assert summary["uncached_input"] == 10
    assert summary["usage"]["total_tokens"] == 37


@pytest.mark.parametrize("actor", ["qa", "user"])
def test_no_solution_or_owner_documents_in_brief(actor):
    task = dict(
        id="H2",
        source="H-2",
        kind="ui",
        domain="review",
        risk="medium",
        revision="a" * 40,
        criteria=["A4", "R1"],
        goal=GOALS[actor],
        tools=["playwright"],
    )
    plan = route(task, actor)
    assert "checkpoint-required" in plan["blockers"]
    data = packet(task, {**plan, "state": "preview"})
    assert set(data["sources"]) == {"task", "AGENTS.md", f".harness/roles/{actor}.md"}
    for leaked in ("Qh5", "Nf6", "Qxf7", "g6", "404", "30/11", "auditoria-h0"):
        assert leaked not in data["body"]


def test_h3_rejects_partial_or_duplicated_run_and_regression():
    import gate

    rows = []
    for line in (gate.ROOT / "acceptance/h2.tsv").read_text().splitlines():
        status, scenario = line.split("\t")
        criterion, task, *web = scenario.split(" | ")
        row = dict(criterion=criterion, task=task, result=status)
        if web:
            row.update(epoch=int(web[0]), label=web[1])
        rows.append(row)
    assert len(gate.compare(rows, {r["criterion"] for r in rows})) == 23
    assert not gate.compare(rows, set())
    with pytest.raises(ValueError):
        gate.compare(rows[:-1])
    with pytest.raises(ValueError):
        gate.compare(rows[:-1] + [rows[0]])
    next(r for r in rows if r["result"] == "pass")["result"] = "fail"
    assert len(gate.compare(rows, set())) == 1


def test_h3_rejects_stale_build(tmp_path, monkeypatch):
    import gate

    monkeypatch.setattr(gate, "DIST", tmp_path)
    monkeypatch.setattr(gate, "STAMP", tmp_path / ".revision.json")
    monkeypatch.setattr(gate, "revision", lambda: "a" * 40)
    (tmp_path / "index.html").write_text("build")
    gate.STAMP.write_text(json.dumps(["a" * 40, gate.artifacts()]))
    assert gate.verify() == "a" * 40
    (tmp_path / "index.html").write_text("other")
    with pytest.raises(ValueError):
        gate.verify()
    gate.STAMP.write_text(json.dumps(["b" * 40, gate.artifacts()]))
    with pytest.raises(ValueError):
        gate.verify()
