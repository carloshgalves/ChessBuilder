"""Pure planning and bounded context selection. Never dispatches or executes task data."""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INDEX = json.loads((HERE / "index.json").read_text())
LUNA, SOL, ASTRA, TERRA = "gpt-6-luna", "gpt-6.2-sol", "gpt-6.3-astra", "gpt-6.1-terra"
BASE = {"git-status": 0, "tests": 0, "metrics": 0, "report": 0, "copy": 1,
        "ui": 2, "fix": 2, "proposal": 3, "feature": 3, "investigation": 3, "review": 3}
RISK = {"low": 0, "medium": 2, "high": 4, "critical": 5}
OWNERS = {"proposal": "analyst", "ui": "ux", "investigation": "architect", "review": "qa"}
ROLES = {"analyst", "architect", "developer", "orchestrator", "qa", "user", "ux"}
BLIND = {"qa", "user"}
TOOLS = {"git", "pytest", "playwright", "sqlite", "image", "stockfish", "web", "node"}
FLAGS = {"visual", "independent", "product_decision"}
LISTS = {"criteria", "instruments", "tools", "pending"}
REQUIRED = {"source", "revision", "id", "kind", "domain", "risk", "goal", "criteria"}
OPTIONAL = FLAGS | LISTS | {"difficulty", "failures", "ambiguity", "return_to"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(t):
    require(isinstance(t, dict) and REQUIRED <= t.keys() <= REQUIRED | OPTIONAL, "task fields")
    for key in t.keys() - FLAGS - LISTS - {"difficulty", "failures"}:
        require(isinstance(t[key], str) and t[key].strip(), key)
    for key in FLAGS & t.keys():
        require(type(t[key]) is bool, key)
    for key in LISTS & t.keys():
        require(isinstance(t[key], list) and all(isinstance(x, str) and x.strip() for x in t[key]), key)
    require(t["criteria"] and len(t["criteria"]) == len(set(t["criteria"])), "criteria")
    require(set(t.get("tools", [])) <= TOOLS, "tools")
    require(t["kind"] in BASE and t["risk"] in RISK and t["domain"] in INDEX, "classification")
    require(t.get("ambiguity", "none") in {"none", "simple", "complex"}, "ambiguity")
    for key in ("difficulty", "failures"):
        require(type(t.get(key, 0)) is int and t.get(key, 0) >= 0, key)
    require(t.get("difficulty", 0) <= 5, "difficulty")
    require(t.get("return_to", "developer") in ROLES - BLIND, "return_to")
    require("return_to" not in t or t.get("failures"), "return_to without finding")
    require(not t.get("failures") or BASE[t["kind"]] == 0 or "return_to" in t, "missing owner")
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", t["id"]), "task id")
    require(re.fullmatch(r"[0-9a-f]{40}", t.get("revision", "")), "revision")
    require(re.fullmatch(r"#[1-9][0-9]*|[A-Z]+-[0-9]+", t.get("source", "")), "source reference")
    for ref in t.get("instruments", []):
        require(re.fullmatch(r"(?:docs/h0|frontend/e2e|tests/fixtures)/[a-zA-Z0-9_.-]+", ref)
                and (ROOT / ref).resolve().is_relative_to(ROOT) and (ROOT / ref).is_file(),
                "instrument reference")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def select_model(actor, ambiguity, failures, level, visual, tools):
    model, effort = [(None, None), (LUNA, "low"), (LUNA, "medium"),
                     (SOL, "medium"), (ASTRA, "medium"), (ASTRA, "high")][level]
    if level == 2 and (visual or len(tools) > 1):
        model = SOL
    if actor == "orchestrator":
        model, effort = ((LUNA, "low") if ambiguity == "simple" and not failures else (SOL, "medium"))
    if actor in BLIND:
        if visual and actor == "user":
            model, effort = TERRA, "medium"
        elif level < 3:
            model, effort = SOL, "medium"
    return model, effort


def route(t, role=None, catalog=None, release=None):
    validate(t)
    k, risk, domain = t["kind"], t["risk"], t["domain"]
    failures = t.get("failures", 0)
    ambiguity = t.get("ambiguity", "none")
    tools = set(t.get("tools", []))
    visual = k == "ui" or t.get("visual", False) or "image" in tools
    mechanical = BASE[k] == 0
    factors = {"kind": BASE[k], "risk": RISK[risk], "declared": t.get("difficulty", 0)}
    if k in {"feature", "fix", "investigation"} and domain in {"identity", "engine"}:
        factors["integrity"] = 4
    if visual:
        factors["visual"] = 2
    if not mechanical and tools & {"sqlite", "stockfish"}:
        factors["data"] = 3
    if ambiguity == "complex":
        factors["ambiguity"] = 4
    level = 0 if mechanical else min(5, max(factors.values()) + failures)
    review = t.get("independent", False) or k == "review" or level >= 4 or visual
    require(not (mechanical and (review or "return_to" in t)), "separate D0 from review")
    owner = t.get("return_to", OWNERS.get(k, "developer"))
    steps = [owner]
    if not failures and k == "feature":
        steps = ["analyst"] + (["ux"] if visual else []) + (["architect"] if level >= 4 else []) + ["developer"]
    if k == "ui" and not failures:
        steps.append("developer")
    if mechanical:
        steps = []
    gates = ["criteria", "evidence"]
    if visual:
        gates.append("rendered-image")
    if "sqlite" in tools:
        gates.append("restart")
    if review:
        steps.append("qa")
        gates.append("fresh-qa")
    if visual or (review and k in {"feature", "proposal"}):
        steps.append("user")
        gates.append("fresh-user")
    if t.get("product_decision") or k == "proposal":
        gates.append("owner-decision")
    steps = list(dict.fromkeys(steps))
    if not mechanical and ambiguity != "none":
        steps = ["orchestrator"] + [s for s in steps if s != "orchestrator"]
    actor = role or (steps[0] if not mechanical else None)
    require(actor is None or actor in steps, "role outside workflow")
    require(not mechanical or actor is None, "D0 role")
    model, effort = select_model(actor, ambiguity, failures, level, visual, tools)
    # A checkpoint binds the next step to this exact input, never grants permissions.
    if not mechanical and "playwright" in tools:
        gates.append("browser")
    key = fingerprint([t, actor, model, effort, gates])
    reasons = []
    if ambiguity != "none" and actor != "orchestrator":
        reasons.append("classify-first")
    if (t.get("product_decision") or k == "proposal") and actor not in {"analyst", "orchestrator", "qa", "user"}:
        reasons.append("owner-decision")
    if (actor in BLIND or (actor and actor != steps[0]) or k == "git-status" or failures) and release != key:
        reasons.append("checkpoint-required")
    if t.get("pending"):
        reasons.append("dependencies")
    if failures >= 2:
        reasons.append("loop-stop")
    if mechanical and (risk != "low" or ambiguity != "none" or failures or t.get("difficulty")
                       or t.get("product_decision")):
        reasons.append("manual-check")
    if model and catalog is None:
        reasons.append("catalog-required")
    if model and catalog is not None:
        available = {m["slug"]: {x["effort"] for x in m["supported_reasoning_levels"]}
                     for m in catalog["models"] if m.get("visibility") == "list"}
        if effort not in available.get(model, set()):
            reasons.append("unsupported-model-or-effort")
    state = "blocked" if reasons else "classify" if actor == "orchestrator" else "planned"
    return dict(task=t["id"], checkpoint=key, level=f"D{level}", factors=factors, failures=failures,
                state=state, blockers=reasons, pending=t.get("pending", []), steps=steps,
                role=actor, model=model, effort=effort, gates=gates, tools=sorted(tools),
                catalog_checked_for=actor if model and catalog is not None else None)


def knowledge(ref):
    name, _, span = ref.partition("#")
    path = (ROOT / name).resolve()
    require(path.is_relative_to(ROOT) and path.is_file() and
            path.suffix in {".md", ".py", ".css", ".ts", ".tsx", ".yml", ".json", ".toml"},
            "knowledge path")
    content = path.read_text(encoding="utf-8")
    if not span:
        return content
    match = re.fullmatch(r"L([1-9][0-9]*)-L([1-9][0-9]*)", span)
    require(match, "invalid excerpt")
    start, end = map(int, match.groups())
    lines = content.splitlines(keepends=True)
    require(start <= end <= len(lines), "stale excerpt")
    return "".join(lines[start - 1:end])


def packet(t, plan, topics=()):
    role = plan["role"]
    require(role and plan["state"] != "blocked", "blocked or mechanical")
    require(not (role in BLIND and topics), "blind review")
    selected = ["AGENTS.md", f".harness/roles/{role}.md"]
    if role not in BLIND:
        selected.append(".harness/state.md")
        keys = ["workflow"] if role == "orchestrator" else [t["domain"]]
        if role == "analyst" and (t["kind"] == "proposal" or t["domain"] in {"coach", "retention", "curriculum"}):
            keys.extend(["pedagogy", "coach", "curriculum"])
        if role == "architect":
            keys.extend(["architecture", "runtime", "identity"])
            if t["domain"] == "competition":
                keys.append("calendar")
        if role == "ux":
            keys.append("design")
            if t["domain"] == "review":
                keys.append("replay")
        if role == "developer" and t["kind"] != "copy":
            keys.append("engineering")
            if t["domain"] == "review":
                keys.append("replay")
        for key in keys + list(topics):
            require(key in INDEX, "topic")
            selected.extend(INDEX[key])
    public = {"id", "goal", "criteria", "instruments", "revision", "source", "tools"}
    task = {key: value for key, value in t.items() if role not in BLIND or key in public}
    parts = {"task": json.dumps(task, ensure_ascii=False, sort_keys=True)}
    for name in dict.fromkeys(selected):
        parts[name] = knowledge(name)
    body = "\n".join(f"## {k}\n{v}" for k, v in parts.items())
    raw = body.encode()
    instruments = [hashlib.sha256((ROOT / ref).read_bytes()).hexdigest()
                   for ref in t.get("instruments", [])]
    digest = fingerprint([plan["checkpoint"], body, instruments])
    estimate = math.ceil(len(raw) / 3)
    require(estimate <= 12000, "context budget exceeded, narrow scope")
    return dict(role=role, sources=list(parts), sha256=digest,
                bytes=len(raw), estimated_tokens=estimate, body=body)


def read_task(name):
    if name.startswith("@"):
        return json.loads((HERE / "examples.json").read_text())[name[1:]]
    return json.load(sys.stdin) if name == "-" else json.loads(Path(name).read_text())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", help="JSON file, - for stdin, or @example")
    parser.add_argument("--models", type=Path, help="codex debug models JSON")
    parser.add_argument("--role", choices=sorted(ROLES))
    parser.add_argument("--topic", action="append", default=[])
    parser.add_argument("--pack", action="store_true")
    parser.add_argument("--release", help="operator checkpoint, outside task data")
    parser.add_argument("--expect", help="previous packet SHA-256")
    args = parser.parse_args()
    try:
        t = read_task(args.task)
        catalog = json.loads(args.models.read_text()) if args.models else None
        require(args.release is None or re.fullmatch("[a-f0-9]{64}", args.release), "checkpoint")
        require(args.expect is None or re.fullmatch("[a-f0-9]{64}", args.expect), "expected digest")
        plan = route(t, args.role, catalog, args.release)
        require(args.release is None or args.release == plan["checkpoint"], "stale checkpoint")
        result = packet(t, plan, args.topic) if args.pack or args.expect else plan
        require(not args.expect or args.expect == result["sha256"], "stale packet")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc) if type(exc) is ValueError else "invalid input")


if __name__ == "__main__":
    main()
