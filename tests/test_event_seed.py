import gzip,hashlib,json
import shutil
from pathlib import Path
from chessbuilder.db import migrate,connect,db_path
from chessbuilder import events,event_seed
from chessbuilder.importer import parse,store

PGN='[Event "Cup fixture"]\n[Round "1.1"]\n[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 1-0'

def test_install_snapshot_offline_preserves_personal_games(tmp_path,monkeypatch):
    seed=tmp_path/"source";seed.mkdir()
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(seed))
    migrate();events.ingest("WorldCup2023",PGN)
    with connect() as c:
        events.publish(c,"WorldCup2023",1,0)
    with connect() as c:c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    root=tmp_path/"bundle";root.mkdir()
    snap=root/"WorldCup2023.sqlite3.gz"
    with db_path().open("rb") as src,gzip.open(snap,"wb") as dst:shutil.copyfileobj(src,dst)
    (root/"WorldCup2023.json").write_text(json.dumps({"key":"WorldCup2023","sha256":hashlib.sha256(snap.read_bytes()).hexdigest(),"games":1,"rejected":0,"source_sha256":"fixture"}))
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path/"personal"))
    migrate()
    g,p=next(parse(PGN.replace('"A"','"Personal"')));store(g,p,"pgn","personal")
    def no_network(*args,**kwargs):raise AssertionError("No PGN fetching during installation")
    monkeypatch.setattr(events,"fetch_source",no_network)
    monkeypatch.setattr(events,"ingest",no_network)
    assert event_seed.install("WorldCup2023",root)
    assert not event_seed.install("WorldCup2023",root)
    with connect() as c:
        assert c.execute("SELECT white FROM games WHERE id=1").fetchone()[0]=="Personal"
        assert c.execute("SELECT COUNT(*) FROM games").fetchone()[0]==2
        assert c.execute("SELECT COUNT(*) FROM moves WHERE game_id=2").fetchone()[0]==3
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
    assert events.detail("WorldCup2023")["games"][0]["id"]==2

def test_missing_snapshot_never_fetches(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    def no_network(*args,**kwargs):raise AssertionError("Network forbidden")
    monkeypatch.setattr(events,"fetch_source",no_network)
    assert not event_seed.install("WorldCup2023",tmp_path/"missing")
    row=next(x for x in events.catalog() if x["key"]=="WorldCup2023")
    assert row["status"]=="missing_seed" and not row["available"]
