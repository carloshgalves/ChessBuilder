import json
from datetime import date
import pytest
from fastapi import HTTPException
from chessbuilder.db import migrate,connect
from chessbuilder import my_profile as p

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()

def test_identity_results_and_calendar(local):
    with connect() as c:
        p.schema(c)
        event={"id":42,"title":"Torneio","url":"https://chess-results.com/tnr42.aspx","players":[{"snr":1,"name":"Ana","fide_id":"123","rank":2,"points":5,"performance":1800}],"matches":[1]}
        c.execute("INSERT INTO cr_events VALUES(?,?,?,?)",(42,json.dumps(event),1,p.stamp()))
    p.identity("fide",p.Identity(external_id="123"))
    p.identity("cbx",p.Identity(external_id="987"))
    p.cbx_rating(p.CBXRating(rapid=1700,period=date(2026,11,1)))
    p.classify(42,p.Classification(federations=["fide","cbx"],confirmed=True))
    data=p.profile()
    assert data["fide"]["results"][0]["performance"]==1800
    assert data["cbx"]["ratings"]["rapid"]==1700
    assert data["events"][0]["federations"]==["cbx","fide"]
    with pytest.raises(HTTPException):p.identity("fide",p.Identity(external_id="456"))
    row=p.create_calendar(p.CalendarEntry(name="Evento",start_date=date(2027,1,1),end_date=date(2027,1,2),status="interested",event_id=42))
    assert p.calendar()[0]["id"]==row["id"]
    p.update_calendar(row["id"],p.CalendarEntry(name="Evento",start_date=date(2027,1,1),end_date=date(2027,1,2),status="registered",event_id=42))
    assert p.calendar()[0]["status"]=="registered"
    p.remove_calendar(row["id"]);assert p.calendar()==[]
    p.classify(42,p.Classification(federations=[],confirmed=True));assert not p.profile()["fide"]["results"]

def test_fide_id_mismatch(local):
    with connect() as c:
        p.schema(c);event={"id":42,"title":"Evento","url":"https://chess-results.com/tnr42.aspx","players":[{"snr":1,"name":"Outro","fide_id":"999"}],"matches":[1]}
        c.execute("INSERT INTO cr_events VALUES(?,?,?,?)",(42,json.dumps(event),1,p.stamp()))
    p.identity("fide",p.Identity(external_id="123"))
    with pytest.raises(HTTPException):p.classify(42,p.Classification(federations=["fide"],confirmed=True))
    assert not p.profile()["fide"]["results"]

def test_online_account_ratings_use_account_perspective(local):
    from chessbuilder.importer import parse,store,account_id
    g,raw=next(parse('[White "Ana"]\n[Black "Bia"]\n[WhiteElo "1650"]\n[BlackElo "1750"]\n[Date "2026.11.20"]\n[Result "0-1"]\n\n1. e4 0-1'))
    store(g,raw,source="lichess",external_id="x",account=account_id("lichess","Bia")["id"],username="Bia")
    with connect() as c:
        c.execute("UPDATE games SET speed='rapid',played_at='2026-11-20'")
    stats=p.profile()["lichess"][0]["modes"]["rapid"]
    assert stats["wins"]==1 and stats["last_rating"]==1750
