import base64
import io
from types import SimpleNamespace
import pytest
from pypdf import PdfWriter
from chessbuilder.db import migrate
from chessbuilder import books,diagrams

def test_pdf_blank_page_ocr_cache(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path));migrate()
    pdf=PdfWriter();pdf.add_blank_page(width=400,height=500);out=io.BytesIO();pdf.write(out)
    r=books.import_material(books.Import(title="Sintético",provenance="Teste",format="pdf",content=base64.b64encode(out.getvalue()).decode()))
    assert r["pages"]==1 and r["pages_without_text"]==1
    assert books.page_text(r["id"],1)["needs_ocr"]
    class Image:
        def save(self,out,format):out.write(b"mock-png")
    monkeypatch.setattr(diagrams,"render",lambda mid,page:Image())
    monkeypatch.setattr(books.shutil,"which",lambda name:"tesseract")
    calls=[]
    def fake_run(args,**kw):
        calls.append(args)
        return SimpleNamespace(stdout="List of available languages\neng\npor\n" if "--list-langs" in args else b"1. e4 e5")
    monkeypatch.setattr(books.subprocess,"run",fake_run)
    first=books.ocr_page(r["id"],1)
    assert first["ocr_text"]=="1. e4 e5" and not first["cached"]
    assert books.ocr_page(r["id"],1)["cached"] and len(calls)==2
    page=books.page_text(r["id"],1)
    assert page["text"]=="" and page["ocr_text"]=="1. e4 e5"

def test_diagram_candidate_search_synthetic():
    pytest.importorskip("cv2")
    from PIL import Image,ImageDraw
    image=Image.new("L",(600,800),255);draw=ImageDraw.Draw(image)
    for r in range(8):
        for c in range(8):
            x=100+c*40;y=150+r*40
            draw.rectangle((x,y,x+39,y+39),fill=60 if (r+c)%2 else 220)
    regions=diagrams.suggest_regions(image)
    assert any(abs(r["x"]-100/600)<.05 and abs(r["y"]-150/800)<.05 and abs(r["width"]-320/600)<.05 for r in regions)
