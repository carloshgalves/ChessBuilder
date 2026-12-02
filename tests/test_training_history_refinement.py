import chess
from chessbuilder.historical_metadata import event_metadata
from chessbuilder import training,diagrams
from chessbuilder.db import connect,migrate

def test_historical_labels_and_years():
    pgn='[Event "Candidates sf3"]\n[Date "1971.??.??"]\n[Site "Denver USA"]\n\n*'
    m=event_metadata("Candidates sf3",pgn,"Fischer, Robert James","Larsen, Bent")
    assert m["year"]=="1971" and m["category"]=="otb" and m["is_match"]
    assert "Semifinal" in m["event"] and "Larsen" in m["event"] and "sf3" not in m["event"]
    assert event_metadata("Titled Tuesday",'[Date "2024.??.??"]\n\n*',"Carlsen","Other")["category"]=="online"
    m=event_metadata("Match",'[Date "1997.??.??"]\n\n*',"Kasparov","Deep Blue")
    assert m["category"]=="other" and m["is_match"]

def test_source_statistics_and_sessions(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    with connect() as c:
        for source in ("personal","historical"):
            board=chess.Board()
            if source=="historical":board.push_san("Nf3");board.push_san("Nf6")
            training.insert_item(c,source,None,None,None,board,"historical_tactics" if source=="historical" else "best_move",["fork"],[["e2e4"]],{"previous_error":"e7e5"} if source=="historical" else {},None,source)
        for item,correct in ((1,1),(2,0)):
            c.execute("INSERT INTO training_attempts(item_id,started_at,finished_at,correct,status) VALUES(?,?,?,?,?)",(item,training.now(),training.now(),correct,"passed" if correct else "failed"))
    assert training.performance(days=30)["attempts"]==2
    assert training.performance(source="personal",days=30)["correct"]==1
    assert training.performance(source="historical",days=30)["incorrect"]==1
    assert [x["source"] for x in training.session_items(source="historical",limit=20)]==["historical"]

def test_detected_regions_create_persistent_drafts(tmp_path,monkeypatch):
    import base64,io
    from pypdf import PdfWriter
    from chessbuilder import books
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    pdf=PdfWriter();pdf.add_blank_page(width=400,height=500);out=io.BytesIO();pdf.write(out)
    mid=books.import_material(books.Import(title="Teste",provenance="local",format="pdf",content=base64.b64encode(out.getvalue()).decode()))["id"]
    monkeypatch.setattr(diagrams,"render",lambda *a:None)
    monkeypatch.setattr(diagrams,"suggest_regions",lambda *a:[{"x":.1,"y":.2,"width":.4,"height":.3,"score":2}])
    first=diagrams.scan_page(mid,1)
    assert first==diagrams.scan_page(mid,1)
    cid=first["candidates"][0]["id"]
    assert diagrams.candidate_region(mid,cid)["region"]["page"]==1
    assert books.candidates(mid)[0]["status"]=="draft"
