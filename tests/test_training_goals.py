import chess
import pytest
from fastapi import HTTPException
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
