import chess
from chessbuilder import training, dashboard
from chessbuilder.db import connect,migrate
from chessbuilder.historical_metadata import event_metadata
from chessbuilder.explorer import categories
from chessbuilder.importer import parse,store

def setup(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()

def test_retry_preserves_position_and_first_attempt_failure(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    with connect() as c:
        training.insert_item(c,"lichess",None,None,None,chess.Board(),"calculation",["fork"],[["e2e4","e7e5","g1f3"]],{},None,"retry")
    a=training.start_attempt(1)
    wrong=training.answer(a["id"],training.Answer(uci="d2d4",expected_ply=0,retry=True))
    assert wrong["status"]=="active" and wrong["fen"]==a["fen"] and wrong["answers"]==[]
    assert wrong["mistakes"][0]["san"]=="d4"
    hint=training.hint(a["id"])
    assert hint["from"]=="e2"
    right=training.answer(a["id"],training.Answer(uci="e2e4",expected_ply=0,retry=True))
    assert right["answers"]==["e2e4","e7e5"]
    done=training.answer(a["id"],training.Answer(uci="g1f3",expected_ply=2,retry=True))
    assert done["status"]=="passed" and done["correct"]==0
    assert done["solution_san"]==[["e4","e5","Nf3"]]
    assert training.performance(days=30)["incorrect"]==1

def test_matches_count_events_not_games(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    for i in range(3):
        event="World Championship Match" if i<2 else "Interzonal Tournament"
        raw=f'[Event "{event}"]\n[Date "1972.07.{11+i:02}"]\n[Site "Reykjavik"]\n[Round "{i+1}"]\n[White "Fischer"]\n[Black "Spassky"]\n[Result "*"]\n\n1. e4 e5 *'
        g,p=next(parse(raw));store(g,p,source="historical")
    with connect() as c:
        c.execute("INSERT INTO historical_corpora(id,edition,provenance) VALUES(1,'Champion:Fischer','test')")
        for i in range(1,4):
            c.execute("INSERT INTO historical_entries VALUES(1,?,?,?)",(i,"World Championship Match" if i<3 else "Interzonal Tournament",str(i)))
    assert categories(1)["matches"]==1
    assert not event_metadata("Interzonal Tournament",'[Date "1972.??.??"]\n\n*',"Fischer","Spassky")["is_match"]

def test_dashboard_snapshot_changes_only_on_data_write(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    first=dashboard.dashboard()
    assert dashboard.dashboard() is first
    g,p=next(parse('[White "A"]\n[Black "B"]\n[Date "2026.11.20"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 *'))
    store(g,p,username="A")
    after=dashboard.dashboard()
    assert after["revision"]>first["revision"] and after["total"]==1
