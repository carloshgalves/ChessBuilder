"""Local, opt-in aggregation. Never print prompts, file paths, tool arguments or IDs."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

from flow import ROLES, SOL, LUNA, ASTRA, TERRA

FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens",
          "reasoning_output_tokens", "total_tokens")
EVENTS = {"handoff", "finding", "rework", "intervention", "accepted", "regression", "operation"}
CAUSES = {"ambiguity", "failure", "risk", "capability", "budget"}
READ = re.compile(r"\b(?:cat|head|tail|sed\s+-n\s+\S+)\s+([\w./-]+\.(?:md|tsx?|py|json|css))\b")


def tokens(raw):
    out = {k: raw.get(k) for k in FIELDS}
    for v in out.values():
        if v is not None and (type(v) is not int or v < 0):
            raise ValueError
    expected = out["input_tokens"] + out["output_tokens"]
    if out["total_tokens"] is None:
        out["total_tokens"] = expected
    if (out["total_tokens"] != expected or (out["cached_input_tokens"] or 0) > out["input_tokens"]
            or (out["reasoning_output_tokens"] or 0) > out["output_tokens"]):
        raise ValueError
    return out


def add(target, values):
    for key, value in values.items():
        if key not in target:
            target[key] = value
        elif value is None or target[key] is None:
            target[key] = None
        else:
            target[key] += value


def measure(lines):
    """One complete thread prefix, or one independent codex exec --json stream."""
    total, records, increments, cli = {}, {}, {}, {}
    reads, counts, inputs, models = Counter(), Counter(), [], set()
    header = last_thread = None
    record_ok = increment_ok = True
    responses = set()
    parent = thread = None
    for index, line in enumerate(lines):
        event = json.loads(line)
        kind = event["type"]
        p = event.get("payload", {})
        if kind in {"thread.started", "session_meta"}:
            # Some spawned threads carry the parent metadata as the second row.
            if index == 1 and kind == "session_meta" and parent and p.get("id") == parent:
                continue
            if index or header:
                raise ValueError
            header = kind
            if kind == "session_meta":
                thread = p["id"]
                source = p.get("source")
                if isinstance(source, dict):
                    parent = source.get("subagent", {}).get("thread_spawn", {}).get("parent_thread_id")
        if kind == "token_usage_record":
            if p["thread_id"] != thread:
                raise ValueError
            response = p.get("response_id")
            if response and response in responses:
                raise ValueError
            responses.add(response)
            add(records, tokens(p["usage"]))
            last_thread = tokens(p["thread_token_usage"])
            record_ok &= records == last_thread
        if kind == "turn.completed":
            if header != "thread.started" or cli:
                raise ValueError
            value = tokens(event["usage"])
            add(cli, value)
            counts["turns"] += 1
            inputs.append(value["input_tokens"])
        if kind == "turn_context":
            models.add(p.get("model"))
        if kind == "compacted":
            counts["compactions"] += 1
        if kind == "item.completed" and event["item"]["type"] in {
                "command_execution", "mcp_tool_call", "web_search", "file_change"}:
            counts["tools"] += 1
        if kind == "response_item" and p.get("type") in {
                "function_call", "custom_tool_call", "web_search_call"}:
            counts["tools"] += 1
            if p.get("name") == "exec":
                reads.update(READ.findall(p.get("input") or p.get("arguments", "")))
        if kind != "event_msg":
            continue
        if p.get("type") == "task_complete" and p.get("duration_ms") is not None:
            if type(p["duration_ms"]) is not int or p["duration_ms"] < 0:
                raise ValueError
            counts["duration_ms"] += p["duration_ms"]
        if p.get("type") == "token_count" and (info := p.get("info")):
            current = tokens(info["total_token_usage"])
            if total == current:
                counts["echoes"] += 1
                continue
            if current["total_tokens"] < total.get("total_tokens", 0):
                raise ValueError
            total = current
            delta = tokens(info["last_token_usage"])
            add(increments, delta)
            increment_ok &= increments == total
            inputs.append(delta["input_tokens"])
    if (not (total or cli) or (cli and (total or records))
            or (total and header != "session_meta")):
        raise ValueError
    model = next(iter(models)) if len(models) == 1 else None
    return {
        "basis": "thread" if total else "exec-turns",
        "model": model if isinstance(model, str) and re.fullmatch(r"gpt-\d+(?:\.\d+)?-[a-z]+", model) else None,
        "usage": total or cli,
        "increments_match": increment_ok if total else None,
        "record_usage": records or None,
        "records_match": record_ok and records == total == last_thread if records else None,
        "echoes": counts["echoes"], "tools": counts["tools"],
        "duration_ms": counts.get("duration_ms"),
        "compactions": counts["compactions"] if total else None,
        "request_input": {"first": inputs[0], "peak": max(inputs), "last": inputs[-1]} if total and increment_ok else None,
        "read_mentions": reads.total() if total else None,
        "repeat_mentions": reads.total() - len(reads) if total else None,
    }


def summarize(lines):
    """Local event rows, one unit per row, with optional observed usage."""
    groups = {}
    seen, runs = set(), set()
    for line in lines:
        event = json.loads(line)
        name = event["event"]
        role, model, level = event["role"], event["model"], event["level"]
        allowed = {"id", "event", "role", "level", "model", "duration_ms"}
        if name == "run":
            allowed.update({"usage", "session_id"})
            if not isinstance(event["session_id"], str) or not event["session_id"].strip() or event["session_id"] in runs:
                raise ValueError
            runs.add(event["session_id"])
        if name == "escalation":
            allowed.add("cause")
        if not event.keys() <= allowed:
            raise ValueError
        if not (name in EVENTS | {"run", "escalation"} and role in ROLES and
                re.fullmatch(r"D[0-5]", level) and
                (model == "none" if level == "D0" else model in {SOL, LUNA, ASTRA, TERRA})):
            raise ValueError
        if not isinstance(event["id"], str) or not event["id"].strip() or event["id"] in seen:
            raise ValueError
        seen.add(event["id"])
        group = groups.setdefault(f"{role}/{model}/{level}", {"counts": Counter(), "usage": {}})
        if name == "escalation":
            if event["cause"] not in CAUSES:
                raise ValueError
            name += "/" + event["cause"]
        if name == "run":
            if level == "D0":
                raise ValueError
            add(group["usage"], tokens(event["usage"]))
        if name == "operation" and level != "D0":
            raise ValueError
        if "duration_ms" in event:
            ms = event["duration_ms"]
            if type(ms) is not int or ms < 0:
                raise ValueError
            group["duration_ms"] = group.get("duration_ms", 0) + ms
        group["counts"][name] += 1
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--events", action="store_true")
    options = parser.parse_args()
    try:
        with options.file.open(encoding="utf-8") as stream:
            print(json.dumps((summarize if options.events else measure)(stream), indent=2))
    except (OSError, TypeError, KeyError, AttributeError, ValueError):
        parser.error("unsupported, incomplete or invalid local input")
