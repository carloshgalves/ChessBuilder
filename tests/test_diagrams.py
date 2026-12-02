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
    from chessbuilder.diagrams import caption_turn
    assert caption_turn("32. Pretas jogam")=="b"
    assert caption_turn("White to move")=="w"
    assert caption_turn("Les noirs jouent")=="b"
    assert caption_turn("White to move / Black to move") is None
    assert caption_turn("Diagram 32") is None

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
