import json

from chessbuilder.dashboard import dashboard
from chessbuilder.db import connect,migrate
from chessbuilder.importer import parse,store

MOVES = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7"

def game(result,date,rating,opponent,moves=MOVES + " 6. Re1"):
    return f'[White "Alice"]\n[Black "Bob"]\n[WhiteElo "{rating}"]\n[BlackElo "{opponent}"]\n[Date "{date}"]\n[Result "{result}"]\n[TimeControl "900+10"]\n\n{moves} {result}\n'

def test_history(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    for r,d,a,b in [("1-0","2024.01.01",1700,1850),("0-1","2024.02.01",1750,1600)]:
        g,p=next(parse(game(r,d,a,b)));store(g,p,username="Alice")
    s=dashboard(speed="rapid")
    assert s["total"]==2 and s["outcomes"]=={"win":1,"loss":1,"draw":0}
    assert s["ratings"][0]["delta"]==50 and s["gaps"][0]["days"]==31
    assert s["accuracy"]["all"] is None
    assert s["best_win"]["rating"]==1850
    assert dashboard(speed="blitz")["total"]==0
    assert dashboard(start="2024-02-01",end="2024-02-29")["previous"]["total"]==0

def test_unowned_games_and_zero_loss(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    g,p=next(parse(game("1-0","2024.01.01",1700,1800)));store(g,p,username="Alice")
    g,p=next(parse(game("0-1","2024.02.01",1800,1900)));store(g,p)
    with connect() as c:
        c.execute("INSERT INTO jobs(game_id,settings,status,next_ply) VALUES(1,'{}','done',3)")
        score={"cp":50,"mate":None,"pv":["e2e4"]}
        a={"perspective":"white","best":score,"played":score,"alternatives":[score]}
        c.execute("INSERT INTO move_analysis VALUES(1,1,?)",(json.dumps(a),))
    s=dashboard()
    assert s["total"]==2 and s["personal_games"]==1 and s["completed_personal_games"]==1
    assert not s["gaps"] and sum(x["games"] for x in s["months"])==1
    assert s["accuracy"]["all"]==100 and s["worst_move"] is None

def test_historical_games_excluded_from_default_dashboard(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    g,p=next(parse(game("1-0","2024.01.01",1700,1800)));store(g,p,username="Alice")
    store(g,p,"historical","champion-fixture")
    assert dashboard()["total"]==1
    assert dashboard(source="historical")["total"]==1

def test_overview_filters_short_games_before_aggregating(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    for day, moves, opponent in [
        ("2024.02.03", "1. e4 e5", 2100),
        ("2024.02.04", MOVES, 2000),
        ("2024.02.05", MOVES + " 6. Re1", 1800),
        ("2024.01.31", MOVES, 2200),
    ]:
        g,p=next(parse(game("1-0",day,1700,opponent,moves)));store(g,p,username="Alice")
    best={"cp":200,"mate":None,"pv":["e2e4"]}
    with connect() as c:
        for game_id, cp in [(1, 200), (3, 0)]:
            job_id=c.execute("INSERT INTO jobs(game_id,settings,status) VALUES(?,'{}','done')",(game_id,)).lastrowid
            moves=c.execute("SELECT ply,uci FROM moves WHERE game_id=? AND ply%2=1",(game_id,)).fetchall()
            for ply, uci in moves:
                played={"cp":cp,"mate":None,"pv":[uci]}
                score=json.dumps({"perspective":"white","best":best,"played":played,"alternatives":[best]})
                c.execute("INSERT INTO move_analysis VALUES(?,?,?)",(job_id,ply,score))
    report=dashboard(start="2024-02-01",end="2024-02-07")
    assert report["total"]==report["personal_games"]==report["outcomes"]["win"]==1
    assert report["previous"]["total"]==0
    assert report["best_win"]["game_id"]==report["best_game"]["game_id"]==3
    assert report["analysed_plies"]==6 and report["accuracy"]["all"]<100
    assert [point["game_id"] for point in report["ratings"][0]["points"]]==[3]
    with connect() as c:
        assert c.execute("SELECT COUNT(*) FROM games").fetchone()[0]==4
