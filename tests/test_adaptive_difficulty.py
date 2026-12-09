import chess
import pytest
from fastapi import HTTPException

from chessbuilder.db import connect,migrate
from chessbuilder.training import Answer,TacticsSelection,answer,insert_item,next_tactic,now,session_items,start_attempt,training_difficulty


def test_next_tactic_stays_within_selected_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    with connect() as c:
        for source, move, kind in (
            ("personal", "a3", "calculation"),
            ("historical", "b3", "historical_tactics"),
            ("lichess", "c3", "calculation"),
            ("book", "d3", "calculation"),
        ):
            board = chess.Board()
            board.push_san(move)
            insert_item(c,source,None,None,None,board,kind,["fork"],[["a7a6"]],
                        {"previous_error": "b2b3"} if source == "historical" else {},None)

    sources = ["personal", "historical"]
    for source in sources:
        item = next_tactic(TacticsSelection(sources=[source]))
        assert item["source"] == source

    first = next_tactic(TacticsSelection(sources=sources))
    attempt = start_attempt(first["id"])
    answer(attempt["id"],Answer(uci="a7a6",expected_ply=0))
    second = next_tactic(TacticsSelection(sources=sources,seen=[first["id"]],after=attempt["id"]))
    assert {first["source"], second["source"]} == set(sources)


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
    assert pick('hard','7,8')['difficulty']==1600
    finish(8,0);finish(3,None)
    assert training_difficulty()['lichess']==profile
    finish(3,1,hints=1)
    assert training_difficulty()['lichess']['rating']<profile['rating']
    assert pick('hard','3,4,7,8')['id'] not in {3,4,7,8}


@pytest.mark.parametrize("result,expected_range", [
    ("fast", (1500, 1600)),
    ("slow", (1500, 1550)),
    ("partial", (1450, 1500)),
    ("wrong", (1400, 1460)),
])
def test_next_tactic_uses_line_progress_and_time(tmp_path, monkeypatch, result, expected_range):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    with connect() as c:
        board=chess.Board()
        insert_item(c,"lichess",None,None,None,board,"calculation",["fork"],
                    [["e2e4","e7e5","g1f3"]],{},1500,"rated")
        insert_item(c,"lichess",None,None,None,board,"calculation",["fork"],
                    [["e2e4","e7e5","g1f3"]],{},1500,"duplicate")
        board.push_san("e4")
        insert_item(c,"lichess",None,None,None,board,"calculation",["fork"],[["e7e5"]],{},1500,"next")
        insert_item(c,"lichess",None,None,None,board,"calculation",["pin"],[["c7c5"]],{},1500,"other-theme")
    attempt=start_attempt(1)
    # A session can continue after more than 200 exercises. The latest result
    # must be final, and its position cannot be presented again under another ID.
    filters=TacticsSelection(source="lichess",theme="fork",phase_name="opening",difficulty="hard",
                             seen=[*range(500,750),1],after=attempt["id"])
    with pytest.raises(HTTPException) as active:
        next_tactic(filters)
    assert active.value.status_code==409
    if result=="slow":
        with connect() as c:
            c.execute("UPDATE training_attempts SET started_at='2020-01-01T00:00:00+00:00' WHERE id=?", (attempt["id"],))
    if result!="wrong":
        state=answer(attempt["id"],Answer(uci="e2e4",expected_ply=0))
        assert state["status"]=="active"
        answer(attempt["id"],Answer(uci="g1f3" if result!="partial" else "d2d3",expected_ply=2))
    else:
        answer(attempt["id"],Answer(uci="d2d4",expected_ply=0))
    following=next_tactic(filters)
    assert following["id"]==3
    assert following["adaptive"]["samples"]==1
    assert expected_range[0]<following["adaptive"]["rating"]<expected_range[1]
    assert next_tactic(filters)["adaptive"]==following["adaptive"]
    rated=pick_previously_seen(1)
    assert (rated["adaptive"]["puzzle"]<1500)==(result in ("fast","slow"))
    assert rated["adaptive"]["puzzle"]!=1500


def pick_previously_seen(item):
    other_ids=",".join(str(i) for i in range(1,5) if i!=item and i!=2)
    return session_items(source="lichess",theme="fork",limit=1,difficulty="hard",seen=other_ids)[0]
