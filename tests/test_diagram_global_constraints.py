import pytest
import chess
from chessbuilder.diagram_constraints import reconstruct_labels

def test_reconstruction_recovers_kings_only_from_supported_alternatives():
    expected=chess.Board("r6r/1pp3k1/1b6/p2P1p2/P1N1pn2/2P2PP1/BP5P/4RR1K b - - 0 1")
    assert expected.is_valid()
    matches=[]
    for sq in chess.SQUARES:
        piece=expected.piece_at(sq);label=piece.symbol() if piece else "."
        if sq==chess.G7:
            matches.append({"square":"g7","guess":"n","piece":None,"error":.01,"alternatives":[{"piece":"n","error":.01},{"piece":"k","error":.012}]})
        elif sq==chess.H1:
            matches.append({"square":"h1","guess":"B","piece":None,"error":.01,"alternatives":[{"piece":"B","error":.01},{"piece":"K","error":.012}]})
        else:
            matches.append({"square":chess.square_name(sq),"guess":label,"piece":label,"error":.001,"alternatives":[{"piece":label,"error":.001}]})
    labels=reconstruct_labels(matches,"b")
    assert labels and labels[chess.G7]=="k" and labels[chess.H1]=="K"
    assert all(labels[s]==(expected.piece_at(s).symbol() if expected.piece_at(s) else ".") for s in chess.SQUARES)
    matches[chess.G7]["alternatives"]=[{"piece":"n","error":.01}]
    assert reconstruct_labels(matches,"b") is None

def test_triangle_symbols():
    pytest.importorskip("cv2")
    from PIL import Image,ImageDraw
    from chessbuilder.diagrams import Region,raster_turn_markers
    region=Region(page=1,x=.1,y=.1,width=.5,height=.5)
    image=Image.new("L",(640,640),255);draw=ImageDraw.Draw(image)
    draw.polygon([(394,66),(414,66),(404,85)],fill=0)
    assert raster_turn_markers(image,region)=={"b"}
    draw.polygon([(394,382),(414,382),(404,362)],outline=0,width=2)
    assert raster_turn_markers(image,region)=={"w","b"}
    image=Image.new("L",(640,640),255);draw=ImageDraw.Draw(image)
    draw.polygon([(394,382),(414,382),(404,362)],outline=0,width=2)
    assert raster_turn_markers(image,region)=={"w"}
    image=Image.new("L",(640,640),255)
    assert not raster_turn_markers(image,region)
