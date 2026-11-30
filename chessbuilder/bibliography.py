"""Local bibliographic evidence. Extraction and automatic matching are separate phases."""
import json
import sqlite3
from datetime import datetime, timezone
from typing import Literal
import chess
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from chessbuilder.db import connect

router = APIRouter(prefix="/api/bibliography")
Kind = Literal["comment", "exercise", "solution"]
Method = Literal["manual", "digital", "ocr", "pgn"]
Relation = Literal["before", "after", "position"]

def now():
    return datetime.now(timezone.utc).isoformat()

def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def fail(message, status=422):
    raise HTTPException(status, message)

def board_from(fen):
    try:
        board = chess.Board(fen)
    except ValueError:
        fail("FEN inválida")
    if not board.is_valid() or board.chess960:
        fail("Posição inválida para xadrez ortodoxo")
    return board

def position_key(board):
    # No clocks in a lookup key; do not use it as a complete game-state key.
    return " ".join(board.fen(en_passant="legal").split()[:4])

def push_path(board, tokens):
    result = []
    for token in tokens:
        try:
            move = board.parse_uci(token)
        except ValueError:
            fail("Lance UCI ilegal: " + token)
        if not move or move not in board.legal_moves:
            fail("Lance UCI ilegal: " + token)
        result.append(move.uci())
        board.push(move)
    return result

def get_material(c, mid):
    row = c.execute("SELECT * FROM book_materials WHERE id=?", (mid,)).fetchone()
    if row is None:
        fail("Material inexistente", 404)
    return row

def get_fragment(c, fid):
    row = c.execute("SELECT * FROM book_fragments WHERE id=?", (fid,)).fetchone()
    if row is None:
        fail("Fragmento inexistente", 404)
    return row

def serialize(row):
    result = dict(row)
    for field in ("raw_metadata", "path_uci", "nags", "author_lines"):
        result[field] = json.loads(result[field]) if result[field] is not None else None
    return result

class Source(BaseModel):
    material_id: int = Field(ge=1)
    source_key: str = Field(min_length=1, max_length=300)
    kind: Kind
    page_start: int | None = Field(default=None, ge=1)
    page_end: int | None = Field(default=None, ge=1)
    printed_page: str | None = Field(default=None, max_length=100)
    chapter: str = Field(default="", max_length=200)
    exercise_label: str | None = Field(default=None, min_length=1, max_length=100)
    source_method: Method
    raw_text: str = Field(max_length=100000)
    # A diagram-only exercise can have empty text; its source region lives here.
    raw_metadata: dict = Field(default_factory=dict)

@router.post("/fragments", status_code=201)
def create(body: Source):
    data = body.model_dump()
    if not body.source_key.strip():
        fail("Identificador de origem vazio")
    if body.kind in ("exercise", "solution") and not (body.exercise_label or "").strip():
        fail("Identificador do exercício obrigatório")
    if body.kind != "exercise" and not body.raw_text.strip():
        fail("Texto de origem vazio")
    if len(dump(body.raw_metadata)) > 20000:
        fail("Metadados de origem excedem o limite")
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        material = get_material(c, body.material_id)
        if body.page_end is not None and (body.page_start is None or body.page_end < body.page_start):
            fail("Intervalo de páginas inválido")
        if material["format"] == "pdf":
            if body.page_start is None or (body.page_end or body.page_start) > material["pages"]:
                fail("Informe páginas físicas existentes do PDF")
        data["raw_metadata"] = dump(body.raw_metadata)
        prior = c.execute("SELECT * FROM book_fragments WHERE material_id=? AND source_key=?", (body.material_id,body.source_key)).fetchone()
        if prior is not None:
            if any(prior[k] != v for k,v in data.items()):
                fail("Identificador de origem já usado para outro conteúdo",409)
            return serialize(prior)
        stamp = now()
        cols = list(data) + ["created_at","updated_at"]
        fid = c.execute("INSERT INTO book_fragments("+",".join(cols)+") VALUES("+",".join("?" for _ in cols)+")",(*data.values(),stamp,stamp)).lastrowid
        return serialize(get_fragment(c,fid))

class Approval(BaseModel):
    revision: int = Field(ge=0)
    confirmed: Literal[True]
    corrected_text: str | None = Field(default=None,max_length=100000)
    fen: str | None = Field(default=None,max_length=120)
    game_id: int | None = Field(default=None,ge=1)
    path_uci: list[str] | None = Field(default=None,max_length=1000)
    relation: Relation = "position"
    focus_uci: str | None = Field(default=None,max_length=5)
    nags: list[int] = Field(default_factory=list,max_length=32)
    exercise_id: int | None = Field(default=None,ge=1)
    author_lines: list[list[str]] = Field(default_factory=list,max_length=100)

def resolve_anchor(c, body):
    if body.game_id is not None:
        game = c.execute("SELECT initial_fen FROM games WHERE id=?",(body.game_id,)).fetchone()
        if game is None:
            fail("Partida inexistente",404)
        if body.path_uci is None:
            fail("Informe o caminho desde a posição inicial da partida")
        board = board_from(game["initial_fen"])
        path = push_path(board,body.path_uci)
        if body.fen is not None and board_from(body.fen).fen() != board.fen():
            fail("FEN não corresponde ao caminho da partida")
    else:
        if body.path_uci is not None:
            fail("Caminho requer uma partida de referência")
        if body.fen is None:
            fail("Informe uma posição ou partida de referência")
        board = board_from(body.fen)
        path = None
    focus = body.focus_uci
    if body.relation == "before":
        if not focus:
            fail("Comentário anterior requer o lance comentado")
        focus = push_path(board.copy(),[focus])[0]
    elif body.relation == "after":
        if not path or focus != path[-1]:
            fail("Comentário posterior requer caminho e último lance correspondente")
    elif focus is not None:
        fail("Lance focal exige relação anterior ou posterior")
    return board,path,focus

@router.post("/fragments/{fid}/approve")
def approve(fid: int, body: Approval):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row = get_fragment(c,fid)
        if row["revision"] != body.revision or row["status"] != "draft":
            fail("Fragmento já revisado ou versão desatualizada",409)
        if any(not 0<=n<=255 for n in body.nags):
            fail("NAG fora do intervalo 0–255")
        if row["kind"] != "comment" and (body.relation != "position" or body.focus_uci or body.nags):
            fail("Exercícios e soluções devem referenciar a posição inicial")
        if row["kind"] == "solution":
            if body.exercise_id is None:
                fail("Vincule a solução a um exercício aprovado")
            ex = get_fragment(c,body.exercise_id)
            if ex["kind"] != "exercise" or ex["status"] != "approved":
                fail("O vínculo deve apontar para um exercício aprovado")
            if any(ex[k]!=row[k] for k in ("material_id","chapter","exercise_label")):
                fail("Exercício e solução devem compartilhar edição, capítulo e identificador")
            if body.game_id is not None or body.path_uci is not None:
                fail("A solução herda a referência histórica do exercício")
            board = board_from(ex["fen"])
            if body.fen and board_from(body.fen).fen() != board.fen():
                fail("A solução deve partir da posição do exercício")
            game_id,path,focus = ex["game_id"],json.loads(ex["path_uci"]) if ex["path_uci"] is not None else None,None
            if not body.author_lines:
                fail("Informe ao menos uma linha publicada pelo autor")
            if board.is_game_over():
                fail("Posição do exercício já encerrada")
            lines=[]
            for line in body.author_lines:
                if not line or len(line)>1000:
                    fail("Linha do autor vazia ou acima do limite")
                moves=push_path(board.copy(),line)
                if moves not in lines:
                    lines.append(moves)
        else:
            if body.exercise_id is not None or body.author_lines:
                fail("Soluções devem ser registradas em fragmentos próprios")
            board,path,focus = resolve_anchor(c,body)
            game_id,lines=body.game_id,[]
        try:
            c.execute("""UPDATE book_fragments SET corrected_text=?,fen=?,position_key=?,game_id=?,path_uci=?,
              relation=?,focus_uci=?,nags=?,exercise_id=?,author_lines=?,status='approved',revision=revision+1,updated_at=? WHERE id=?""",
              (body.corrected_text,board.fen(),position_key(board),game_id,dump(path) if path is not None else None,
               body.relation,focus,dump(sorted(set(body.nags))),body.exercise_id,dump(lines),now(),fid))
        except sqlite3.IntegrityError:
            fail("Já existe exercício aprovado com este identificador no capítulo",409)
        return serialize(get_fragment(c,fid))

@router.get("/fragments/{fid}")
def detail(fid:int):
    with connect() as c:
        return serialize(get_fragment(c,fid))

@router.get("/materials/{mid}/fragments")
def listing(mid:int, kind:Kind|None=None, status:Literal["draft","approved"]|None=None,
            limit:int=Query(100,ge=1,le=500),after:int=Query(0,ge=0)):
    with connect() as c:
        get_material(c,mid)
        sql="SELECT * FROM book_fragments WHERE material_id=? AND id>?"
        args=[mid,after]
        if kind:
            sql+=" AND kind=?";args.append(kind)
        if status:
            sql+=" AND status=?";args.append(status)
        return [serialize(r) for r in c.execute(sql+" ORDER BY id LIMIT ?",(*args,limit))]
