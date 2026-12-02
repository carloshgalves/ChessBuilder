import pytest
from chessbuilder.db import migrate,connect
from chessbuilder.events import ingest,detail,metrics,summarize,CATALOG,parse_team_ranking,reconcile_teams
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
