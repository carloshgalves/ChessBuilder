import sqlite3

import pytest
from fastapi.testclient import TestClient

from chessbuilder import db
from chessbuilder.main import app

SP = "America/Sao_Paulo"
DAY = "2026-12-01"
MIDNIGHT = '[UTCDate "2026.12.01"]\n[UTCTime "00:00:00"]'
CIVIL = '[Date "2026.12.01"]'


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    db.migrate()
    return TestClient(app)


def add(api, tags, name):
    tags = tags + "\n" if tags else ""
    pgn = (f'[White "{name}"]\n[Black "Aluno"]\n{tags}[Result "1-0"]\n\n'
           '1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 1-0')
    assert api.post("/api/import/pgn", json={"pgn":pgn,"username":"Aluno"}).is_success
    return pgn


def day_games(api, tz=SP, day=DAY):
    params = dict(start=day, end=day, tz=tz)
    games = api.get("/api/games", params=params).json()
    stats = api.get("/api/dashboard", params=params).json()
    timing = api.get("/api/time-management", params=params).json()
    assert len(games) == stats["total"] == timing["matched_games"]
    preview = api.post("/api/analysis/preview", json=params).json()
    assert {r["id"] for r in preview["sample"]} == {r["id"] for r in games}
    assert sum(r["games"] for r in stats["hours_utc"]) == sum(len(g["played_at"])>10 for g in games)
    return {r["white"] for r in games}


def test_midnight_and_partial_dates(api):
    originals = {}
    for name, tags in [
        ("Civil", CIVIL), ("Meia", MIDNIGHT), ("Parcial", '[Date "2026.12.??"]'),
        ("Ausente", ""), ("Inválida", '[Date "2026.02.30"]'),
        ("Antes", MIDNIGHT.replace("00:00:00", "02:59:59")),
        ("Início", MIDNIGHT.replace("00:00:00", "03:00:00")),
        ("Fim", '[UTCDate "2026.12.02"]\n[UTCTime "02:59:59"]'),
        ("Fora", '[UTCDate "2026.12.02"]\n[UTCTime "03:00:00"]'),
    ]:
        originals[name] = add(api, tags, name)
    for _ in range(2):
        db.migrate()
        assert day_games(api) == {"Civil","Início","Fim"}
        assert day_games(api, "UTC") == {"Civil","Meia","Antes","Início"}
        assert day_games(api, SP, "2026-11-30") == {"Meia","Antes"}
        assert day_games(api, "UTC", "2026-11-30") == set()
        for g in api.get("/api/games").json():
            path = f'/api/games/{g["id"]}'
            assert api.get(path + "/pgn").text == originals[g["white"]]
            assert api.get(path).json()["game"]["played_at"] == g["played_at"]
    assert api.get("/api/games", params={"tz":"../UTC"}).status_code == 422


def test_legacy_copy_and_rollback(api, tmp_path):
    add(api,CIVIL,"Civil")
    add(api,MIDNIGHT,"Meia")
    copy = tmp_path / "legacy.db"
    rollback = tmp_path / "rollback.db"
    # Reconstruct a v15 fixture in a separate file, never on the live database.
    with db.connect() as c, db.connect(copy) as dst:
        c.backup(dst)
    with db.connect(copy) as c:
        c.execute("ALTER TABLE games DROP COLUMN date_uncertain")
        c.execute("UPDATE games SET played_at='2026-12-01T00:00:00+00:00'")
        c.execute("PRAGMA user_version=15")
        before = [tuple(r) for r in c.execute("SELECT * FROM games ORDER BY id")]
    db.migrate(copy)
    db.migrate(copy)
    with db.connect(copy) as c, db.connect(rollback) as dst:
        assert [r[0] for r in c.execute("SELECT date_uncertain FROM games ORDER BY id")] == [1,0]
        c.backup(dst)
    with db.connect(rollback) as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("ALTER TABLE games DROP COLUMN date_uncertain")
        c.execute("PRAGMA user_version=15")
        assert [tuple(r) for r in c.execute("SELECT * FROM games ORDER BY id")] == before
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not c.execute("PRAGMA foreign_key_check").fetchall()


@pytest.mark.parametrize("resolution",["align","unlink"])
def test_failure_and_divergence(api,resolution):
    base = dict(name="Aberto H0",start_date="2027-02-01",end_date="2027-02-03")
    source = dict(base,player="Aluno")
    tid = api.post("/api/tournaments",json=source).json()["id"]
    tournament = f"/api/tournaments/{tid}"
    calendar = "/api/my-profile/calendar"
    entry = dict(base,notes="levar relógio",status="registered",tournament_id=tid)
    linked = api.post(calendar,json=entry).json()
    other = api.post(calendar,json=dict(base,status="interested")).json()
    for invalid in [dict(event_id=2),dict(tournament_id=123),dict(end_date="2027-01-31")]:
        assert api.post(calendar,json={**entry,**invalid}).status_code in (409,422)

    with db.connect() as c:
        c.execute("""CREATE TRIGGER interrupt BEFORE UPDATE ON competitive_calendar
                     BEGIN SELECT RAISE(ABORT,'interrupted'); END""")
    with pytest.raises(sqlite3.IntegrityError,match="interrupted"):
        api.put(tournament,json=dict(source,end_date="2027-02-04"))
    db.migrate()
    with db.connect() as c:
        assert c.execute("SELECT end_date FROM tournaments").fetchone()[0] == base["end_date"]
        assert dict(c.execute("SELECT * FROM competitive_calendar WHERE tournament_id=?", (tid,)).fetchone()) == linked
        c.execute("DROP TRIGGER interrupt")
        c.execute("UPDATE competitive_calendar SET end_date='2027-02-02' WHERE tournament_id=?", (tid,))
    revised = dict(source,end_date="2027-02-05")
    assert api.put(tournament,json=revised).status_code == 409
    path = calendar + "/" + str(linked["id"])
    assert api.put(path,json=entry).status_code == 409
    entry.update(resolve_dates=resolution,tournament_id=tid if resolution=="align" else None)
    assert api.put(path,json=entry).is_success
    assert api.put(tournament,json=revised).is_success
    db.migrate()
    rows = {row["id"]:row for row in api.get(calendar).json()}
    assert rows[other["id"]] == other
    assert rows[linked["id"]] == dict(linked,tournament_id=entry["tournament_id"],
                                      end_date="2027-02-05" if resolution=="align" else "2027-02-02")
