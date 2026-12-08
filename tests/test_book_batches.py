import io
import threading

import chess
import chess.pgn
import pytest

from chessbuilder import book_batches, books, repetition
from chessbuilder.db import connect, migrate

@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()


def test_book_batch_decides_side_publishes_collection_and_exports(monkeypatch):
    original = "7k/8/8/8/8/4K3/3Q4/8 b - - 0 1"
    mid = books.import_material(books.Import(title="Teste",provenance="Local",format="fen",content=original))["id"]
    cid = books.candidates(mid)[0]["id"]

    def choose(board,automatic):
        assert automatic and board.fen()==original
        board.turn=chess.WHITE
        return board,[{"pv":["d2d7"],"cp":900}]

    monkeypatch.setattr(books,"engine_book_position",choose)
    batch=book_batches.create_batch(mid,book_batches.Batch(name="Lote de teste",candidate_id=cid))
    assert book_batches.run_next_batch(threading.Event())
    assert not book_batches.run_next_batch(threading.Event())
    complete=book_batches.list_batches(mid)[0]
    assert complete["status"]=="done" and not complete["errors"]
    collection,=repetition.collections()
    assert collection["id"]==complete["collection_id"] and collection["item_ids"]==complete["item_ids"]
    assert len(collection["item_ids"])==1
    expected=original.replace(" b "," w ")
    assert book_batches.download(mid,batch["id"],"fen").body.decode().strip()==expected
    pgn=chess.pgn.read_game(io.StringIO(book_batches.download(mid,batch["id"],"pgn").body.decode()))
    assert not pgn.errors and pgn.board().fen()==expected
    assert [m.uci() for m in pgn.mainline_moves()]==["d2d7"]


@pytest.mark.parametrize("detected", ["b", None])
def test_book_batch_requires_and_keeps_the_side_read_from_a_pdf_diagram(monkeypatch, detected):
    fen = "7k/8/8/8/8/4K3/3Q4/8 b - - 0 1"
    with connect() as c:
        mid = c.execute(
            "INSERT INTO book_materials(title,provenance,format,digest,pages) VALUES(?,?,'pdf',?,1)",
            ("Teste", "Local", "diagram-pdf"),
        ).lastrowid
    cid = books.add_candidate(mid, books.Draft(label="1", page=1))["id"]
    with connect() as c:
        c.execute("UPDATE book_candidates SET fen=? WHERE id=?", (fen, cid))
    proposal = {"id": cid, "fen": fen, "legal_shape": True, "uncertain": [],
                "valid_turns": ["w", "b"], "turn_detected": detected,
                "turn_source": "symbol" if detected else "unknown"}
    monkeypatch.setattr(book_batches.diagrams, "fill_page",
                        lambda *args: {"candidates": [proposal]})

    def analyse(board, automatic=False):
        assert detected is not None
        assert board.turn == chess.BLACK and not automatic
        return board, [{"pv": ["h8h7"], "cp": -900}]

    monkeypatch.setattr(books, "engine_book_position", analyse)
    batch = book_batches.create_batch(mid, book_batches.Batch(name="PDF", first_page=1, last_page=1))
    assert book_batches.run_next_batch(threading.Event())
    result = book_batches.list_batches(mid)[0]
    if detected:
        assert not result["errors"]
        assert book_batches.download(mid, batch["id"], "fen").body.decode().strip() == fen
    else:
        assert not result["item_ids"]
        assert "Confirme o lado a jogar" in result["errors"][0]["message"]
