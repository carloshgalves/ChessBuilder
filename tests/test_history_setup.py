import threading
from chessbuilder.db import migrate,connect
from chessbuilder.historical import Corpus,import_corpus,games,catalog
from chessbuilder.history_setup import provision,status
PGN='[White "Fischer"]\n[Black "Spassky"]\n[Result "*"]\n\n1. e4 e5 *'
def test_collections_separate_and_shared_game(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    a=import_corpus(Corpus(edition="Champion:Fischer",provenance="https://www.pgnmentor.com/players/Fischer.zip",pgn=PGN))
    b=import_corpus(Corpus(edition="WorldChamp1972",provenance="https://www.pgnmentor.com/events/WorldChamp1972.pgn",pgn=PGN))
    assert a["corpus_id"]!=b["corpus_id"]
    assert games(kind="champions",limit=50,offset=0)[0]["id"]==games(kind="championships",limit=50,offset=0)[0]["id"]
    assert games(kind="championships",corpus_id=a["corpus_id"],limit=50,offset=0)==[]
    assert games(kind="other",limit=50,offset=0)==[]
    assert {x["kind"] for x in catalog()["corpora"]}=={"champions","championships"}

def test_registered_competitions_are_separate_from_other_collections(tmp_path,monkeypatch):
    from chessbuilder.events import CATALOG

    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    edition="WorldCup2023"
    official=import_corpus(Corpus(edition=edition,provenance=CATALOG[edition]["url"],pgn=PGN))
    custom=import_corpus(Corpus(edition=edition,provenance="Arquivo pessoal",pgn=PGN))
    rows={row["id"]:row for row in catalog()["corpora"]}
    assert rows[official["corpus_id"]]["kind"]=="competition"
    assert rows[custom["corpus_id"]]["kind"]=="other"
    assert games(kind="other",corpus_id=official["corpus_id"],limit=50,offset=0)==[]
    assert games(kind="other",corpus_id=custom["corpus_id"],limit=50,offset=0)
    assert games(kind="competition",corpus_id=official["corpus_id"],limit=50,offset=0)

def test_provision_checkpoints(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    calls=[]
    def fake(slug,stop):
        calls.append(slug);return {"added":1,"duplicates":0,"errors":[]}
    monkeypatch.setattr("chessbuilder.history_setup.fetch_champion",fake)
    collections=(("champions","Fischer"),)
    provision(threading.Event(),collections);provision(threading.Event(),collections)
    assert calls==["Fischer"]
    assert next(x for x in status()["collections"] if x["slug"]=="Fischer")["status"]=="ready"
    with connect() as c:assert c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]==0
def test_interrupted_import_does_not_mark_ready(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    stop=threading.Event()
    def interrupted(slug,event):
        event.set();return {"added":2,"duplicates":0,"errors":[],"interrupted":True}
    monkeypatch.setattr("chessbuilder.history_setup.fetch_champion",interrupted)
    provision(stop,(("champions","Fischer"),))
    assert next(x for x in status()["collections"] if x["slug"]=="Fischer")["status"]=="pending"

def test_collection_positions_are_scoped(tmp_path,monkeypatch):
    from chessbuilder.historical import Curate,curate,positions
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    a=import_corpus(Corpus(edition="Champion:Fischer",provenance="https://www.pgnmentor.com/players/Fischer.zip",pgn=PGN))
    b=import_corpus(Corpus(edition="WorldChamp1972",provenance="https://www.pgnmentor.com/events/WorldChamp1972.pgn",pgn=PGN.replace("e4 e5","d4 d5")))
    gid=games(corpus_id=a["corpus_id"],limit=50,offset=0)[0]["id"]
    curate(Curate(game_id=gid,ply=1))
    assert len(positions(kind="champions",corpus_id=a["corpus_id"]))==1
    assert positions(kind="championships",corpus_id=b["corpus_id"])==[]
