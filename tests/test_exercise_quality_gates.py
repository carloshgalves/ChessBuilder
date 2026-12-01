import chess
import pytest
from fastapi import HTTPException
from chessbuilder.db import connect,migrate
from chessbuilder import training,repetition,endgames

@pytest.fixture
def local(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()

def test_legacy_historical_opening_excluded_from_reviews(local):
    with connect() as c:
        training.insert_item(c,"historical",None,None,None,chess.Board(),"historical_master",["historical"],[["e2e4"]],{},None,"bad")
        b=chess.Board();b.push_san("e4");b.push_san("e5")
        training.insert_item(c,"historical",None,None,None,b,"historical_tactics",["fork"],[["g1f3"]],{"previous_error":"e7e5"},None,"good")
    assert [r["id"] for r in repetition.due(limit=50)]==[2]
    assert [r["id"] for r in training.session_items(limit=50)]==[2]
    # Explicit historical study remains available, but automatic queues exclude it.
    assert training.start_attempt(1)["status"]=="active"

def test_stale_personal_puzzle_is_quarantined_not_graded(local,monkeypatch):
    with connect() as c:
        b=chess.Board();b.push_san("e4");b.push_san("e5")
        training.insert_item(c,"personal",None,None,None,b,"best_move",["fork"],[["g1f3"]],{"played":"a2a3"},None,"stale")
    a=training.start_attempt(1)
    def drift(*args):raise HTTPException(409,"A avaliação da posição mudou; regenere o exercício")
    monkeypatch.setattr(training,"judge_alternative",drift)
    x=training.answer(a["id"],training.Answer(uci="d2d4",expected_ply=0,retry=True))
    assert x["feedback"]=="invalid" and x["correct"] is None and x["status"]=="abandoned"
    assert training.performance(days=30)["attempts"]==0
    assert repetition.due(limit=50)==[]

def test_defensive_goal_finishes_after_last_pawn_captured(local,monkeypatch):
    b=chess.Board("8/4k3/2b1P3/8/1B3K2/8/8/8 b - - 0 4")
    assert b.is_valid() and chess.Move.from_uci("e7e6") in b.legal_moves
    with connect() as c:
        training.insert_item(c,"endgame",None,None,None,b,"endgame_draw",["bishops"],[],{"goal":"draw","theory":"Neutralize o peão","remote":False},None,"defense")
    monkeypatch.setattr(endgames,"exact_value",lambda *args:None)
    def no_reply(*args):raise AssertionError("Defensive target reached; no further move needed")
    monkeypatch.setattr(endgames,"opponent_move",no_reply)
    a=training.start_attempt(1)
    x=training.answer(a["id"],training.Answer(uci="e7e6",expected_ply=0,retry=True))
    assert x["status"]=="passed" and x["correct"]==1 and x["completion_reason"]
