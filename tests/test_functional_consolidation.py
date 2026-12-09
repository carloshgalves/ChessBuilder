import json
from datetime import date
import chess
import pytest
from chessbuilder.db import connect,migrate
from chessbuilder.importer import parse,store
from chessbuilder.explorer import explore,events
from chessbuilder.opening_catalog import FAMILIES,family
from chessbuilder.homologate import audit

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()

def insert(pgn,source="pgn",username="A"):
    g,p=next(parse(pgn))
    store(g,p,source=source,username=username)

def test_exact_position_transposition_and_repetitions(local):
    insert('[White "A"]\n[Black "B"]\n[Result "1-0"]\n\n1. Nf3 Nf6 2. Ng1 Ng8 3. e4 e5 1-0')
    insert('[White "A"]\n[Black "C"]\n[Result "0-1"]\n\n1. e4 e5 2. Nf3 Nc6 0-1')
    insert('[White "D"]\n[Black "E"]\n[Result "1/2-1/2"]\n\n1. e4 c5 1/2-1/2',source="historical",username=None)
    root=explore(chess.STARTING_FEN,limit=50,offset=0)
    assert root["total"]==2
    assert {x["uci"]:x["n"] for x in root["continuations"]}=={"g1f3":1,"e2e4":1}
    b=chess.Board();b.push_san("e4")
    d=explore(b.fen(),limit=50,offset=0)
    assert d["total"]==2 and d["continuations"][0]["n"]==2
    assert explore(b.fen(),scope="historical",limit=50,offset=0)["total"]==1
    b.castling_rights=0
    assert explore(b.fen(),limit=50,offset=0)["total"]==0

def test_historical_events_group_year_and_round(local):
    for i,(yr,rnd) in enumerate([(1971,"10"),(1971,"2"),(1972,"1")]):
        insert(f'[White "A"]\n[Black "B{i}"]\n[Date "{yr}.01.01"]\n[Result "*"]\n\n1. e4 *',source="historical",username=None)
    with connect() as c:
        c.execute("INSERT INTO historical_corpora(id,edition,provenance) VALUES(1,'Champion:A','test')")
        for i,rnd in enumerate(("10","2","1"),1):c.execute("INSERT INTO historical_entries VALUES(1,?,'Candidates',?)",(i,rnd))
    grouped=events(corpus_id=1,limit=100,offset=0)
    assert [(x["year"],x["games"]) for x in grouped["events"]]==[("1972",1),("1971",2)]
    selected=events(corpus_id=1,event="Torneio de Candidatos",year="1971",limit=100,offset=0)
    assert [x["round"] for x in selected["games"]]==["2","10"]

def test_catalog_all_families_are_legal():
    assert len(FAMILIES)==22
    assert 'four-knights' in FAMILIES
    for key in FAMILIES:
        data=family(key)
        assert data["lines"]
        for line in data["lines"]:
            b=chess.Board()
            for u in line["path"]:b.push_uci(u)

def test_homologation_copy_leaves_original_unchanged(local):
    insert('[White "A"]\n[Black "B"]\n[Result "*"]\n\n1. a3 *')
    a={"perspective":"white","settings":{"level":"deep"},"best":{"cp":200,"mate":None,"depth":15,"pv":["e2e4","e7e5"]},"played":{"cp":-100,"mate":None,"depth":15,"pv":["a2a3","e7e5"]},"alternatives":[]}
    with connect() as c:
        c.execute("INSERT INTO jobs(game_id,settings,status,next_ply) VALUES(1,'{}','done',2)")
        c.execute("INSERT INTO move_analysis VALUES(1,1,?)",(json.dumps(a),))
    report=audit(batch=1)
    assert report["integrity_ok"] and report["positive_generation_observed"]
    assert report["first_pass"]["added"]==1 and report["second_pass"]["added"]==0
    with connect() as c:assert c.execute("SELECT COUNT(*) FROM training_items").fetchone()[0]==0
