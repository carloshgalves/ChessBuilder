import chess

from chessbuilder.db import connect,migrate
from chessbuilder.training import insert_item,now,session_items,training_difficulty


def test_next_item_tracks_results_without_counting_retries_or_skips(tmp_path,monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR',str(tmp_path));migrate()
    with connect() as c:
        for i,(root,difficulty) in enumerate(zip(('a3','b3','c3','d3','e3','f3','g3','h3'),(1300,1400,1500,1550,1600,1700,1500,1500)),1):
            board=chess.Board();board.push_san(root)
            insert_item(c,'lichess',None,None,None,board,'calculation',['mate'],[['a7a6']],{},difficulty,str(i))
    def pick(mode,seen=''):
        return session_items(source='lichess',theme='mate',limit=1,difficulty=mode,seen=seen)[0]
    def finish(item,result,hints=0):
        with connect() as c:
            c.execute('INSERT INTO training_attempts(item_id,started_at,finished_at,correct,hints,status) VALUES(?,?,?,?,?,?)',
                      (item,now(),now(),result,hints,'abandoned' if result is None else 'passed' if result else 'failed'))

    assert [pick(mode)['difficulty'] for mode in ['easy','normal','hard']]==[1300,1400,1500]
    finish(8,1);finish(7,1)
    profile=training_difficulty()['lichess']
    assert profile['samples']==2 and profile['rating']>1550
    assert pick('hard','7,8')['difficulty']==1550
    finish(8,0);finish(3,None)
    assert training_difficulty()['lichess']==profile
    finish(3,1,hints=1)
    assert training_difficulty()['lichess']['rating']<profile['rating']
    assert pick('hard','3,4,7,8')['id'] not in {3,4,7,8}
