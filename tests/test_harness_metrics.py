"""Synthetic only. Never access account state or private Codex sessions in CI."""
import json
import subprocess
import sys
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / ".harness/measure.py"


def measure(tmp_path, rows, *args, ok=True):
    log = tmp_path / "synthetic.jsonl"
    log.write_text("".join(json.dumps(row) + "\n" for row in rows))
    p = subprocess.run([sys.executable, str(SCRIPT), str(log), *args], capture_output=True, text=True)
    assert p.returncode == (0 if ok else 2), p.stderr
    assert "PRIVATE" not in p.stdout + p.stderr
    return json.loads(p.stdout) if ok else None


def usage(n):
    return dict(input_tokens=n, output_tokens=2, cached_input_tokens=1, reasoning_output_tokens=1)


def token(first, second, out=2):
    return dict(type="event_msg", payload=dict(type="token_count", info=dict(
        total_token_usage=dict(usage(first), output_tokens=out, cached_input_tokens=out//2,
                               reasoning_output_tokens=out//2), last_token_usage=usage(second))))


META = dict(type="session_meta", payload={"id": "PRIVATE"})


def test_echo_and_redaction(tmp_path):
    rows = [META, token(5, 5), token(5, 5), token(13, 8, 4), dict(type="compacted"),
            dict(type="response_item", payload=dict(type="custom_tool_call", name="exec",
                                                    input="cat PRIVATE.md; cat PRIVATE.md"))]
    report = measure(tmp_path, rows)
    assert report["usage"]["total_tokens"] == 17 and report["increments_match"]
    assert report["echoes"] == report["compactions"] == report["repeat_mentions"] == 1
    assert report["request_input"] == {"first": 5, "last": 8, "peak": 8}
    mismatch = measure(tmp_path, [META, token(5, 8), token(13, 5, 4)])
    assert not mismatch["increments_match"] and mismatch["request_input"] is None


def test_mixed_streams(tmp_path):
    run = [{"type": "thread.started"}, {"type": "turn.completed", "usage": usage(5)}]
    assert measure(tmp_path, run)["usage"]["total_tokens"] == 7
    measure(tmp_path, run + run, ok=False)
    measure(tmp_path, [META, token(5, 5), META, token(13, 8, 4)], ok=False)
    measure(tmp_path, [META, token(5, 5), dict(type="event_msg",
            payload={"type": "task_complete", "duration_ms": -1})], ok=False)


def test_ledger(tmp_path):
    row = dict(id="1", session_id="PRIVATE", role="orchestrator", model="gpt-6-luna",
               level="D1", event="run", usage=usage(10))
    operation = dict(id="2", role="orchestrator", level="D0", model="none", event="operation")
    groups = measure(tmp_path, [row, operation], "--events")
    assert groups["orchestrator/none/D0"]["counts"] == {"operation": 1}
    assert groups["orchestrator/gpt-6-luna/D1"]["usage"]["input_tokens"] == 10
    measure(tmp_path, [row, dict(row, id="3")], "--events", ok=False)
    for bad in [dict(cached_input_tokens=20), dict(total_tokens=1), dict(reasoning_output_tokens=99)]:
        measure(tmp_path, [dict(row, usage=dict(usage(10), **bad))], "--events", ok=False)


def test_parent_metadata_and_diverging_counters(tmp_path):
    child = dict(type="session_meta", payload={"id": "child", "source": {"subagent": {
        "thread_spawn": {"parent_thread_id": "PRIVATE"}}}})
    record = {"type": "token_usage_record", "payload": {"usage": usage(5),
              "thread_token_usage": usage(5), "thread_id": "child", "response_id": "r1"}}
    rows = [child, META, token(5, 5), record]
    assert measure(tmp_path, rows)["records_match"]
    assert not measure(tmp_path, [*rows, token(13, 8, 4)])["records_match"]
    measure(tmp_path, rows + [record], ok=False)
