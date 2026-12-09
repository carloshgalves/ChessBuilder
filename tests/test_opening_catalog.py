import chess
import pytest
from fastapi import HTTPException
from chessbuilder.db import migrate,connect
from chessbuilder.opening_catalog import CARO_LINES,CatalogPractice,caro,family,Path,SaveLine,position,practice,save
from chessbuilder.repertoire import detail

def test_catalog_legal_and_native():
    data=caro()
    assert len(data["lines"])==len(CARO_LINES)>=10
    for line in data["lines"]:
        assert line["path"][:2]==["e2e4","c7c6"]
        b=chess.Board()
        for move in line["path"]:
            b.push_uci(move)
        assert position(Path(path=line["path"]))["fen"]==b.fen()

def test_save_and_append_without_overwriting_catalog(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    migrate()
    before=caro()
    first=["e2e4","c7c6","d2d4","d7d5","e4e5"]
    rid=save(SaveLine(name="Minha Caro-Kann",path=first))["id"]
    second=first+["c6c5"]
    save(SaveLine(name="Minha Caro-Kann",path=second,repertoire_id=rid))
    data=detail(rid)
    assert "c6c5" in data["nodes"][position(Path(path=first))["key"]]["moves"]
    original=data["pgn"]
    save(SaveLine(name="Minha Caro-Kann",path=second,repertoire_id=rid))
    assert detail(rid)["pgn"]==original
    assert caro()==before
    with pytest.raises(HTTPException):save(SaveLine(name="Inválido",path=["e2e5"]))
    with pytest.raises(HTTPException):save(SaveLine(name="Cor diferente",color="white",path=first,repertoire_id=rid))


def test_practice_selects_only_descendants_of_the_chosen_move_order(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    migrate()
    advance=["e2e4","c7c6","d2d4","d7d5","e4e5"]
    bishop=practice("caro-kann",CatalogPractice(path=[*advance,"c8f5"]))["item_ids"]
    pawn=practice("caro-kann",CatalogPractice(path=[*advance,"c6c5"]))["item_ids"]
    assert len(bishop)==len(pawn)==1 and bishop!=pawn
    assert practice("caro-kann",CatalogPractice(path=advance))["item_ids"]==bishop+pawn
    assert practice("caro-kann",CatalogPractice(line=3))["item_ids"]==bishop
    najdorf=family("sicilian")["lines"][0]["path"]
    assert len(najdorf)==10
    assert len(practice("sicilian",CatalogPractice(path=najdorf))["item_ids"])==1
    with pytest.raises(HTTPException) as exc:
        practice("caro-kann",CatalogPractice(path=["e2e4","c7c5"]))
    assert exc.value.status_code==422
