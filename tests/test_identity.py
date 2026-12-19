"""Synthetic sources only. All writes are to a disposable SQLite database."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import threading

from fastapi.testclient import TestClient
import httpx
import pytest

from chessbuilder import auto_sync, chess_results as cr, db, goals, importer
from chessbuilder.main import app


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    db.migrate()
    auto_sync.initialize()
    yield TestClient(app)
    with db.connect() as c:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not c.execute("PRAGMA foreign_key_check").fetchall()


@pytest.fixture(params=["chess.com", "lichess"])
def source(request):
    return request.param


def game(white, black, result):
    return f'''[White "{white}"]
[Black "{black}"]
[Result "{result}"]
[TimeControl "600"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 {result}
'''


def seed(source, names):
    for name in names:
        aid = importer.account_id(source, name)["id"]
        importer.store(*next(importer.parse(game("Ana","Bia","1-0"))), source, "X", aid, name)
        if name.lower() == "ana":
            importer.store(*next(importer.parse(game("Clara","Ana","0-1"))), source, "Y", aid, name)


def test_discovery_and_optional_rating(api, source, monkeypatch):
    status = 404
    def response(self, request):
        if "/games/" not in request.url.path:
            return httpx.Response(404)
        return httpx.Response(status, json={"archives":[]}) if source=="chess.com" else httpx.Response(status)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", response)
    monkeypatch.setattr(importer.time, "sleep", lambda _: None)
    def sync():
        return api.post("/api/import/sync",json={"source":source,"username":"Ana"})

    missing = sync()
    assert missing.status_code == 404
    assert all(x in missing.json()["detail"] for x in (source,"Ana","Confira"))
    for status in (429,503):
        transient = sync()
        assert transient.status_code == 502 and "Tente" in transient.json()["detail"]
    db.migrate()
    assert api.get("/api/accounts").json()==[]
    goals.create_goal(goals.Goal(name="Rapid",system=source,category="rapid",target=1800))
    status = 200
    assert "Rating" in sync().json()["errors"][0]["error"]
    assert sync().json()["added"] == 0
    assert len(api.get("/api/accounts").json()) == 1
    assert api.get("/api/my-profile").json()[source][0]["modes"] == {}
    seed(source, ["Ana"])
    with db.connect() as c:
        before = tuple(c.execute("SELECT * FROM accounts").fetchone())
    status = 404
    assert sync().status_code==404
    with db.connect() as c:
        assert tuple(c.execute("SELECT * FROM accounts").fetchone()) == before
        assert c.execute("SELECT count(*) FROM game_accounts").fetchone()[0] == 2


@pytest.mark.parametrize("names",[["Ana","Bia","ANA"],["Bia","Ana","BIA"]])
def test_views_and_queue(api, source, names):
    seed(source,names)
    db.migrate()
    ids={r["username"].lower():r["id"] for r in api.get("/api/accounts").json()}
    assert len(ids)==2
    def view(path, **params):
        return api.get("/api/"+path,params=params).json()
    dash=view("dashboard")
    assert view("time-management")["matched_games"]==1
    assert (dash["total"],dash["personal_games"],dash["ambiguous_games"]) == (2,1,1)
    assert {(r["username"].lower(),r["win"],r["loss"]) for r in dash["ambiguous_accounts"]} == {("ana",1,0),("bia",0,1)}
    assert len(view("games",color="white")) == 1
    assert api.post("/api/analysis/queue",json={}).json()["queued"] == 2
    for user,color,n in [("ana","black",1),("bia","white",0),("bia","black",1)]:
        scope=dict(account_id=ids[user],color=color)
        games=view("games",**scope)
        assert len(games)==n
        assert all(r["player_color"]==color for r in games)
        assert view("dashboard",**scope)["personal_games"]==n
        assert view("time-management",**scope)["matched_games"]==n
        assert api.post("/api/analysis/preview",json=scope).json()["matched"]==n
        assert view("analysis/jobs",**scope)["total"]==n
    seed("lichess" if source=="chess.com" else "chess.com",["Ana"])
    assert len(view("accounts"))==3 and len(view("games"))==4


def test_auto_manual_overlap(api,source):
    account=importer.account_id(source,"Ana")
    entered,release=threading.Event(),threading.Event()
    def handle(req):
        entered.set()
        assert release.wait(5)
        item=dict(variant="standard",pgn=game("Ana","Bia","1-0"),id="X",url="X")
        if source=="lichess":
            return httpx.Response(200,text=json.dumps(item))
        if req.url.path.endswith("archives"):
            return httpx.Response(200,json={"archives":["https://api.chess.com/2020/01"]})
        return httpx.Response(200,json={"games":[item]})
    with httpx.Client(transport=httpx.MockTransport(handle)) as client, ThreadPoolExecutor(2) as pool:
        auto=pool.submit(auto_sync.sync_once,account,client)
        assert entered.wait(5)
        manual=pool.submit(importer.sync,source,"ANA",client)
        release.set()
        assert auto.result() and manual.result()["added"]==0
    with db.connect() as c:
        assert c.execute("SELECT count(*) FROM game_accounts").fetchone()[0]==1


def test_competitive_identity_and_fair_play(api,monkeypatch):
    ids=["123456","654321"]
    detail_id="123456"
    def page(client,url):
        if "art=9" in url:
            identity=f"<tr><td>Fide ID</td><td>{detail_id}</td></tr>" if detail_id else ""
            return cr.Page(f"<table>{identity}<tr><td>Name</td><td>Ana</td></tr><tr><td>Starting rank</td><td>1</td></tr></table>"
                           "<table><tr><td>Rd.</td><td>SNo</td><td>Name</td><td>Res.</td></tr><tr><td>1</td><td>2</td><td>Ana</td><td>w ½</td></tr></table>")
        people="".join(f"<tr><td>{i}</td><td>Ana</td><td>{fid}</td></tr>" for i,fid in enumerate(ids,1))
        return cr.Page("<table><tr><td>No.</td><td>Name</td><td>FideID</td></tr>"+people+"</table>")
    monkeypatch.setattr(cr,"get_page",page)
    monkeypatch.setattr(cr,"request",lambda *a,**kw:(cr.Page(""),""))
    monkeypatch.setattr(cr.time,"sleep",lambda _:None)
    for org,fid in [("fide","123456"),("cbx","999")]:
        assert api.put("/api/my-profile/identity/"+org,json={"external_id":fid}).is_success
    url="/api/chess-results/events"
    def refresh():
        return api.post(url,json=dict(url="https://chess-results.com/tnr42.aspx",name="Ana")).json()
    event=refresh()
    assert event["selected"] is None
    selection=dict(snr=1,fetched=event["fetched"])
    assert api.put(url+"/42/selection",json=selection).is_success
    assert api.get(url+"/42/players/1").json()["draws"]==1
    for detail_id in ("654321",None):
        assert api.get(url+"/42/players/1?refresh=true").status_code == 409
        assert api.get(url+"/42/players/1").json()["fide_id"]=="123456"
    today=date.today().isoformat()
    info=dict(name="Aberto",start_date=today,end_date=today)
    tid=api.post("/api/tournaments",json={**info,"player":"Ana"}).json()["id"]
    assert api.post("/api/my-profile/calendar",json={**info,"event_id":42,"status":"registered"}).is_success
    tour=f"/api/tournaments/{tid}"
    for rd in (1,2):
        assert api.get("/api/dashboard").is_success
        assert api.put("/api/competition",json={"active":True}).is_success
        db.migrate()
        for path in ("/api/coach/report",tour+"/plan","/api/dashboard"):
            assert TestClient(app).get(path).status_code==423
        assert api.post("/api/analysis/queue",json={}).status_code==423
        assert api.get("/api/my-profile/calendar").is_success
        assert api.put("/api/competition",json={"active":False}).is_success
        assert api.put(tour+f"/rounds/{rd}",json={"result":"draw" if rd==1 else "loss"}).is_success
    ids.reverse()
    db.migrate()
    assert refresh()["selected"]==2
    assert api.put(url+"/42/selection",json=selection).status_code==409
    card=api.get(url+"/42/players/2").json()
    assert card["fide_id"]=="123456" and card["rounds"][0]["opponent_snr"]==1
    assert api.get(tour).json()["summary"]["points"]==0.5
    ids[:]=["123456","123456"]
    assert refresh()["selected"] is None
    ids[:]=["",""]
    assert refresh()["selected"] is None
    with db.connect() as c:
        assert c.execute("SELECT count(*) FROM cr_previous_cards").fetchone()[0]>=1


def test_long_retry_releases_sync_lock(api,source,monkeypatch):
    calls=[]
    def response(self, request):
        calls.append(request.url)
        return httpx.Response(429,headers={"Retry-After":"600"})
    monkeypatch.setattr(httpx.HTTPTransport,"handle_request",response)
    monkeypatch.setattr(importer.time,"sleep",lambda _:pytest.fail("unexpected wait"))
    res=api.post("/api/import/sync",json={"source":source,"username":"Ana"})
    assert res.status_code==503 and "600 segundos" in res.json()["detail"]
    assert len(calls)==1 and not importer.SYNC_LOCK.locked()
    assert res.headers["Retry-After"]=="600"
    account=importer.account_id(source,"Ana")
    with httpx.Client() as client:
        assert auto_sync.sync_once(account,client,clock=lambda:100)
    with db.connect() as c:
        assert c.execute("SELECT next_poll FROM auto_sync_accounts").fetchone()[0]>=700


def test_competition_allows_stopping_analysis_but_blocks_resume(api):
    imported = api.post("/api/import/pgn", json={"pgn": game("Ana", "Bia", "1-0")})
    assert imported.is_success
    assert api.post("/api/analysis/queue", json={}).json()["queued"] == 1
    job = api.get("/api/analysis/jobs").json()["jobs"][0]
    path = f"/api/analysis/jobs/{job['id']}"
    assert api.put("/api/competition", json={"active": True}).is_success
    assert api.post(path + "/pause").json()["status"] == "paused"
    assert api.post(path + "/resume").status_code == 423
    assert api.get("/api/analysis/jobs").json()["jobs"][0]["status"] == "paused"
    assert api.post(path + "/cancel").json()["status"] == "cancelled"
    assert api.post(path + "/resume").status_code == 423
    assert api.put("/api/competition", json={"active": False}).is_success
    assert api.post(path + "/resume").json()["status"] == "queued"
