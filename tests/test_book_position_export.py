import io
import chess
import chess.pgn
import pytest
from fastapi import HTTPException
from chessbuilder.db import migrate,connect
from chessbuilder.books import Import,import_material,candidates,validate_position,PositionReview,export_fen,export_pgn

def test_standalone_export_roundtrip(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    migrate()
    fen="7k/8/8/8/8/4K3/3Q4/8 w - - 0 1"
    mid=import_material(Import(title="Teste",provenance="Original",format="fen",content=fen))["id"]
    cid=candidates(mid)[0]["id"]
    with pytest.raises(HTTPException):export_fen(cid)
    assert validate_position(cid,PositionReview(fen=fen))["status"]=="position"
    assert export_fen(cid)==fen
    game=chess.pgn.read_game(io.StringIO(export_pgn(cid)))
    assert not game.errors and game.board().fen()==fen
    assert candidates(mid)[0]["status"]=="position"
    with connect() as c:assert c.execute("SELECT COUNT(*) FROM training_items").fetchone()[0]==0
    with pytest.raises(HTTPException):validate_position(cid,PositionReview(fen="8/8/8/8/8/8/8/8 w - - 0 1"))
