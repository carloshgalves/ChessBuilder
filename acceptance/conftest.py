"""Acceptance is opt-in. Keep each run outside the checkout, including failures."""

import json
from pathlib import Path
import subprocess
import tempfile
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]


def pytest_configure(config):
    config.results = Path(tempfile.mkdtemp(prefix="h2-accept-"))
    config.revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip()


def pytest_terminal_summary(terminalreporter):
    failed = sorted(r.nodeid for kind in ("failed", "error", "skipped", "xfailed", "xpassed")
                    for r in terminalreporter.stats.get(kind, []))
    (terminalreporter.config.results / "failed.json").write_text(json.dumps(failed))
    terminalreporter.write_line(f"H2: {terminalreporter.config.results}")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CHESSBUILDER_AUTO_HISTORY", "0")
    monkeypatch.setenv("CHESSBUILDER_AUTO_SYNC", "0")
    from chessbuilder import db

    db.migrate()
    yield
    with db.connect() as c:
        assert c.execute("pragma integrity_check").fetchone()[0] == "ok"
        assert not c.execute("pragma foreign_key_check").fetchall()


@pytest.fixture
def check(request):
    start = time.monotonic()

    def compare(key, expected, observed, **evidence):
        journey, criterion = key.split("/")
        record = dict(
            task=request.node.nodeid,
            revision=request.config.revision,
            journey=journey,
            criterion=criterion,
            expected=expected,
            observed=observed,
            evidence=evidence,
            elapsed_ms=round(1000 * (time.monotonic() - start)),
            result="pass" if expected == observed else "fail",
        )
        with (request.config.results / "results.jsonl").open("a") as f:
            print(json.dumps(record, ensure_ascii=False, default=str), file=f)
        assert observed == expected

    return compare
