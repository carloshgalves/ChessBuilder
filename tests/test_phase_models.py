import chess
from chessbuilder.db import migrate,connect
from chessbuilder.importer import parse,store
from chessbuilder.explorer import explore,model_positions
from chessbuilder.training import historical_study,HistoricalStudy,start_attempt,answer,Answer
from chessbuilder.endgames import historical_prepare,HistoricalEndgame
from fastapi import HTTPException
import pytest


def add(pgn,source='pgn'):
    g,raw=next(parse(pgn));assert store(g,raw,source=source)
    with connect() as c:return c.execute('SELECT max(id) FROM games').fetchone()[0]

def test_qualified_opening_filter(tmp_path,monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    gm=add('[White "A"]\n[Black "B"]\n[WhiteTitle "GM"]\n\n1. e4 e5 *')
    add('[White "C"]\n[Black "D"]\n[WhiteElo "2800"]\n\n1. e4 e5 *')
    champ=add('[White "Tal, Mikhail"]\n[Black "E"]\n\n1. e4 e5 *',source='historical')
    other=add('[White "Other"]\n[Black "F"]\n\n1. e4 e5 *',source='historical')
    with connect() as c:
        c.execute("INSERT INTO historical_corpora(id,edition,provenance) VALUES(1,'Champion:Tal','https://www.pgnmentor.com/players/Tal.zip')")
        c.executemany('INSERT INTO historical_entries(corpus_id,game_id) VALUES(1,?)',[(champ,),(other,)])
    b=chess.Board();b.push_san('e4');b.push_san('e5')
    result=explore(b.fen(),scope='all',limit=50,offset=0,qualified=True)
    assert {x['id'] for x in result['games']}=={gm,champ}

def test_historical_phase_positions_and_retry(tmp_path,monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    middle=add('[White "A"]\n[Black "B"]\n[WhiteTitle "GM"]\n[SetUp "1"]\n[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 20"]\n\n20. e4 e5 21. Nf3 Nc6 22. Bb5 *')
    end=add('[White "C"]\n[Black "D"]\n[BlackTitle "GM"]\n[SetUp "1"]\n[FEN "8/8/4k3/8/4K3/4P3/8/8 w - - 0 30"]\n\n30. Kd4 Kd6 *')
    mids=model_positions('middlegame',limit=20,offset=0)['games'];ends=model_positions('endgame',limit=20,offset=0)['games']
    assert {x['id'] for x in mids}=={middle} and {x['id'] for x in ends}=={end}
    entry=mids[0];item=historical_study(HistoricalStudy(game_id=middle,ply=entry['ply']))['item_id'];a=start_attempt(item)
    bad=answer(a['id'],Answer(uci='c7c5',expected_ply=0,retry=True));assert bad['status']=='active' and bad['fen']==a['fen']
    good=answer(a['id'],Answer(uci='e7e5',expected_ply=0,retry=True));assert good['answers'][:2]==['e7e5','g1f3']
    e=ends[0];prepared=historical_prepare(HistoricalEndgame(game_id=end,ply=e['ply'],goal='draw'))
    assert start_attempt(prepared['item_id'])['item']['game_id']==end
    with pytest.raises(HTTPException):historical_study(HistoricalStudy(game_id=end,ply=e['ply']))

def test_qualified_world_events_and_false_positives(tmp_path,monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    champion=add('[White "Gukesh,D"]\n[Black "Ding Liren"]\n\n1. e4 e5 *',source='historical')
    other=add('[White "Ordinary, One"]\n[Black "Player, Two"]\n\n1. e4 e5 *',source='historical')
    fake=add('[White "Carlsen, Magnus"]\n[Black "Person, A"]\n\n1. e4 e5 *',source='historical')
    with connect() as c:
        c.execute("INSERT INTO historical_corpora(id,edition,provenance) VALUES(1,'WorldChamp2024','https://www.pgnmentor.com/events/WorldChamp2024.pgn')")
        c.execute("INSERT INTO historical_corpora(id,edition,provenance) VALUES(2,'WorldChamp2024','https://invalid.example/file')")
        c.executemany('INSERT INTO historical_entries(corpus_id,game_id) VALUES(?,?)',[(1,champion),(1,other),(2,fake)])
    b=chess.Board();b.push_san('e4');b.push_san('e5')
    result=explore(b.fen(),scope='all',qualified=True,limit=50,offset=0)
    assert {x['id'] for x in result['games']}=={champion}

def test_position_topics_and_analysis_availability(tmp_path,monkeypatch):
    from chessbuilder.explorer import position_topics
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    end=chess.Board('8/8/4k3/8/4K3/4P3/8/8 w - - 0 30')
    assert position_topics(end,'endgame')==['pawns']
    middle=add('[White "A"]\n[Black "B"]\n[WhiteTitle "GM"]\n[SetUp "1"]\n[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 20"]\n\n20. e4 e5 21. Nf3 Nc6 22. Bb5 *')
    result=model_positions('middlegame',limit=20,offset=0,topic='bishop_pair')
    assert result['games'][0]['id']==middle and 'bishop_pair' in result['games'][0]['topics']
    with pytest.raises(HTTPException) as exc:
        historical_study(HistoricalStudy(game_id=middle,ply=result['games'][0]['ply'],mode='engine'))
    assert exc.value.status_code==409
    with pytest.raises(HTTPException):model_positions('endgame',limit=20,offset=0,topic='bishop_pair')

def test_engine_study_uses_verified_saved_analysis(tmp_path,monkeypatch):
    import chessbuilder.training as training
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    gid=add('[White "A"]\n[Black "B"]\n[WhiteTitle "GM"]\n[SetUp "1"]\n[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 20"]\n\n20. e4 e5 21. Nf3 Nc6 22. Bb5 *')
    monkeypatch.setattr(training,'select_job',lambda c,g:None)
    # Without a saved job, an engine-based exercise must not invent an answer.
    with pytest.raises(HTTPException) as exc:
        historical_study(HistoricalStudy(game_id=gid,ply=1,mode='engine'))
    assert exc.value.status_code==409

def test_engine_study_practices_saved_verified_variation(tmp_path,monkeypatch):
    import chessbuilder.training as training
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    gid=add('[White "A"]\n[Black "B"]\n[WhiteTitle "GM"]\n[SetUp "1"]\n[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 20"]\n\n20. e4 e5 21. Nf3 Nc6 22. Bb5 *')
    with connect() as c:
        jid=c.execute("INSERT INTO jobs(game_id,settings,status) VALUES(?,'{}','done')",(gid,)).lastrowid
    payload={'settings':{'level':'deep'},'best':{'depth':15,'cp':0,'mate':None,'pv':['e7e5','g1f3','b8c6']},'alternatives':[]}
    monkeypatch.setattr(training,'select_job',lambda c,g:{'id':jid})
    monkeypatch.setattr(training,'get_analyses',lambda c,j:{2:payload})
    item=historical_study(HistoricalStudy(game_id=gid,ply=1,mode='engine'))['item_id']
    a=start_attempt(item)
    result=answer(a['id'],Answer(uci='e7e5',expected_ply=0,retry=True))
    assert result['answers']==['e7e5','g1f3'] and result['status']=='active'
    assert answer(a['id'],Answer(uci='b8c6',expected_ply=2,retry=True))['status']=='passed'
