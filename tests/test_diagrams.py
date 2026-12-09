import pytest
pytest.importorskip("pypdfium2")
np=pytest.importorskip("numpy")
from chessbuilder.diagrams import Region,square,make_templates,classify
import chess

def test_square_orientation():
    assert square(0,"white")==chess.A8 and square(0,"black")==chess.H1

def test_exact_templates_and_abstention():
    b=chess.Board()
    labels={p:i for i,p in enumerate(".PNBRQKpnbrqk")}
    # Distinct synthetic visual fingerprints, one pixel block per class.
    cells=[]
    for i in range(64):
        p=b.piece_at(square(i,"white"))
        v=np.zeros(1024,dtype=np.float32)
        k=labels[p.symbol() if p else "."]
        v[k*64:(k+1)*64]=1
        cells.append(v)
    t=make_templates(cells,b.fen(),"white")
    result=classify(cells,t,"white","w")
    assert result["fen"].split()[0]==b.board_fen()
    assert not result["uncertain"] and not result["approved"]
    cells[0]=np.ones(1024,dtype=np.float32)
    assert "a8" in classify(cells,t,"white","w")["uncertain"]

def test_turn_caption_multilingual_and_ambiguous():
    from chessbuilder.diagrams import caption_turn_markers
    assert caption_turn_markers("32. Pretas jogam")=={"b"}
    assert caption_turn_markers("Negras a jogar")=={"b"}
    assert caption_turn_markers("White to move")=={"w"}
    assert caption_turn_markers("Les noirs jouent")=={"b"}
    assert caption_turn_markers("White to move / Black to move")=={"w","b"}
    assert not caption_turn_markers("Diagram 32")

def test_auto_turn_only_when_legal_side_unique():
    b=chess.Board("4k3/8/8/8/8/8/4R3/4K3 b - - 0 1")
    labels={p:i for i,p in enumerate(".PNBRQKpnbrqk")}
    cells=[]
    for i in range(64):
        piece=b.piece_at(square(i,"white"))
        v=np.zeros(1024,dtype=np.float32)
        k=labels[piece.symbol() if piece else "."]
        v[k*64:(k+1)*64]=1
        cells.append(v)
    # Include both parities and enough classes without depending on a particular book font.
    templates=[]
    for parity in (0,1):
        for label,k in labels.items():
            v=np.zeros(1024,dtype=np.float32);v[k*64:(k+1)*64]=1
            templates.append({"piece":label,"parity":parity,"pixels":v.tolist()})
    result=classify(cells,templates,"white","auto",preview=True)
    assert result["fen"].split()[1]=="b"
    assert result["turn_detected"]=="b" and result["turn_source"]=="legal_position"


@pytest.mark.parametrize(("white", "black", "expected"), [
    ((220, 30), (0, -15), "w"),
    ((240, 210), (10, -210), "b"),
    ((850, 620), (-900, -940), None),
    ((220, 30), (250, 50), None),
])
def test_engine_turn_fallback_requires_one_clear_tactic(monkeypatch, white, black, expected):
    from chessbuilder import books, diagrams

    board = chess.Board("6k1/7p/8/4r3/8/5N2/4B3/4K3 w - - 0 1")
    region = Region(page=1, x=.1, y=.1, width=.5, height=.5)
    monkeypatch.setattr(diagrams, "nearby_caption", lambda *args: "Diagram 1")

    def analyses(positions):
        assert {position.turn for position in positions} == {chess.WHITE, chess.BLACK}
        assert all(position.board_fen() == board.board_fen() for position in positions)
        return [(position, [{"cp": score, "mate": None} for score in (white if position.turn else black)], [])
                for position in positions]

    monkeypatch.setattr(books, "book_position_analyses", analyses)
    result = diagrams.resolve_turn(1, region, None, [], "auto", board=board)
    assert result["turn_detected"] == expected
    assert result["turn_source"] == ("engine" if expected else "unknown")
    assert result["fen"].split()[1] == (expected or "w")


def test_unavailable_engine_leaves_turn_for_review(monkeypatch):
    from chessbuilder import books, diagrams

    monkeypatch.setattr(diagrams, "nearby_caption", lambda *args: "")
    monkeypatch.setattr(books, "executable", lambda: None)
    board = chess.Board()
    region = Region(page=1, x=.1, y=.1, width=.5, height=.5)
    result = diagrams.resolve_turn(1, region, None, [], "auto", board=board)
    assert result["turn_detected"] is None and result["turn_source"] == "unknown"
