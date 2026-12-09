import base64
import io
from types import SimpleNamespace
import pytest
from pypdf import PdfWriter
from chessbuilder.db import connect, migrate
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


def _pdf_with_merida_text(rows, marker=None):
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject

    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)

    def dictionary(**values):
        return DictionaryObject({NameObject('/' + key): NameObject('/' + value) if isinstance(value, str) else value
                                 for key, value in values.items()})

    def stream(data):
        obj = DecodedStreamObject()
        obj.set_data(data)
        return writer._add_object(obj)

    def unicode_map(mapping):
        entries = ''.join(f'<{source:02x}> <{target:04x}>\n' for source, target in mapping.items())
        cmap = '/CIDInit /ProcSet findresource begin 12 dict begin begincmap '
        cmap += f'1 begincodespacerange <00> <ff> endcodespacerange\n{len(mapping)} beginbfchar\n'
        return stream((cmap + entries + 'endbfchar endcmap CMapName currentdict /CMap defineresource pop end end').encode())

    rows = ['1222222223', *('5' + row for row in rows)]
    chars = sorted(set(''.join(rows)))
    cmap = unicode_map({ord(ch): ord(ch) if ch == ' ' else 0xf000 + ord(ch) for ch in chars})
    desc = dictionary(Type='FontDescriptor', FontName='Chess-Merida-Regular', Ascent=NumberObject(1000),
                      Descent=NumberObject(0), Flags=NumberObject(33), FontBBox=ArrayObject(list(map(NumberObject, [0, 0, 1000, 1000]))))
    font = dictionary(Type='Font', Subtype='TrueType', BaseFont='Chess-Merida-Regular',
                      FontDescriptor=writer._add_object(desc), Encoding='WinAnsiEncoding', FirstChar=NumberObject(32),
                      LastChar=NumberObject(126), Widths=ArrayObject([NumberObject(1000)] * 95), ToUnicode=cmap)
    page[NameObject('/Resources')] = dictionary(Font=dictionary(F=writer._add_object(font)))
    moves = ' Tj T* '.join(f'<{row.encode().hex()}>' for row in rows)
    contents = f'BT /F 18 Tf 10 172 Td 18 TL {moves} Tj ET'
    if marker:
        encoded, y = (0x71, 158) if marker == 'b' else (0x72, 30)
        marker_font = dictionary(Type='Font', Subtype='Type1', BaseFont='Wingdings3',
                                 Encoding='WinAnsiEncoding', ToUnicode=unicode_map({encoded: 0xf000 + encoded}))
        page['/Resources']['/Font'][NameObject('/F2')] = writer._add_object(marker_font)
        contents += f' BT /F2 12 Tf 177 {y} Td <{encoded:02x}> Tj ET'
    page[NameObject('/Contents')] = stream(contents.encode())
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


@pytest.mark.parametrize('marker', ['w', 'b'])
def test_pdf_turn_glyph_applies_to_the_draft_and_manual_crop(tmp_path, monkeypatch, marker):
    pytest.importorskip('pypdfium2')
    pytest.importorskip('numpy')
    pytest.importorskip('PIL')
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path))
    migrate()
    raw = _pdf_with_merida_text(['t+ +l+ T', '+o+o+o+o', ' + + + +', '+ + + + ',
                                 ' + + + +', '+ + + + ', 'p+p+p+p+', '+ + K + '], marker)
    mid = books.import_material(books.Import(title='Sintético', provenance='Teste', format='pdf',
                                               content=base64.b64encode(raw).decode()))['id']
    monkeypatch.setattr(diagrams, 'suggest_regions', lambda image: [])
    monkeypatch.setattr(diagrams, 'raster_turn_markers', lambda *args: pytest.fail('Read the PDF glyph directly'))
    monkeypatch.setattr(diagrams, 'infer_book_turn', lambda *args: pytest.fail('Use the explicit book marker'))
    result, = diagrams.fill_page(mid, 1, diagrams.AutoFill())['candidates']
    assert result['turn_detected'] == result['fen'].split()[1] == marker
    assert result['turn_source'] == 'symbol'

    crop = diagrams.candidate_region(mid, result['id'])['region']
    monkeypatch.setattr(diagrams, 'render', lambda *args: pytest.fail('Digital crop needs no rendering'))
    body = diagrams.Recognize(region=diagrams.Region(**crop), candidate_id=result['id'], turn='auto')
    detected = diagrams.recognize(mid, body)
    assert detected['fen'] == result['fen'] and detected['turn_source'] == 'symbol'
    manual = diagrams.recognize(mid, body.model_copy(update={'turn': 'w' if marker == 'b' else 'b'}))
    assert manual['turn_source'] == 'manual' and manual['turn_detected'] != marker
    opposite_caption = 'White to move' if marker == 'b' else 'Black to move'
    monkeypatch.setattr(diagrams, 'nearby_caption', lambda *args: opposite_caption)
    conflicting = diagrams.recognize(mid, body)
    assert conflicting['turn_detected'] is None and conflicting['turn_source'] == 'caption_conflict'


def test_merida_pdf_recovers_pieces_in_page_fill_and_manual_recognition(tmp_path, monkeypatch):
    pytest.importorskip('pypdfium2')
    pytest.importorskip('numpy')
    pytest.importorskip('PIL')
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path))
    migrate()
    raw = _pdf_with_merida_text(['t+ +l+ T', '+o+o+o+o', ' + + + +', '+ + + + ',
                                 ' + + + +', '+ + + + ', 'p+p+p+p+', '+ + K + '])
    mat = books.import_material(books.Import(title='Sintético', provenance='Teste', format='pdf',
                                               content=base64.b64encode(raw).decode()))
    monkeypatch.setattr(diagrams, 'suggest_regions', lambda image: [])
    monkeypatch.setattr(diagrams, 'generic_templates', lambda: pytest.fail('Digital pieces should bypass raster matching'))
    mid = mat['id']
    result, = diagrams.fill_page(mid, 1, diagrams.AutoFill(turn='b'))['candidates']
    expected = 'r3k2r/1p1p1p1p/8/8/8/8/P1P1P1P1/4K3 b - - 0 1'
    assert result['fen'] == expected and result['legal_shape'] and not result['uncertain']
    saved, = books.candidates(mid)
    assert saved['fen'] == expected and saved['status'] == 'draft' and saved['item_id'] is None
    crop = diagrams.candidate_region(mid, saved['id'])['region']
    assert crop == {'page': 1, 'x': pytest.approx(.14), 'y': pytest.approx(.14),
                    'width': pytest.approx(.72), 'height': pytest.approx(.72), 'orientation': 'white'}
    manual = diagrams.recognize(mid, diagrams.Recognize(region=diagrams.Region(**crop),
                                                       candidate_id=saved['id'], turn='w'))
    assert manual['fen'] == expected.replace(' b ', ' w ')
    assert books.candidates(mid)[0]['fen'] == expected

    with connect() as connection:
        connection.execute("UPDATE book_candidates SET fen=?, note=? WHERE id=?",
                           ('8/8/8/8/8/8/8/8 w - - 0 1', 'Prévia automática', saved['id']))
    diagrams.fill_page(mid, 1, diagrams.AutoFill(turn='b'))
    assert [(row['id'], row['fen']) for row in books.candidates(mid)] == [(saved['id'], expected)]
    books.validate_position(saved['id'], books.PositionReview(fen=manual['fen']))
    diagrams.fill_page(mid, 1, diagrams.AutoFill(turn='b'))
    assert [(row['status'], row['fen']) for row in books.candidates(mid)] == [('position', manual['fen'])]
