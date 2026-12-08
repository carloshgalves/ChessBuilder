import chess
from chessbuilder.db import migrate,connect
from chessbuilder.training import start_attempt,answer,Answer
from chessbuilder.endgames import prepare,Start
from chessbuilder.opening_catalog import practice,CatalogPractice

def test_native_opening_practice_retries(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    ids=practice("caro-kann",CatalogPractice(line=0,color="black"))["item_ids"]
    a=start_attempt(ids[0]);assert a["item"]["turn"]=="black"
    assert a["last_move"]=="e2e4"
    wrong=answer(a["id"],Answer(uci="e7e5",expected_ply=0,retry=True))
    assert wrong["fen"]==a["fen"] and wrong["status"]=="active"
    assert wrong["mistakes"][0]["uci"]=="e7e5"
    right=answer(a["id"],Answer(uci="c7c6",expected_ply=0,retry=True))
    assert right["answers"][0]=="c7c6"

def test_endgame_retry_on_exact_downgrade(tmp_path,monkeypatch):
    from chessbuilder import endgames
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    monkeypatch.setattr(endgames,"exact_value",lambda b,remote=False:{"effective":1 if b.turn else 0,"wdl":2 if b.turn else 0,"dtz":1,"source":"fixture"})
    def no_reply(*args):raise AssertionError("Wrong move must not advance or request an opponent reply")
    monkeypatch.setattr(endgames,"opponent_move",no_reply)
    a=start_attempt(prepare(Start(key="queen"))["item_id"])
    wrong=answer(a["id"],Answer(uci="e3f3",expected_ply=0,retry=True))
    assert wrong["status"]=="active" and wrong["fen"]==a["fen"]
    assert wrong["move_feedback"]["outcome"]=="draw"
    assert wrong["mistakes"][0]["uci"]=="e3f3"

def test_fill_page_saves_review_draft_not_exercise(tmp_path,monkeypatch):
    from chessbuilder import diagrams,books
    import base64,io
    from pypdf import PdfWriter
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    pdf=PdfWriter();pdf.add_blank_page(width=400,height=500);out=io.BytesIO();pdf.write(out)
    mid=books.import_material(books.Import(title="Teste",provenance="local",format="pdf",content=base64.b64encode(out.getvalue()).decode()))["id"]
    monkeypatch.setattr(diagrams,"render",lambda *a:None)
    monkeypatch.setattr(diagrams,"suggest_regions",lambda *a:[{"x":.1,"y":.2,"width":.4,"height":.3,"score":2}])
    monkeypatch.setattr(diagrams,"generic_templates",lambda:[])
    monkeypatch.setattr(diagrams,"extract_cells",lambda *a:[])
    monkeypatch.setattr(diagrams,"classify",lambda *a,**kw:{
        "fen":chess.STARTING_FEN,"uncertain":["a8"],"legal_shape":True,"approved":False,"matches":[],
        "turn_detected":None,"turn_source":"unknown","valid_turns":["w","b"],
    })
    diagrams.fill_page(mid,1,diagrams.AutoFill())
    row=books.candidates(mid)[0]
    assert row["fen"]==chess.STARTING_FEN and row["status"]=="draft" and "a8" in row["note"]
    assert not row["item_id"]
    assert books.generate_reviewed(mid)["item_ids"]==[]


def test_generate_reviewed_preserves_the_confirmed_turn(tmp_path, monkeypatch):
    from chessbuilder import books

    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()
    fen = "7k/8/8/8/8/4K3/3Q4/8 b - - 0 1"
    mid = books.import_material(books.Import(title="Teste", provenance="local", format="fen", content=fen))["id"]
    cid = books.candidates(mid)[0]["id"]
    books.validate_position(cid, books.PositionReview(fen=fen))

    def analyse(board, automatic=False):
        assert board.turn == chess.BLACK and not automatic
        return board, [{"pv": ["h8h7"], "cp": -900}]

    monkeypatch.setattr(books, "engine_book_position", analyse)
    result = books.generate_reviewed(mid)
    assert len(result["item_ids"]) == 1 and not result["errors"]
    assert books.export_fen(cid) == fen
