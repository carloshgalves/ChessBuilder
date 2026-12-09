import io
import threading
from datetime import datetime, timedelta, timezone

import chess
import chess.pgn
import pytest

from chessbuilder import book_batches, books, repetition, training
from chessbuilder.db import connect, migrate
from chessbuilder.importer import parse, store
from chessbuilder.study_themes import engine_motifs
from chessbuilder.thematic_games import find_games, index_batch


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


def test_per_move_clock_renews_only_after_correct_advance_and_expires_on_server():
    with connect() as c:
        training.insert_item(c,"book",None,None,None,chess.Board(),"book_engine",["book"],
                             [["e2e4","e7e5","g1f3"]],{},None)
        item=c.execute("SELECT id FROM training_items").fetchone()[0]
    aid=training.start_attempt(item)["id"]
    clock=training.start_clock(aid,training.PerMoveTime())["clock"]
    assert clock["minutes"]==5
    assert training.start_clock(aid,training.PerMoveTime(minutes=2))["clock"]==clock
    wrong=training.answer(aid,training.Answer(uci="d2d4",expected_ply=0,retry=True))
    assert wrong["feedback"]=="wrong" and wrong["clock"]==clock
    correct=training.answer(aid,training.Answer(uci="e2e4",expected_ply=0))
    assert correct["status"]=="active" and correct["answers"]==["e2e4","e7e5"]
    assert correct["clock"]["deadline"]>clock["deadline"]
    with connect() as c:
        c.execute("UPDATE training_clocks SET deadline=? WHERE attempt_id=?",
                  ((datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat(),aid))
    expired=training.answer(aid,training.Answer(uci="g1f3",expected_ply=2))
    assert expired["status"]=="failed" and expired["clock"]["expired"]==1
    assert expired["answers"]==correct["answers"]


def test_study_search_can_cross_opening_phase_and_distinguish_personal_games():
    master,raw=next(parse('[White "Visitor"]\n[Black "GM Test"]\n[BlackTitle "GM"]\n\n1. f3 e5 2. g4 Qh4# 0-1'))
    assert store(master,raw,source="historical")
    personal,raw=next(parse('[White "Local"]\n[Black "Other"]\n\n1. f3 e5 2. g4 Qh4# 0-1'))
    assert store(personal,raw,source="pgn",username="Local")
    italian,raw=next(parse('[White "Local"]\n[Black "Another"]\n\n1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O *'))
    assert store(italian,raw,source="pgn",username="Local")
    assert index_batch()==3
    assert [g["black"] for g in find_games("opening","mate1")["games"]]==["GM Test"]
    assert [g["white"] for g in find_games("opening","mate1",scope="personal")["games"]]==["Local"]
    assert find_games("any","castling",scope="personal",opening="italian")["total"]==1
    assert find_games("any","castling",scope="personal",opening="sicilian")["total"]==0

    board=chess.Board()
    for san in ("f3","e5","g4"):
        board.push_san(san)
    evidence=engine_motifs(board,{"best":{"depth":15,"pv":["d8h4"],"mate":1},"perspective":"black"},
                           None,{"mate","mate1","one_move"})
    assert set(evidence)=={"mate","mate1","one_move"}
