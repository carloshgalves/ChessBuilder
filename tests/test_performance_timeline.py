import json
from datetime import date

import chess
import pytest

from chessbuilder.coach import game_timeline, report
from chessbuilder.db import connect, migrate
from chessbuilder.importer import parse, store
from chessbuilder.performance_timeline import calendar_window, timeline
from chessbuilder.training import insert_item, training_timeline


@pytest.mark.parametrize(('interval','start','previous'),[
    ('day','2024-07-02','2024-07-01'),('week','2024-07-01','2024-06-24'),
    ('month','2024-07-01','2024-06-01'),('semester','2024-07-01','2024-01-01'),
    ('year','2024-01-01','2023-01-01'),
])
def test_timeline_uses_calendar_boundaries_and_local_dates(interval,start,previous):
    window=calendar_window(interval,2,date(2024,7,2),'America/Sao_Paulo')
    result=timeline(window,[
        ('2024-07-02T02:30:00+00:00','own','mate','middlegame','rapid',True),
        ('2024-07-02T03:00:00+00:00','own','mate','middlegame','rapid',False),
        ('2024-07-03T03:00:00+00:00','own','mate','middlegame','rapid',False),
    ])
    assert [p['start'].isoformat() for p in result['periods']]==[previous,start]
    assert result['periods'][-1]['partial']==(interval!='day')
    points=result['series'][0]['points']
    if interval=='day':
        assert points==[{'period':0,'correct':1,'incorrect':0},{'period':1,'correct':0,'incorrect':1}]
    else:
        assert points==[{'period':1,'correct':1,'incorrect':1}]


@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()


def test_saved_moves_drive_distinct_player_and_opponent_timelines(local):
    board=chess.Board()
    for san in ('e4','e5','Bc4','Nc6','Qh5'):
        board.push_san(san)
    board.fullmove_number=18
    for i,(month,san) in enumerate([(1,'Qxf7#'),(3,'Qh4')],1):
        raw=(f'[White "Alice"]\n[Black "Bob"]\n[Date "2024.{month:02}.02"]\n'
             f'[FEN "{board.fen()}"]\n[SetUp "1"]\n[TimeControl "900+0"]\n\n18... Nf6 19. {san} *')
        game,pgn=next(parse(raw));store(game,pgn,username='Alice')
        mate={'cp':None,'mate':1,'pv':['h5f7']}
        with connect() as c:
            job=c.execute("INSERT INTO jobs(game_id,settings,status) VALUES(?,'{}','done')",(i,)).lastrowid
            analyses=[
                {'perspective':'black','best':{'cp':20,'mate':None,'pv':['g7g6']},
                 'played':{'cp':None,'mate':-1,'pv':['g8f6','h5f7']},'alternatives':[]},
                {'perspective':'white','best':mate,'played':mate if i==1 else {'cp':20,'mate':None,'pv':['h5h4']},'alternatives':[]},
            ]
            c.executemany('INSERT INTO move_analysis VALUES(?,?,?)',((job,ply,json.dumps(a)) for ply,a in enumerate(analyses,1)))

    result=game_timeline(interval='month',periods=3,end=date(2024,3,31),speed='rapid')
    sides={s['perspective']:s['points'] for s in result['series'] if s['theme']=='mate'}
    assert sides=={
        'own':[{'period':0,'correct':1,'incorrect':0},{'period':2,'correct':0,'incorrect':1}],
        'opponent':[{'period':0,'correct':0,'incorrect':1},{'period':2,'correct':0,'incorrect':1}],
    }
    assert result['periods'][1]['start']==date(2024,2,1)

    snapshot=report(speed='rapid',days=100,limit=20,end='2024-03-31',include_positions=True,include_practice=False)
    for side,key,header in [('own','competencies',snapshot),('opponent','competencies',snapshot['opponents'])]:
        mate=next(x for x in header[key] if x['theme']=='mate')
        assert mate['successes']==sum(p['correct'] for p in sides[side])
        assert mate['failures']==sum(p['incorrect'] for p in sides[side])
        assert all(p['perspective']==side for p in mate['positions'])


def test_exercise_timeline_uses_completed_attempt_dates_not_the_source_game(local):
    g,pgn=next(parse('[White "Alice"]\n[Black "Bob"]\n[Date "2023.01.01"]\n[TimeControl "900+0"]\n\n1. e4 *'))
    store(g,pgn,username='Alice')
    with connect() as c:
        insert_item(c,'personal',1,1,None,chess.Board(),'calculation',['mate','mateIn1'],[['e2e4']],{},None)
        for stamp,correct,status in [
            ('2024-07-01T02:00:00+00:00',1,'passed'),('2024-07-01T04:00:00+00:00',0,'failed'),
            ('2024-07-01T05:00:00+00:00',None,'abandoned'),
        ]:
            c.execute('INSERT INTO training_attempts(item_id,started_at,finished_at,correct,status) VALUES(1,?,?,?,?)',(stamp,stamp,correct,status))
    result=training_timeline(interval='semester',periods=2,end=date(2024,7,1),tz='America/Sao_Paulo',source='personal')
    mate=next(s for s in result['series'] if s['theme']=='mate')
    assert mate['speed']=='rapid'
    assert mate['points']==[{'period':0,'correct':1,'incorrect':0},{'period':1,'correct':0,'incorrect':1}]
