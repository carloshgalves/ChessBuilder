import chess
import httpx
import pytest
from fastapi import HTTPException
from chessbuilder.auto_sync import initialize, sync_once
from chessbuilder.importer import account_id
from chessbuilder.db import connect, migrate
from chessbuilder.goals import Goal, create_goal, update_goal, list_goals, delete_goal
from chessbuilder.repetition import RecentCollection, recent_collection, collections
from chessbuilder.training import insert_item

def test_goals_persist_progress_and_tournament_link(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path)); migrate()
    with connect() as c:
        tid=c.execute("INSERT INTO tournaments(name,start_date,end_date,minutes,increment,rounds,goal,player) VALUES('Open','2030-01-01','2030-01-02',15,10,7,'','Alice')").lastrowid
    data={'name':'Rapid 1900','system':'chess.com','category':'rapid','target':1900,'baseline':1500,'current':1700,'tournament_id':tid}
    goal=create_goal(Goal(**data)); assert goal['progress']==0.5 and not goal['achieved']
    data['current']=1900
    assert update_goal(goal['id'],Goal(**data))['achieved']
    assert list_goals(tid)[0]['current']==1900
    data['tournament_id']=999
    with pytest.raises(HTTPException): create_goal(Goal(**data))
    assert delete_goal(goal['id'])['deleted']
    assert list_goals()==[]

def test_recent_collection_uses_recent_personal_positions_and_deduplicates(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path)); migrate()
    with connect() as c:
        ids=[]
        for day in ('2024-01-01','2024-02-01'):
            ids.append(c.execute("INSERT INTO games(source,external_id,played_at,speed,white,black,result,player_color,initial_fen,pgn) VALUES('pgn',?,?,'rapid','A','B','1-0','white',?,'')",(day,day,chess.STARTING_FEN)).lastrowid)
        b=chess.Board(); b.push_san('e4')
        insert_item(c,'personal',ids[0],1,None,chess.Board(),'best_move',[],[['e2e4']],{'loss_pp':10},None,'old')
        insert_item(c,'personal',ids[1],2,None,b,'best_move',[],[['e7e5']],{'loss_pp':20},None,'new')
        insert_item(c,'personal',ids[1],2,None,b,'conversion',[],[['e7e5']],{'loss_pp':10},None,'duplicate')
    result=recent_collection(RecentCollection(name='Recentes',games=1,size=20))
    assert result['items']==1
    collection=collections()[0]
    assert collection['item_ids']==[2]
    with pytest.raises(HTTPException): recent_collection(RecentCollection(name='Vazio',speed='blitz'))


def test_goal_uses_published_rating_and_keeps_the_original_baseline(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    initialize()
    # A goal created before account synchronization must also follow that account.
    goal=Goal(name="Rapid",system="chess.com",category="rapid",target=1820,current=1804)
    gid=create_goal(goal)["id"]
    alice=account_id("chess.com","alice")
    create_goal(Goal(name="Puzzle",system="chess.com",category="puzzles",target=2000,current=1720))
    rating,date=1814,200
    def handler(req):
        if req.url.path.endswith("/stats"):
            return httpx.Response(200,json={"chess_rapid":{"last":{"rating":rating,"date":date},
                                                              "best":{"rating":1950}},
                                           "tactics":{"highest":{"rating":1999}}})
        assert req.url.path.endswith("/games/archives")
        return httpx.Response(200,json={"archives":[]})

    def rapid():
        return next(goal for goal in list_goals() if goal["id"]==gid)

    assert rapid()["current"]==1804
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert sync_once(alice,client)
        updated=rapid()
        assert (updated["current"],updated["baseline"],updated["account_id"])==(1814,1804,alice["id"])
        assert updated["progress"]==0.625 and updated["rating_source"]=="platform"
        account_id("chess.com","bob")
        rating,date=1822,300
        assert sync_once(alice,client)
        assert rapid()["achieved"] and rapid()["progress"]==1
        rating,date=1807,400
        assert sync_once(alice,client)
        assert rapid()["current"]==1807 and not rapid()["achieved"]
        rating,date=1814,200
        assert sync_once(alice,client)
        assert rapid()["current"]==1807
        assert next(goal for goal in list_goals() if goal["category"]=="puzzles")["current"]==1720


def test_ambiguous_platform_goals_require_account_selection(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    alice=account_id("lichess","Alice")
    account_id("lichess","Bob")
    chesscom=account_id("chess.com","Alice")
    data=dict(name="Lichess blitz",system="lichess",category="blitz",target=1900,current=1700)
    goal=create_goal(Goal(**data))
    assert goal["linked_account_id"] is None
    with pytest.raises(HTTPException):
        update_goal(goal["id"],Goal(**data,account_id=chesscom["id"]))
    linked=update_goal(goal["id"],Goal(**data,account_id=alice["id"]))
    assert linked["linked_account_id"]==alice["id"]
    initialize()
    puzzle=create_goal(Goal(name="Puzzles",system="lichess",category="puzzles",target=2000,account_id=alice["id"]))
    def handler(req):
        if req.url.path=="/api/user/Alice":
            return httpx.Response(200,json={"perfs":{"blitz":{"rating":1780},"puzzle":{"rating":1910}}})
        assert req.url.path=="/api/games/user/Alice"
        return httpx.Response(200,text="")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert sync_once(alice,client)
    updated={g["id"]:g for g in list_goals()}
    assert updated[goal["id"]]["current"]==1780
    assert updated[puzzle["id"]]["current"]==1910
