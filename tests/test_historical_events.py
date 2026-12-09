import pytest
from fastapi import HTTPException
from chessbuilder.db import migrate,connect
from chessbuilder.events import ingest,detail,metrics,summarize,CATALOG,parse_team_ranking,reconcile_teams,publish,catalog,EXPECTED_ROUNDS,initialize
from chessbuilder.chess_results import Page

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()

def pgn(rd,w,b,wt,bt,res,moves="1. e4 e5",wr=2500,br=2500):
    return f'[Event "Test"]\n[Date "2024.09.12"]\n[Round "{rd}"]\n[White "{w}"]\n[Black "{b}"]\n[WhiteTeam "{wt}"]\n[BlackTeam "{bt}"]\n[WhiteElo "{wr}"]\n[BlackElo "{br}"]\n[Result "{res}"]\n\n{moves} {res}\n\n'

def test_team_grouping_alternating_colors_and_incomplete_round(local):
    text=(pgn("1.1","A1","B1","Brazil","Spain","1-0")+
          pgn("1.2","B2","A2","Spain","Brazil","0-1")+
          pgn("1.3","A3","B3","Brazil","Spain","1/2-1/2")+
          pgn("1.4","B4","A4","Spain","Brazil","1/2-1/2")+
          pgn("2.1","A1","C1","Brazil","China","0-1"))
    assert ingest("Olympiad2024",text)==(5,0)
    assert ingest("Olympiad2024",text)==(5,0)
    # The tiny synthetic fixture has two scheduled rounds.
    monkeypatch = pytest.MonkeyPatch()
    with monkeypatch.context() as m:
        m.setitem(EXPECTED_ROUNDS,"Olympiad2024",2)
        with connect() as conn:publish(conn,"Olympiad2024",5,0)
        d=detail("Olympiad2024")
    assert len(d["games"])==5
    first=d["matches"][0]
    assert (first["a"],first["b"],first["score_a"],first["score_b"])==("Brazil","Spain",3,1)
    assert first["complete"] and not d["matches"][1]["complete"]
    brazil=next(t for t in d["teams"] if t["name"]=="Brazil")
    assert brazil["match_points"]==2 and brazil["matches"]==2 and brazil["complete_matches"]==1
    assert len([p for p in d["players"] if p["team"]=="Brazil"])==4

def test_cup_groups_multiple_games_per_match(local):
    text=pgn("1.1","A","B","","","1-0")+pgn("1.2","B","A","","","1/2-1/2","1. d4 d5")+pgn("2.1","A","C","","","1-0","1. c4 e5")
    ingest("WorldCup2023",text)
    with connect() as conn:publish(conn,"WorldCup2023",3,0)
    matches=detail("WorldCup2023")["matches"]
    assert len(matches)==2
    assert (matches[0]["score_a"],matches[0]["score_b"],matches[0]["games"])==(1.5,.5,2)
    assert matches[1]["round"]==2

def test_missing_ratings_and_forfeits_not_rated():
    s=metrics([(1,2500,2500,True),(.5,2500,None,True),(0,2500,2600,False)])
    assert s["games"]==3 and s["rated_games"]==1 and s["performance_games"]==1
    assert s["rating_delta_k1"]==.5
    assert metrics([])["performance"] is None

def test_official_ranking_separate_from_observed():
    page=Page("<table><tr><th>Rk.</th><th>SNo</th><th>FED</th><th>Team</th><th>Games</th><th>+</th><th>=</th><th>-</th><th>TB1</th><th>TB2</th><th>TB3</th></tr><tr><td>1</td><td>2</td><td>BRA</td><td>Brazil</td><td>11</td><td>7</td><td>0</td><td>4</td><td>14</td><td>283,5</td><td>25</td></tr></table>")
    official=parse_team_ranking(page)
    s=reconcile_teams(summarize(CATALOG["Olympiad2024"],[]),official)
    assert s["teams"][0]["official"]["board_points"]==25
    assert s["teams"][0]["official"]["match_points"]==14
    assert s["teams"][0]["official"]["wins"]==7
    assert s["teams"][0]["games"]==0 and s["teams"][0]["match_points"]==0

def test_partial_import_is_not_visible_even_if_games_exist(local,monkeypatch):
    monkeypatch.setitem(EXPECTED_ROUNDS,"Olympiad2024",3)
    raw=pgn("1.1","A","B","Brazil","Spain","1-0")
    ingest("Olympiad2024",raw)
    with connect() as c:
        assert publish(c,"Olympiad2024",1,0)=="incomplete"
    row=next(e for e in catalog() if e["key"]=="Olympiad2024")
    assert not row["available"] and row["imported"]==0 and row["preparing_count"]==1
    with pytest.raises(HTTPException) as error:detail("Olympiad2024")
    assert error.value.status_code==409
    ingest("Olympiad2024",pgn("2.1","A","C","Brazil","China","1-0")+pgn("3.1","D","A","England","Brazil","0-1"))
    with connect() as c:publish(c,"Olympiad2024",3,0)
    row=next(e for e in catalog() if e["key"]=="Olympiad2024")
    assert row["available"] and row["imported"]==3 and row["round_count"]==3
    assert len(detail("Olympiad2024")["games"])==3
    with connect() as c:c.execute("UPDATE event_imports SET status='running' WHERE event_key='Olympiad2024'")
    with pytest.raises(HTTPException):detail("Olympiad2024")

def test_automatic_preparation_reuses_completed_source(local,monkeypatch):
    from chessbuilder import events
    raw=pgn("1.1","A","B","","","1-0").encode()
    monkeypatch.setattr(events,"fetch_source",lambda key,stop:raw)
    first=events.prepare("WorldCup2023")
    assert first["accepted"]==1
    def no_network(*args,**kwargs):raise AssertionError("Published event must not fetch again")
    monkeypatch.setattr(events,"fetch_source",no_network)
    assert events.prepare("WorldCup2023")["game_count"]==1
    assert len(detail("WorldCup2023")["games"])==1

def test_federation_from_event_pgn_and_cached_roster(local):
    import json
    raw=pgn("1.1","Fier, Alexandr","Supi, Luis Paulo","","","1-0")
    raw=raw.replace('[Result "1-0"]','[WhiteFederation "BRA"]\n[Result "1-0"]')
    assert ingest("WorldCup2023",raw)==(1,0)
    with connect() as conn:
        conn.execute("INSERT INTO event_rosters VALUES(?,?,?)",("WorldCup2023",json.dumps([{"name":"Luís Paulo Supi","country":"Brazil","fide":None}]),"fixture"))
        publish(conn,"WorldCup2023",1,0)
    d=detail("WorldCup2023")
    assert len(d["players"])==2
    assert {p["country"] for p in d["players"]}=={"Brazil"}
    assert d["games"][0]["white_country"]==d["games"][0]["black_country"]=="Brazil"

def test_roster_parser_uses_edition_country_and_rejects_ambiguity():
    from chessbuilder.event_federations import parse_roster,roster_lookup
    html='<ol><li>Levon Aronian (ARM), 2781 (R)</li><li>Luís Paulo Supi (BRA), 2600</li></ol>'
    lookup=roster_lookup(parse_roster(html))
    assert lookup("Aronian, Levon")=="Armenia"
    assert lookup("Supi, Luis Paulo")=="Brazil"
    assert lookup("Unknown") is None
    html='<table><tr><th>Seed</th><th>Name</th><th>Federation</th><th>FIDE Profile</th></tr><tr><td>1</td><td>Aronian, Levon</td><td>United States</td><td>13300474</td></tr></table>'
    rows=parse_roster(html)
    lookup=roster_lookup(rows)
    assert lookup("Aronian, L.","13300474")=="United States"
    assert roster_lookup(rows+[{"name":"Levon Aronian","country":"Armenia","fide":None}])("Aronian, Levon") is None

def test_olympiad_country_uses_team_not_opponent(local,monkeypatch):
    monkeypatch.setitem(EXPECTED_ROUNDS,"Olympiad2024",1)
    ingest("Olympiad2024",pgn("1.1","A","B","Brazil","China","1-0")+pgn("1.2","C","D","China","Brazil","0-1"))
    with connect() as c:publish(c,"Olympiad2024",2,0)
    players=detail("Olympiad2024")["players"]
    assert {p["name"] for p in players if p["country"]=="Brazil"}=={"A","D"}
    assert {p["name"] for p in players if p["country"]=="China"}=={"B","C"}
