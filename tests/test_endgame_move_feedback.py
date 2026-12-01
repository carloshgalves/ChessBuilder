import pytest
from chessbuilder.endgames import move_feedback,store_feedback,latest_feedback,prepare,Start,play_answer
from chessbuilder.training import start_attempt,Answer
from chessbuilder.db import migrate,connect
import chess

@pytest.mark.parametrize("value,expected",[(2,"loss"),(-2,"win"),(0,"draw"),(None,None)])
def test_mover_perspective(value,expected):
    v=None if value is None else {"effective":0 if value==0 else value//2,"wdl":value,"dtz":5,"source":"syzygy"}
    f=move_feedback(v,"Ke2","e1e2",1)
    assert f["outcome"]==expected
    assert f["wdl"]==(None if value is None else -value)

def test_feedback_resumed(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    migrate()
    from chessbuilder import endgames
    monkeypatch.setattr(endgames,"exact_value",lambda b,remote=False:{"effective":1 if b.turn else -1,"wdl":2 if b.turn else -2,"dtz":5,"source":"syzygy"})
    monkeypatch.setattr(endgames,"opponent_move",lambda b,remote=False:next(iter(b.legal_moves)))
    item=prepare(Start(key="queen"))["item_id"]
    attempt=start_attempt(item)
    result=play_answer(attempt["id"],Answer(uci="e3f3",expected_ply=0))
    assert result["move_feedback"]["outcome"]=="win"
    assert result["move_feedback"]["uci"]=="e3f3"
    assert start_attempt(item)["move_feedback"]==result["move_feedback"]
