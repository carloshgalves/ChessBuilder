import pytest
import chess
from fastapi import HTTPException
from chessbuilder.db import connect, migrate
from chessbuilder import bibliography as bib

@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    migrate()
    with connect() as c:
        c.execute("INSERT INTO book_materials(id,title,provenance,format,digest,pages) VALUES(1,'Livro','Edição de teste','pdf','a',1200)")
        c.execute("INSERT INTO book_materials(id,title,provenance,format,digest,pages) VALUES(2,'Outra edição','Edição de teste','pdf','b',1200)")
        c.execute("INSERT INTO games(id,source,external_id,white,black,result,initial_fen,pgn) VALUES(1,'historical','test','A','B','*',?,?)",(chess.STARTING_FEN,"1. e4 e5 *"))
    return tmp_path

def fragment(kind="comment", key="p10:1", **kwargs):
    fields=dict(material_id=1,source_key=key,kind=kind,page_start=10,source_method="digital",raw_text="Texto original")
    fields.update(kwargs)
    return bib.create(bib.Source(**fields))

def approve(row, **kwargs):
    return bib.approve(row["id"],bib.Approval(revision=row["revision"],confirmed=True,**kwargs))

def reject(fn,status=422):
    with pytest.raises(HTTPException) as exc:
        fn()
    assert exc.value.status_code==status

def test_comment_preserves_source_and_variant(library):
    r=fragment()
    assert r["status"]=="draft" and r["fen"] is None
    assert fragment()["id"]==r["id"]
    reject(lambda:fragment(raw_text="Outro texto"),409)
    result=approve(r,corrected_text="Texto revisado",game_id=1,path_uci=["e2e4","c7c5"],relation="after",focus_uci="c7c5",nags=[1,1])
    assert result["raw_text"]=="Texto original" and result["corrected_text"]=="Texto revisado"
    assert result["path_uci"]==["e2e4","c7c5"] and result["nags"]==[1]
    assert result["fen"].split()[1]=="w"
    reject(lambda:approve(r,fen=chess.STARTING_FEN),409)
    assert bib.detail(r["id"])==result

def test_independent_solution_join_and_legal_validation(library):
    solution=fragment("solution","p1193:1",page_start=1193,chapter="A",exercise_label="1",raw_text="1. e4")
    assert solution["exercise_id"] is None
    ex=fragment("exercise","p10:diagram1",chapter="A",exercise_label="1",raw_text="")
    reject(lambda:approve(solution,exercise_id=ex["id"],author_lines=[["e2e4"]]))
    ex=approve(ex,fen=chess.STARTING_FEN)
    reject(lambda:approve(solution,exercise_id=ex["id"],author_lines=[["e2e5"]]))
    other=approve(fragment("exercise","other",material_id=2,chapter="A",exercise_label="1"),fen=chess.STARTING_FEN)
    reject(lambda:approve(solution,exercise_id=other["id"],author_lines=[["e2e4"]]))
    result=approve(solution,exercise_id=ex["id"],author_lines=[["d2d4"],["e2e4"],["d2d4"]])
    assert result["page_start"]==1193 and result["author_lines"]==[["d2d4"],["e2e4"]]
    assert result["position_key"]==ex["position_key"]
    reject(lambda:approve(fragment("exercise","duplicate",chapter="A",exercise_label="1"),fen=chess.STARTING_FEN),409)
    second=approve(fragment("exercise","other-chapter",chapter="B",exercise_label="1"),fen=chess.STARTING_FEN)
    assert second["id"]!=ex["id"]

def test_anchor_conflicts_and_exact_keys(library):
    r=fragment()
    reject(lambda:approve(r,game_id=1,path_uci=["e2e5"]))
    reject(lambda:approve(r,game_id=1,path_uci=["e2e4"],fen=chess.STARTING_FEN))
    reject(lambda:approve(r,game_id=1,path_uci=["e2e4"],relation="after",focus_uci="d2d4"))
    reject(lambda:approve(r,fen=chess.STARTING_FEN,relation="before",focus_uci="e7e5"))
    result=approve(r,fen=chess.STARTING_FEN,relation="before",focus_uci="e2e4")
    assert result["focus_uci"]=="e2e4"
    b=chess.Board()
    k=bib.position_key(b)
    b.halfmove_clock=12;b.fullmove_number=45
    assert bib.position_key(b)==k
    b.castling_rights=0
    assert bib.position_key(b)!=k

def test_page_range_pagination_and_migration(library):
    reject(lambda:fragment(page_start=1201))
    reject(lambda:fragment(page_start=10,page_end=9))
    first=fragment()
    second=fragment(key="p11:1",page_start=11)
    migrate()
    assert bib.listing(1,limit=1,after=first["id"])==[second]
    with connect() as c:
        assert c.execute("PRAGMA user_version").fetchone()[0]>=12
        assert c.execute("SELECT COUNT(*) FROM book_materials").fetchone()[0]==2
        assert c.execute("SELECT COUNT(*) FROM book_fragments").fetchone()[0]==2
