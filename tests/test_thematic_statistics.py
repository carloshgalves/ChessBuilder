import json

import chess
import pytest

from chessbuilder.coach import report
from chessbuilder.db import connect, migrate
from chessbuilder.explorer import theme_catalog
from chessbuilder.game_diagnosis import game_findings, opening_context
from chessbuilder.importer import parse, store
from chessbuilder.training import insert_item, now, performance, review_attempt, session_items


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()


def test_match_errors_separate_sides_and_recorded_replies(local):
    board = chess.Board()
    for san in ('e4','e5','Bc4','Nc6','Qh5'):
        board.push_san(san)
    board.fullmove_number = 18
    mate = {'cp':None,'mate':1,'pv':['h5f7']}
    defense = {'cp':20,'mate':None,'pv':['g7g6']}
    refuted = {'cp':None,'mate':-1,'pv':['g8f6','h5f7']}
    for i,(owner,reply,analysed) in enumerate([
        ('Black','Qxf7#',False),('Black','Qh4',True),('Black','Qh4',False),
        ('White','Qxf7#',False),('White','Qh4',True),('White','Qh4',False),
    ],1):
        white,black=('Alice','Bob') if owner=='White' else ('Bob','Alice')
        raw=(f'[White "{white}"]\n[Black "{black}"]\n[Date "2024.06.0{i}"]\n'
             f'[FEN "{board.fen()}"]\n[SetUp "1"]\n[TimeControl "900+0"]\n\n18... Nf6 19. {reply} *')
        game,pgn=next(parse(raw));store(game,pgn,username='Alice')
        with connect() as c:
            job=c.execute("INSERT INTO jobs(game_id,settings,status) VALUES(?,'{}','done')",(i,)).lastrowid
            c.execute('INSERT INTO move_analysis VALUES(?,1,?)',(job,json.dumps({
                'perspective':'black','best':defense,'played':refuted,'alternatives':[],
            })))
            if analysed:
                c.execute('INSERT INTO move_analysis VALUES(?,2,?)',(job,json.dumps({
                    'perspective':'white','best':mate,'played':{'cp':20,'mate':None,'pv':['h5h4']},'alternatives':[],
                })))
        if i==1:
            with connect() as c:
                insert_item(c,'personal',i,1,job,board,'calculation',['mate'],[['g7g6']],{},None)
                c.execute("INSERT INTO training_attempts(item_id,started_at,finished_at,correct,status) VALUES(1,?,?,0,'failed')",(now(),now()))

    r=report(speed='rapid',days=10,limit=20,end='2024-06-06',include_positions=True,include_practice=False)
    roles={row['role']:row for row in r['error_groups'] if row['theme']=='mate'}
    assert 'practice' not in r
    assert set(roles)=={'own','opponent'}
    for role,start in [('own',1),('opponent',4)]:
        x=roles[role]
        assert [x[k] for k in ('punished','unpunished','unknown')]==[1,1,1]
        assert {(p['game_id'],p['outcome'],p['response']['ply']) for p in x['positions']}=={
            (start,'punished',2),(start+1,'unpunished',2),(start+2,'unknown',2),
        }
    assert performance(days=30)['attempts']==1


def test_exercise_groups_use_attempts_and_keep_repeated_positions(local):
    raw='[White "Alice"]\n[Black "Bob"]\n[TimeControl "900+0"]\n\n1. e4 e5 *'
    g,pgn=next(parse(raw));store(g,pgn,username='Alice')
    board=chess.Board();board.fullmove_number=18
    with connect() as c:
        for i,(source,game,tags) in enumerate([
            ('personal',1,['mate','mateIn1']),('personal',1,['mate','backRankMate']),
            ('personal',1,['mate']),('lichess',None,['mateIn1','middlegame']),
        ]):
            insert_item(c,source,game,1 if game else None,None,board,'calculation',tags,[['e2e4']],{},None,str(i))
        for item,correct in [(1,0),(1,1),(2,0),(3,0),(4,1)]:
            status='passed' if correct else 'failed'
            c.execute('INSERT INTO training_attempts(item_id,started_at,finished_at,correct,status) VALUES(?,?,?,?,?)',(item,now(),now(),correct,status))
        c.execute("INSERT INTO training_attempts(item_id,started_at,status) VALUES(1,?,'active')",(now(),))
    contexts=[r for r in performance(days=30,include_positions=True)['contexts'] if r['theme']=='mate']
    rapid,external=contexts
    assert (rapid['phase'],rapid['speed'],rapid['correct'],rapid['incorrect'],rapid['attempts'],rapid['unique_items'])==('middlegame','rapid',1,3,4,3)
    assert external['speed']=='unknown' and external['attempts']==1
    for attempt in rapid['positions']:
        history=review_attempt(attempt['attempt_id'])
        assert history['item']['fen']==board.fen() and bool(history['correct'])==attempt['correct']
    with connect() as c:
        assert c.execute('SELECT COUNT(*) FROM training_attempts').fetchone()[0]==6
    assert {x['id'] for x in session_items(theme='mate1',limit=10)}=={1,4}
    catalog=theme_catalog()
    for group in catalog['tactical_groups']:
        assert catalog['groups'][group]==catalog['all_groups'][group]


def test_opening_and_endgame_contexts_receive_the_same_game_results():
    opening=chess.Board()
    opening.push_san('e4');opening.push_san('c6')
    families=opening_context(chess.Board(),[m.uci() for m in opening.move_stack])
    ending=chess.Board('8/8/4k3/8/4K3/4P3/8/8 w - - 0 1')
    for board,phase,theme,best,worse,known in [
        (opening,'opening','caro-kann','d2d4','a2a3',families),
        (ending,'endgame','opposition','e4d4','e4f4',{}),
    ]:
        payload={'perspective':'white','best':{'cp':150,'mate':None,'pv':[best]},
                 'played':{'cp':0,'mate':None,'pv':[worse]},'alternatives':[]}
        findings=game_findings(board,chess.Move.from_uci(worse),payload,12,phase,3,known)
        assert any(x['theme']==theme and x['kind']=='missed' for x in findings)
