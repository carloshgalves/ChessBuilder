"""Join private H2 evidence without copying browser or session payloads."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from measure import measure


def usage(file):
    with file.open() as stream:
        summary = measure(stream)
    tokens = summary["usage"]
    cached = tokens["cached_input_tokens"]
    summary["uncached_input"] = (
        tokens["input_tokens"] - cached if cached is not None else None
    )
    return summary


def collect(files):
    results = []
    for file in files:
        with file.open() as stream:
            for line in stream:
                row = json.loads(line)
                if row.get("kind") == "blocked":
                    raise ValueError("incomplete run")
                if row.get("kind") not in (None, "check"):
                    continue
                if row.get("result") not in ("pass", "fail") or not re.fullmatch(
                    "[0-9a-f]{40}", row["revision"]
                ):
                    raise ValueError("invalid result")
                record = {
                    k: row[k]
                    for k in (
                        "revision",
                        "task",
                        "journey",
                        "criterion",
                        "expected",
                        "observed",
                        "result",
                    )
                }
                record.update(
                    {
                        k: row[k]
                        for k in ("step", "epoch", "label", "ms", "elapsed_ms")
                        if k in row
                    }
                )
                results.append(record)
    if not results or len({r["revision"] for r in results}) != 1:
        raise ValueError("missing or mixed revisions")
    return dict(
        checks=results,
        counts=Counter(r["result"] for r in results),
        exercised=sorted(set(r["criterion"] for r in results)),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--main", type=Path)
    parser.add_argument("--delegated", type=Path, action="append", default=[])
    args = parser.parse_args()
    report = collect(args.files)
    report["main"] = usage(args.main) if args.main else None
    report["delegated"] = [usage(file) for file in args.delegated]
    print(json.dumps(report, ensure_ascii=False, indent=2))
