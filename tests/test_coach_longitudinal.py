from datetime import date
import chess
import pytest
from chessbuilder.db import connect, migrate
from chessbuilder.coach import competitive_transfer, read_games, PlanRequest, select_plan
from chessbuilder.training import insert_item

@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path)); migrate()

def observe(gid, day, fail, phase='opening', ply=1):
    return dict(game_id=gid, date=day, phase=phase, speed='rapid', ply=ply,
                findings=[dict(theme='fork', kind='missed' if fail else 'exploited')])

def practiced(c):
    insert_item(c,'lichess',None,None,None,chess.Board(),'calculation',['fork'],[['e2e4']],{},1500,'transfer-new')
    c.execute("INSERT INTO training_attempts(item_id,started_at,finished_at,correct,hints,status) VALUES(1,'2024-02-01','2024-02-01',1,0,'passed')")

def test_many_moves_in_one_game_do_not_prove_transfer(local):
    with connect() as c:
        practiced(c)
        rows=[observe(1,'2024-01-20',True,ply=i) for i in range(100)] + [observe(2,'2024-02-10',False,ply=i) for i in range(100)]
        result=competitive_transfer(c,rows)[0]
    assert result['evidence']=='insufficient'
    assert result['before_games']==result['after_games']==1
    assert result['before_n']==100

def test_independent_games_and_phase_specific_transfer(local):
    with connect() as c:
        practiced(c)
        rows=[observe(i,'2024-01-20',True) for i in range(40)] + [observe(i+40,'2024-02-10',False) for i in range(40)]
        rows += [observe(90,'2024-01-20',True,'endgame'),observe(91,'2024-02-10',False,'endgame')]
        result=competitive_transfer(c,rows)
    assert len(result)==1
    assert result[0]['evidence']=='improving'
    assert result[0]['game_rate_change_interval'][1]<0

def test_combined_speed_excludes_bullet(local):
    from chessbuilder.importer import parse,store
    for i,speed in enumerate(('rapid','blitz','bullet')):
        g,p=next(parse(f'[White "A"]\n[Black "B"]\n[Date "2024.01.0{i+1}"]\n[Result "*"]\n\n1. e4 *'))
        store(g,p,username='A')
        with connect() as c:
            c.execute('UPDATE games SET speed=? WHERE id=?',(speed,i+1))
    with connect() as c:
        assert {g['speed'] for g in read_games(c,'rapid_blitz',None,None,10)}=={'rapid','blitz'}

def practice_bank(c):
    """Three distinct positions; item 1 was solved five days before the plan day."""
    boards=[chess.Board(),chess.Board(),chess.Board()]
    boards[1].push_san('e4');boards[2].push_san('d4')
    for i,(board,theme) in enumerate(zip(boards,('fork','pin','fork'))):
        insert_item(c,'lichess',None,None,None,board,'calculation',[theme],[[next(iter(board.legal_moves)).uci()]],{},1500,f'mode-{i}')
    c.execute("INSERT INTO training_attempts(item_id,started_at,finished_at,correct,hints,status) VALUES(1,'2024-03-05','2024-03-05',1,0,'passed')")

def plan(c,**kw):
    return select_plan(c,PlanRequest(minutes=20,day='2024-03-10',**kw),date(2024,3,10))['items']

def test_review_day_opens_with_due_review(local):
    with connect() as c:
        practice_bank(c)
        items=plan(c,practice_mode='review')
    assert items[0]['item_id']==1 and items[0]['reason']=='review_due'

def test_mixed_day_prefers_unseen_positions(local):
    with connect() as c:
        practice_bank(c)
        items=plan(c,practice_mode='mixed')
    assert items and items[0]['reason']=='new_practice'
    assert {x['item_id'] for x in items[:2]}=={2,3}

def test_focus_theme_ranks_first_among_new_positions(local):
    with connect() as c:
        practice_bank(c)
        items=[x for x in plan(c,practice_mode='deliberate',focus_theme='fork') if x['reason']=='new_practice']
    assert items[0]['item_id']==3
    assert 'Tema prioritário do ciclo' in items[0]['reasons']
