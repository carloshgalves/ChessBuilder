import json
import httpx
from chessbuilder.db import connect,migrate
from chessbuilder.importer import account_id,parse,store,import_pgn,PGNRequest
from chessbuilder.daily_cleanup import purge_daily
from chessbuilder.auto_sync import initialize,sync_once,status

PGN='[White "Alice"]\n[Black "Bob"]\n[Result "1-0"]\n[TimeControl "600+0"]\n\n1. e4 e5 1-0'

def setup(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()

def test_auto_sync_only_finished_non_daily_and_no_duplicates(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch);purge_daily();initialize()
    a=account_id("lichess","Alice")
    items=[{"id":"rapid1","pgn":PGN,"variant":"standard","speed":"rapid","status":"mate","createdAt":1700000000000},
           {"id":"daily1","pgn":PGN,"variant":"standard","speed":"correspondence","status":"mate","createdAt":1700000000001},
           {"id":"ongoing","pgn":PGN,"variant":"standard","speed":"rapid","status":"started","createdAt":1700000000002}]
    def handle(req):
        assert req.url.params["finished"]=="true" and req.url.params["ongoing"]=="false"
        return httpx.Response(200,text="\n".join(json.dumps(x) for x in items))
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert sync_once(a,client)
        assert status()["total_added"]==1
        assert sync_once(a,client)
        assert status()["total_added"]==1
    with connect() as c:
        assert [r[0] for r in c.execute("SELECT external_id FROM games")]==["rapid1"]

def test_chesscom_excludes_daily_and_pgn_excludes_correspondence(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch);purge_daily();initialize()
    a=account_id("chess.com","Alice")
    archive="https://api.chess.com/pub/player/alice/games/2024/01"
    def handle(req):
        if req.url.path.endswith("archives"):return httpx.Response(200,json={"archives":[archive]})
        return httpx.Response(200,json={"games":[{"url":"rapid","pgn":PGN,"time_class":"rapid"},{"url":"daily","pgn":PGN,"time_class":"daily"}]})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        assert sync_once(a,client)
    assert status()["total_added"]==1
    pgn=PGN.replace("600+0","1/86400")
    assert import_pgn(PGNRequest(pgn=pgn))["excluded"]==1
    with connect() as c:assert c.execute("SELECT COUNT(*) FROM games").fetchone()[0]==1

def test_cleanup_only_daily_and_dependent_exercises(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch)
    g,p=next(parse(PGN));store(g,p,"lichess","old");store(g,p,"chess.com","keep")
    with connect() as c:
        c.execute("UPDATE games SET speed='correspondence' WHERE id=1")
        c.execute("INSERT INTO jobs(game_id,settings,status) VALUES(1,'{}','queued')")
        c.execute("""INSERT INTO training_items(item_key,source,game_id,job_id,initial_fen,history,fen,kind,themes,phase,solution,evidence,created_at)
            SELECT 'old','personal',1,1,initial_fen,'[]',initial_fen,'best_move','[]','opening','[]','{}','2026-01-01' FROM games WHERE id=1""")
        c.execute("INSERT INTO training_attempts(item_id,started_at) VALUES(1,'2026-01-01')")
        c.execute("INSERT INTO wood_collections(name,created_at,order_mode,item_ids) VALUES('Test','2026-01-01','fixed','[1]')")
    assert purge_daily()==1
    assert purge_daily()==1
    with connect() as c:
        assert [r[0] for r in c.execute("SELECT external_id FROM games")]==["keep"]
        assert c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]==0
        assert c.execute("SELECT COUNT(*) FROM training_attempts").fetchone()[0]==0
        assert json.loads(c.execute("SELECT item_ids FROM wood_collections").fetchone()[0])==[]
        assert not c.execute("PRAGMA foreign_key_check").fetchall()

def test_failed_sync_retries_without_resetting_cursor(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch);purge_daily();initialize()
    a=account_id("lichess","Alice")
    with connect() as c:c.execute("UPDATE accounts SET cursor='1700000000000' WHERE id=?",(a["id"],))
    with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(403))) as client:
        assert sync_once(a,client,clock=lambda:100)
    assert status()["accounts"][0]["status"]=="error"
    with connect() as c:
        assert c.execute("SELECT cursor FROM accounts").fetchone()[0]=="1700000000000"
        assert c.execute("SELECT next_poll FROM auto_sync_accounts").fetchone()[0]>160
