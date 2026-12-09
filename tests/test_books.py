import chess
import pytest
from fastapi import HTTPException
from chessbuilder.db import migrate,connect
from chessbuilder.books import Import,import_material,candidates,Review,review,export_fen
from chessbuilder.training import start_attempt,answer,Answer

def test_book_review_gate(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    fen="7k/5Q2/6K1/8/8/8/8/8 w - - 0 1"
    mid=import_material(Import(title="Original",provenance="fixture",format="fen",content=fen))["id"]
    cid=candidates(mid)[0]["id"]
    with pytest.raises(HTTPException):review(cid,Review(fen="8/8/8/8/8/8/8/8 w - - 0 1",author_lines=["Qg7"],mode="author",approved=True))
    r=review(cid,Review(fen=fen,author_lines=["Qg7#"],mode="author"))
    assert not r["approved"]
    with connect() as c:assert c.execute("SELECT COUNT(*) FROM training_items").fetchone()[0]==0
    r=review(cid,Review(fen=fen,author_lines=["Qg7#"],mode="author",approved=True))
    assert export_fen(cid)==fen
    a=start_attempt(r["item_id"])
    assert answer(a["id"],Answer(uci="f7g7",expected_ply=0))["correct"]==1


def test_automatic_book_solution_uses_printed_reference_and_plays_to_mark(tmp_path, monkeypatch):
    from chessbuilder import books
    from chessbuilder.training import hint

    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    with connect() as c:
        mid = c.execute("""INSERT INTO book_materials(title,provenance,format,digest,pages)
                           VALUES('Teste','Local','pdf','book-with-solutions',5)""").lastrowid
        c.executemany("INSERT INTO book_pages VALUES(?,?,?)", [
            (mid, 2, "1\nSolutions page 4"),
            (mid, 3, "2\n17. Another chapter\n1. d4 d5 ✓"),
            (mid, 5, "4\n17. Illustration\n1. e4 e5 2. ♘f3 ♞c6 ✓ 3. Bb5"),
        ])
    cid = books.add_candidate(mid, books.Draft(label="17", page=2))["id"]
    monkeypatch.setattr(books, "engine_lines", lambda *_: pytest.fail("The author line takes priority"))
    result = review(cid, Review(fen=chess.STARTING_FEN, mode="auto", approved=True))
    assert result["author_lines"] == [["e2e4", "e7e5", "g1f3", "b8c6"]]

    attempt = start_attempt(result["item_id"])
    assert "solutions" not in attempt and "solution_page" not in attempt
    first = answer(attempt["id"], Answer(uci="e2e4", expected_ply=0))
    assert first["status"] == "active" and first["answers"] == ["e2e4", "e7e5"]
    assert first["last_move"] == "e7e5" and hint(attempt["id"])["from"] == "g1"
    final = answer(attempt["id"], Answer(uci="g1f3", expected_ply=2))
    assert final["status"] == "passed" and final["answers"][-1] == "b8c6"
    assert final["solution_page"] == 5 and final["solution_source"] == "author"
    assert final["completion_reason"] == "Fim da variante indicada pelo livro."


@pytest.mark.parametrize(("rank7", "ending"), [("8", "material"), ("p7", "equality")])
def test_stockfish_fallback_extends_legacy_training_until_the_exchange(tmp_path, monkeypatch, rank7, ending):
    from chessbuilder.book_lines import BOOK_ENDINGS
    from chessbuilder.training import insert_item

    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    board = chess.Board(f"3r2k1/{rank7}/8/3q4/4P3/8/3Q4/4K3 w - - 0 1")
    pv = ["d2d5", "d8d5", "e4d5", "g8f7", "e1e2"]
    with connect() as c:
        insert_item(c, "book", None, None, None, board, "book_engine", [],
                    [[pv[0]]], {"mode": "engine", "engine_lines": [pv]}, None, "legacy-book")
        item_id = c.execute("SELECT id FROM training_items WHERE item_key='legacy-book'").fetchone()[0]

    attempt = start_attempt(item_id)
    first = answer(attempt["id"], Answer(uci=pv[0], expected_ply=0))
    assert first["status"] == "active" and first["answers"] == pv[:2]
    final = answer(attempt["id"], Answer(uci=pv[2], expected_ply=2))
    assert final["status"] == "passed" and final["answers"] == pv[:3]
    assert final["solutions"] == [pv[:3]] and final["completion_reason"] == BOOK_ENDINGS[ending]


def test_solution_page_ocr_follows_a_reference_without_manual_page(tmp_path, monkeypatch):
    from chessbuilder import books
    from chessbuilder.book_solutions import find_book_solution

    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    with connect() as c:
        mid = c.execute("""INSERT INTO book_materials(title,provenance,format,digest,pages)
                           VALUES('Teste','Local','pdf','scanned-solutions',3)""").lastrowid
        c.executemany("INSERT INTO book_pages VALUES(?,?,?)", [
            (mid, 1, "Respostas na página 3"), (mid, 2, "Texto introdutório"), (mid, 3, ""),
        ])
    cid = books.add_candidate(mid, books.Draft(label="9", page=1))["id"]
    monkeypatch.setattr(books.shutil, "which", lambda name: "tesseract" if name == "tesseract" else None)
    calls = []

    def read_page(material_id, page):
        assert material_id == mid
        calls.append(page)
        return {"ocr_text": "9. A. Silva — B. Costa\n1. e4 e5 2. Nf3"}

    monkeypatch.setattr(books, "ocr_page", read_page)
    with connect() as c:
        row = books.candidate(c, cid)
    assert find_book_solution(row, chess.Board()) == (3, [["e2e4", "e7e5", "g1f3"]])
    assert calls == [3]
