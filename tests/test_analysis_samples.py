import json

import pytest
from fastapi.testclient import TestClient

from chessbuilder import db, event_seed, events, importer, review
from chessbuilder.main import app

KEY = "Candidates1950"
URL = "/api/events/" + KEY


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    db.migrate()
    return TestClient(app)


def personal_job():
    game, raw = next(importer.parse('[White "Aluno"]\n[Black "B"]\n\n1. e4 e5 2. Nf3 *'))
    importer.store(game, raw)
    with db.connect() as c:
        job = c.execute("INSERT INTO jobs(game_id,settings,status,next_ply) VALUES(1,'{}','done',4)").lastrowid
        for ply, uci in [(1,"e2e4"), (2,"e7e5")]:
            best = dict(cp=0, pv=[uci], wdl=[6,2,2])
            played = dict(cp=0, pv=[uci], wdl=[3,2,5]) if ply==1 else dict(mate=-1, pv=[uci])
            payload = dict(perspective="white" if ply==1 else "black", best=best,
                           played=played, alternatives=[best])
            c.execute("INSERT INTO move_analysis VALUES(?,?,?)", (job,ply,json.dumps(payload)))
    return job


def test_partial_samples_and_saved_job(client):
    job=personal_job()
    url=f"/api/games/1?job_id={job}"
    report=client.get(url).json()
    assert report["metric_version"]=="win-loss-mean-v2"
    white,black=report["metrics"]["white"],report["metrics"]["black"]
    assert (white["accuracy"],white["accuracy_n"],white["total"])==(100,1,2)
    assert (white["expected_score_loss"],white["expected_score_loss_n"])==(0.3,1)
    assert (black["expected_score_loss"],black["expected_score_loss_n"])==(None,0)
    assert (black["analysed"],black["acpl"],black["acpl_n"])==(1,None,0)
    assert report["moves"][1]["analysis"]["played"]["mate"]==-1
    db.migrate()
    assert client.get(url).json()["metrics"]==report["metrics"]
    with db.connect() as c:
        c.execute("DELETE FROM move_analysis WHERE job_id=? AND ply=1",(job,))
    partial=client.get(url).json()["metrics"]
    assert partial["black"]==black
    assert (partial["white"]["total"],partial["white"]["analysed"])==(2,0)


@pytest.mark.parametrize("wdl", [[0,0,0], [1,-1,1], [1,1], "bad", None])
def test_bad_wdl_does_not_remove_cp(wdl):
    a=dict(perspective="black",best=dict(cp=10,wdl=wdl),played=dict(cp=-10,wdl=[1,0,1]))
    s=review.summarize([a])["black"]
    assert (s["acpl"],s["acpl_n"],s["expected_score_loss_n"])==(20,1,0)


def snapshot(c):
    return {table:list(map(tuple,c.execute("SELECT * FROM "+table+" ORDER BY rowid")))
            for table in ("historical_corpora","historical_entries","games","moves","jobs","move_analysis")}


def test_warm_legacy_publication_and_rollback(client,tmp_path):
    personal_job()
    assert event_seed.install(KEY)
    with db.connect() as c:
        before=snapshot(c)
        legacy=events.summarize(events.entry(KEY),events.get_rows(c,KEY))
        assert legacy["players"][0]["points"]==19.5
        c.execute("UPDATE event_statistics SET payload=? WHERE event_key=?",(json.dumps(legacy),KEY))
    backup=tmp_path/"pre.sqlite3"
    with db.connect() as c, db.connect(backup) as saved:
        c.backup(saved)
    assert client.get(URL).json()["players"][0]["points"]==12
    assert not event_seed.install(KEY)
    db.migrate()
    with db.connect() as c:
        cached=json.loads(c.execute("SELECT payload FROM event_statistics WHERE event_key=?",(KEY,)).fetchone()[0])
        assert cached["players"][0]["points"]==12
        c.execute("REINDEX")
        events.publish(c,KEY,104,0)
    main,playoff,inventory=[client.get(URL+"?phase="+pid).json() for pid in ("main","playoff","inventory")]
    assert inventory["players"]==[]
    assert [p["games"] for p in inventory["phases"]]==[90,14]
    ids=[set(p["game_ids"]) for p in inventory["phases"]]
    assert not ids[0]&ids[1] and len(ids[0]|ids[1])==104
    for i,(report,points,n) in enumerate([(main,[12,12],18),(playoff,[7.5,6.5],14)]):
        assert {g["id"] for g in report["games"]}==ids[i]
        assert [(p["points"],p["games"]) for p in report["players"][:2]]==[(x,n) for x in points]
    assert client.get(URL+"?phase=other").status_code==404
    with db.connect() as c, db.connect(backup) as saved:
        assert snapshot(c)==before
        saved.backup(c)
        assert snapshot(c)==before
        assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
        assert json.loads(c.execute("SELECT payload FROM event_statistics").fetchone()[0])==legacy


def test_shared_site_unknown_duplicate_and_other_edition(client,monkeypatch):
    def game(event,rd,moves,result="1-0"):
        return (f'[Event "{event}"]\n[Site "Shared"]\n[Date "1950.??.??"]\n[Round "{rd}"]\n'
                f'[White "A"]\n[Black "B"]\n[Result "{result}"]\n\n1. {moves} {result}\n\n')
    first=game("Candidats Tournament",10,"e4 e5")
    sample=(first+first+game("Candidats Tournament",2,"d4 d5","*")
            +game("Candidats Playoff 1pl",10,"c4 c5","0-1")+game("?",2,"Nf3 Nf6"))
    assert events.ingest(KEY,sample)==(5,0)
    monkeypatch.setitem(events.CATALOG,"parallel",dict(events.entry(KEY),key="parallel"))
    assert events.ingest("parallel",first)==(1,0)
    with db.connect() as c:
        events.publish(c,KEY,5,0)
        events.publish(c,"parallel",1,0)
    main=client.get(URL).json()
    assert [g["round_label"] for g in main["games"]]==["2","10"]
    assert [(p["name"],p["games"],p["points"]) for p in main["players"]]==[("A",1,1),("B",1,0)]
    assert client.get(URL+"?phase=playoff").json()["players"][0]["name"]=="B"
    pending=client.get(URL+"?phase=pending").json()
    assert len(pending["games"])==1 and not pending["players"]
    assert len(client.get("/api/events/parallel").json()["games"])==1


def test_manual_import_stays_pending_in_published_phase_inventory(client):
    assert event_seed.install(KEY)
    before = client.get(URL).json()
    pgn = ('[Event "Sem prova"]\n[Site "Budapest"]\n[Date "1950.??.??"]\n'
           '[Round "10"]\n[White "A"]\n[Black "B"]\n[Result "*"]\n\n1. e4 e5 *\n\n')
    body = {"edition": KEY, "provenance": before["event"]["url"], "pgn": pgn + pgn}
    result = client.post("/api/historical/import", json=body).json()
    assert (result["added"], result["duplicates"]) == (1, 1)
    inventory = client.get(URL, params={"phase": "inventory"})
    assert inventory.status_code == 200, inventory.text
    assert len(inventory.json()["games"]) == 105
    pending = client.get(URL, params={"phase": "pending"}).json()
    assert [(g["white"], g["black"], g["result"]) for g in pending["games"]] == [("A", "B", "*")]
    assert pending["players"] == pending["matches"] == []

    # A copied phase label and a completed result do not prove source membership.
    copied = pgn.replace("Sem prova", "Candidats Tournament").replace('"10"', '"2"').replace("*", "1-0")
    assert client.post("/api/historical/import", json={**body, "pgn": copied}).json()["added"] == 1
    assert client.post("/api/historical/import", json={**body, "edition": "Other1950"}).json()["added"] == 1
    assert not event_seed.install(KEY)
    with db.connect() as conn:
        # An installation on the previous version could have republished the full count.
        conn.execute("UPDATE event_publications SET game_count=106 WHERE event_key=?", (KEY,))
        conn.execute("UPDATE event_statistics SET game_count=106 WHERE event_key=?", (KEY,))
    assert event_seed.install(KEY)
    inventory = client.get(URL, params={"phase": "inventory"}).json()
    assert len(inventory["games"]) == 106
    assert inventory["publication"] == before["publication"]
    assert {p["id"]: p["games"] for p in inventory["phases"]} == {"main": 90, "playoff": 14, "pending": 2}
    assert inventory["players"] == inventory["teams"] == inventory["matches"] == []
    pending = client.get(URL, params={"phase": "pending"}).json()
    assert [(g["round_label"], g["result"]) for g in pending["games"]] == [("2", "1-0"), ("10", "*")]
    assert client.get(URL).json()["players"] == before["players"]
    assert len(client.get(URL, params={"phase": "playoff"}).json()["games"]) == 14
    with db.connect() as conn:
        conn.execute("DELETE FROM event_records WHERE event_key=? AND game_id=?", (KEY, before["games"][0]["id"]))
    assert client.get(URL).status_code == 409


def test_seed_phase_tags_take_precedence_over_prior_manual_duplicate(client, tmp_path, monkeypatch):
    with monkeypatch.context() as alternate:
        alternate.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path / "source"))
        db.migrate()
        assert event_seed.install(KEY)
        with db.connect() as conn:
            game = conn.execute("""SELECT g.pgn, h.round FROM historical_entries h JOIN games g ON g.id=h.game_id
                WHERE h.event='Candidats Tournament' ORDER BY g.id LIMIT 1""").fetchone()
    manual = game["pgn"].replace("Candidats Tournament", "Candidats Playoff 1pl")
    body = {"edition": KEY, "provenance": events.CATALOG[KEY]["url"], "pgn": manual}
    assert client.post("/api/historical/import", json=body).json()["added"] == 1
    assert event_seed.install(KEY)
    main = client.get(URL).json()
    assert len(main["games"]) == 90
    assert len(client.get(URL, params={"phase": "playoff"}).json()["games"]) == 14
    assert next(g for g in main["games"] if g["id"] == 1)["round_label"] == game["round"]
    with db.connect() as conn:
        assert conn.execute("SELECT pgn FROM games WHERE id=1").fetchone()[0] == manual.strip()
