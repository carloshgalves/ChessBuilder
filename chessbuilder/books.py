"""Review-first ingestion of privately held study materials."""
import base64
import hashlib
import io
import logging
import json
import re
import shutil
import subprocess
from pathlib import Path
import chess
import chess.engine
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import FileResponse,PlainTextResponse
from pydantic import BaseModel,Field
from chessbuilder.book_lines import engine_exercise_lines, playable_lines
from chessbuilder.db import connect,db_path
from chessbuilder.importer import parse
from chessbuilder.training import insert_item,digest,equivalent,ADJUDICATION_LOCK
from chessbuilder.engine import executable,serialize
from chessbuilder.tactics import legal_line

router=APIRouter(prefix="/api/books")
FEN_RE=re.compile(r"(?<!\S)(?:[prnbqkPRNBQK1-8]+/){7}[prnbqkPRNBQK1-8]+ [wb] (?:-|[KQkq]+) (?:-|[a-h][36]) \d+ \d+(?!\S)")
def folder():
    root=db_path().parent/"books";root.mkdir(mode=0o700,parents=True,exist_ok=True);return root

def material(c,mid):
    r=c.execute("SELECT * FROM book_materials WHERE id=?",(mid,)).fetchone()
    if not r:raise HTTPException(404,"Material inexistente")
    return r

def candidate(c,cid):
    r=c.execute("SELECT * FROM book_candidates WHERE id=?",(cid,)).fetchone()
    if not r:raise HTTPException(404,"Posição inexistente")
    return r

class Import(BaseModel):
    title:str=Field(min_length=1,max_length=200)
    provenance:str=Field(min_length=1,max_length=500)
    format:str=Field(pattern="^(pdf|pgn|fen)$")
    content:str=Field(min_length=1,max_length=80_000_000)

@router.post("/import")
def import_material(body:Import):
    pages=[];candidates=[];warnings=[]
    if body.format=="pdf":
        try:
            from pypdf import PdfReader
            raw=base64.b64decode(body.content,validate=True)
            if len(raw)>60_000_000:raise ValueError("PDF excede 60 MB")
            reader=PdfReader(io.BytesIO(raw))
            if reader.is_encrypted or len(reader.pages)>1500:raise ValueError("PDF criptografado ou acima de 1500 páginas")
            for i,page in enumerate(reader.pages,1):
                try:text=page.extract_text() or ""
                except Exception: text="";warnings.append(i)
                text=text[:50000];pages.append((i,text))
                for n,m in enumerate(FEN_RE.finditer(text),1):candidates.append((f"p{i}-fen{n}",i,m.group(0),[]))
            # PDF pages are retained for visual transcription and review.
            if not candidates:candidates.append(("revisar-diagramas",1,None,[]))
        except Exception as exc:raise HTTPException(422,"PDF não processável: "+str(exc)[:400]) from exc
    else:
        raw=body.content.encode("utf-8")
        if body.format=="fen":
            for i,line in enumerate(body.content.splitlines(),1):
                if line.strip():
                    try:b=chess.Board(line.strip())
                    except ValueError:raise HTTPException(422,f"FEN inválida na linha {i}")
                    if not b.is_valid():raise HTTPException(422,f"Posição inválida na linha {i}")
                    candidates.append((str(i),None,b.fen(),[]))
        else:
            for i,(g,_) in enumerate(parse(body.content),1):
                if g.errors:continue
                b=g.board()
                if not b.is_valid() or b.uci_variant!="chess" or b.chess960:continue
                pv=[m.uci() for m in g.mainline_moves()]
                if pv and len(pv)%2==0:pv=pv[:-1]
                candidates.append((str(i),None,b.fen(),[pv] if pv else []))
    if not candidates:raise HTTPException(422,"Nenhuma posição candidata")
    if len(candidates)>2000:raise HTTPException(422,"Limite de 2000 candidatos por material")
    sha=hashlib.sha256(raw).hexdigest()
    if body.format=="pdf":
        path=folder()/(sha+".pdf")
        if not path.exists():
            tmp=folder()/(sha+".tmp");tmp.write_bytes(raw);tmp.replace(path)
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("INSERT OR IGNORE INTO book_materials(title,provenance,format,digest,pages) VALUES(?,?,?,?,?)",(body.title,body.provenance,body.format,sha,len(pages)))
        mid=c.execute("SELECT id FROM book_materials WHERE digest=?",(sha,)).fetchone()[0]
        for page,text in pages:c.execute("INSERT OR IGNORE INTO book_pages VALUES(?,?,?)",(mid,page,text))
        for label,page,fen,lines in candidates:c.execute("INSERT OR IGNORE INTO book_candidates(material_id,label,page,fen,author_lines) VALUES(?,?,?,?,?)",(mid,label,page,fen,json.dumps(lines)))
    return {"id":mid,"candidates":len(candidates),"pages":len(pages),"pages_without_text":sum(not text.strip() for _,text in pages),"extraction_warnings":warnings}

@router.get("")
def listing():
    with connect() as c:return [dict(r) for r in c.execute("SELECT * FROM book_materials ORDER BY id DESC")]
@router.get("/{mid}/pdf")
def pdf(mid:int):
    with connect() as c:r=material(c,mid)
    path=folder()/(r["digest"]+".pdf")
    if r["format"]!="pdf" or not path.is_file():raise HTTPException(404,"PDF indisponível")
    return FileResponse(path,media_type="application/pdf",headers={"Content-Disposition":"inline","X-Content-Type-Options":"nosniff","Cache-Control":"no-store"})
@router.get("/{mid}/pages/{page}")
def page_text(mid:int,page:int):
    with connect() as c:
        r=c.execute("SELECT text FROM book_pages WHERE material_id=? AND page=?",(mid,page)).fetchone()
        if not r:raise HTTPException(404,"Página inexistente")
        c.execute("CREATE TABLE IF NOT EXISTS book_ocr_pages(material_id INTEGER NOT NULL REFERENCES book_materials(id),page INTEGER NOT NULL,text TEXT NOT NULL,PRIMARY KEY(material_id,page))")
        ocr=c.execute("SELECT text FROM book_ocr_pages WHERE material_id=? AND page=?",(mid,page)).fetchone()
        return {"page":page,"text":r[0],"ocr_text":ocr[0] if ocr else None,"needs_ocr":not bool(r[0].strip())}

@router.post("/{mid}/pages/{page}/ocr")
def ocr_page(mid:int,page:int,refresh:bool=False):
    with connect() as c:
        m=material(c,mid)
        if m["format"]!="pdf" or not 1<=page<=m["pages"]:raise HTTPException(422,"Página PDF inválida")
        c.execute("CREATE TABLE IF NOT EXISTS book_ocr_pages(material_id INTEGER NOT NULL REFERENCES book_materials(id),page INTEGER NOT NULL,text TEXT NOT NULL,PRIMARY KEY(material_id,page))")
        prior=c.execute("SELECT text FROM book_ocr_pages WHERE material_id=? AND page=?",(mid,page)).fetchone()
        if prior and not refresh:return {"page":page,"ocr_text":prior[0],"cached":True}
    from chessbuilder.diagrams import render
    text=ocr_image(render(mid,page))
    with connect() as c:
        c.execute("INSERT INTO book_ocr_pages VALUES(?,?,?) ON CONFLICT(material_id,page) DO UPDATE SET text=excluded.text",(mid,page,text))
    return {"page":page,"ocr_text":text,"cached":False}

def ocr_image(image, *, psm=3):
    exe=shutil.which("tesseract")
    if not exe:raise HTTPException(503,"Instale Tesseract OCR localmente: sudo apt install tesseract-ocr tesseract-ocr-por")
    out=io.BytesIO();image.save(out,format="PNG")
    try:
        langs=subprocess.run([exe,"--list-langs"],capture_output=True,text=True,timeout=10,check=True).stdout.splitlines()
        selected="+".join(x for x in ("eng","por","spa","fra","deu") if x in langs)
        args=[exe,"stdin","stdout","--psm",str(psm)]+(["-l",selected] if selected else [])
        result=subprocess.run(args,input=out.getvalue(),capture_output=True,timeout=90,check=True)
    except (subprocess.SubprocessError,OSError) as exc:raise HTTPException(502,"OCR falhou ou excedeu o tempo limite") from exc
    return result.stdout.decode("utf-8",errors="replace")[:100000]

def ordered_candidates(c,mid,reviewed=False):
    condition=" AND b.status IN ('position','approved')" if reviewed else ""
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='book_diagram_regions'").fetchone():
        return c.execute("""SELECT b.* FROM book_candidates b LEFT JOIN book_diagram_regions r ON r.candidate_id=b.id
          WHERE b.material_id=? AND (b.label!='revisar-diagramas' OR NOT EXISTS(SELECT 1 FROM book_candidates other JOIN book_diagram_regions br ON br.candidate_id=other.id WHERE other.material_id=b.material_id))"""+condition+""" ORDER BY b.page IS NULL,b.page,
          round(json_extract(r.region,'$.y')/.045),json_extract(r.region,'$.x'),b.id""",(mid,)).fetchall()
    return c.execute("SELECT b.* FROM book_candidates b WHERE b.material_id=?"+condition+" ORDER BY b.page IS NULL,b.page,b.id",(mid,)).fetchall()

@router.get("/{mid}/candidates")
def candidates(mid:int):
    with connect() as c:
        material(c,mid)
        return [{**dict(r),"author_lines":json.loads(r["author_lines"]),"engine_lines":json.loads(r["engine_lines"])} for r in ordered_candidates(c,mid)]
class Draft(BaseModel):
    label:str=Field(min_length=1,max_length=120)
    page:int|None=Field(default=None,ge=1)
@router.post("/{mid}/candidates")
def add_candidate(mid:int,body:Draft):
    with connect() as c:
        m=material(c,mid)
        if body.page and m["format"]=="pdf" and body.page>m["pages"]:raise HTTPException(422,"Página inexistente")
        c.execute("INSERT OR IGNORE INTO book_candidates(material_id,label,page) VALUES(?,?,?)",(mid,body.label,body.page))
        return {"id":c.execute("SELECT id FROM book_candidates WHERE material_id=? AND label=?",(mid,body.label)).fetchone()[0]}

def parse_lines(board,raw):
    result=[]
    for line in raw:
        b=board.copy();pv=[]
        for token in line.split():
            try:m=b.parse_uci(token) if re.fullmatch(r"[a-h][1-8][a-h][1-8][qrbn]?",token) else b.parse_san(token)
            except ValueError:raise HTTPException(422,"Lance ilegal ou ambíguo: "+token)
            if m not in b.legal_moves:raise HTTPException(422,"Lance ilegal")
            pv.append(m.uci());b.push(m)
        if not pv:raise HTTPException(422,"Informe ao menos um lance na solução")
        result.append(pv)
    return result

def book_position_analyses(boards):
    path=executable()
    if not path:raise HTTPException(409,"Stockfish não configurado")
    if not ADJUDICATION_LOCK.acquire(blocking=False):raise HTTPException(409,"Motor ocupado")
    e=None
    try:
        e=chess.engine.SimpleEngine.popen_uci(path,timeout=10);e.configure({"Threads":1,"Hash":32})
        options=[]
        for board in boards:
            if not board.is_valid() or board.is_game_over(claim_draw=True):
                continue
            scores=[serialize(x,board.turn) for x in e.analyse(board,chess.engine.Limit(nodes=100000,time=1.5),multipv=min(3,board.legal_moves.count()))]
            if not scores or (scores[0].get("depth") or 0)<10:
                continue
            verified=[s for s in scores if equivalent(scores[0],s) and s["pv"] and legal_line(board,s["pv"])]
            if verified:options.append((board,scores,verified))
        return options
    except (OSError,chess.engine.EngineError,TimeoutError) as exc:raise HTTPException(503,"Motor indisponível") from exc
    finally:
        try:
            if e:
                try:e.quit()
                except Exception:e.close()
        finally:ADJUDICATION_LOCK.release()

def other_turn(board):
    other = board.copy(stack=False)
    other.turn = not board.turn
    other.ep_square = None
    return other

def book_score(line):
    mate = line["mate"]
    if mate is not None:
        return 10000 if mate > 0 else -10000
    return line["cp"]

def engine_book_position(b, automatic=False):
    options = book_position_analyses([b, other_turn(b)] if automatic else [b])
    if not options:
        raise HTTPException(409,"Nenhuma posição legal com busca suficiente")

    def rank(option):
        _, scores, _ = option
        score = book_score(scores[0])
        alternative = book_score(scores[1]) if len(scores) > 1 else score
        gap = min(600, max(0, score - alternative))
        defense = score >= -100 and alternative < -200
        return score >= -100, score >= 10000, int(defense)*200 + gap + min(600, max(-100, score))

    board, _, verified = max(options, key=rank)
    return board, verified

def infer_book_turn(board):
    """Suggest a turn when exactly one side has a clear tactical opportunity."""
    try:
        options = book_position_analyses([board, other_turn(board)])
    except HTTPException:
        return None
    if len(options) != 2:
        return None

    best_by_turn = {position.turn: book_score(scores[0]) for position, scores, _ in options}
    choices = []
    for position, scores, _ in options:
        best = best_by_turn[position.turn]
        # Both searches report scores from the perspective of the side to move.
        without_move = -best_by_turn[not position.turn]
        alternative = book_score(scores[1]) if len(scores) > 1 else None
        clear_move = alternative is not None and best - alternative >= 100
        wins_advantage = (
            best >= 150 and without_move <= 50 and best - without_move >= 150
            and (clear_move or position.legal_moves.count() == 1)
        )
        saves_equality = (
            abs(best) <= 70 and without_move <= -150 and best - without_move >= 150
            and alternative is not None and alternative <= -150
        )
        if wins_advantage or saves_equality:
            choices.append("w" if position.turn else "b")
    return choices[0] if len(choices) == 1 else None

def engine_lines(b):
    return engine_book_position(b)[1]

class Review(BaseModel):
    fen:str=Field(min_length=1,max_length=120)
    author_lines:list[str]=Field(default_factory=list,max_length=30)
    solution_page:int|None=Field(default=None,ge=1)
    mode:str=Field(pattern="^(auto|author|engine|hybrid)$")
    themes:list[str]=Field(default_factory=list,max_length=12)
    note:str=Field(default="",max_length=3000)
    approved:bool=False
    auto_side: bool = False

@router.post("/candidates/{cid}/review")
def review(cid:int,body:Review):
    return review_candidate(cid, body)

def review_candidate(cid, body, *, require_current=False):
    try:b=chess.Board(body.fen)
    except ValueError:raise HTTPException(422,"FEN inválida")
    if body.mode=="auto":
        author_lines, solution_page = body.author_lines, body.solution_page
        if not author_lines and not body.auto_side:
            from chessbuilder.book_solutions import find_book_solution

            with connect() as c:
                row = dict(candidate(c,cid))
            if solution_page:
                row["solution_page"] = solution_page
            if found := find_book_solution(row,b):
                solution_page, lines = found
                author_lines = [" ".join(line) for line in lines]
        body = body.model_copy(update={
            "mode": "author" if author_lines else "engine",
            "author_lines": author_lines,
            "solution_page": solution_page if author_lines else None,
        })
    if body.auto_side and (body.mode!="engine" or body.author_lines):
        raise HTTPException(422,"O lado automático está disponível para exercícios do motor")
    if not body.auto_side and (not b.is_valid() or b.is_game_over(claim_draw=True)):raise HTTPException(422,"Posição inválida ou encerrada")
    author=parse_lines(b,body.author_lines)
    if body.mode in ("author","hybrid") and not author:raise HTTPException(422,"Informe a solução do autor")
    if body.auto_side:b,motor=engine_book_position(b,automatic=True)
    else:motor=engine_lines(b) if body.mode in ("engine","hybrid") else []
    motor_pv=[x["pv"] for x in motor];motor_roots={pv[0] for pv in motor_pv}
    difference=bool(author and motor and any(pv[0] not in motor_roots for pv in author))
    if author:
        accepted = playable_lines(author)
        endings = {" ".join(line): "author" for line in accepted}
    else:
        accepted, endings = engine_exercise_lines(b, motor_pv)
    if not accepted:raise HTTPException(409,"Nenhuma solução validada")
    with connect() as c:
        c.execute("BEGIN IMMEDIATE");r=candidate(c,cid);m=material(c,r["material_id"])
        if body.auto_side or require_current:
            if r["status"]=="approved" and r["item_id"]:
                return {"item_id":r["item_id"],"author_lines":json.loads(r["author_lines"]),
                        "engine_lines":json.loads(r["engine_lines"]),"different":False,"approved":True}
            if r["fen"]!=body.fen:raise HTTPException(409,"Posição alterada durante a análise")
        if body.solution_page and m["format"]=="pdf" and body.solution_page>m["pages"]:raise HTTPException(422,"Página de solução inexistente")
        item=None
        if body.approved:
            evidence={"material_id":m["id"],"book_title":m["title"],"provenance":m["provenance"],"page":r["page"],"solution_page":body.solution_page,"author_lines":author,"engine_lines":motor_pv,"different":difference,"mode":body.mode,"note":body.note,
                      "solution_source":"author" if author else "engine","solution_endings":endings}
            k=digest(["book-v1",cid,b.fen(),accepted,evidence]);insert_item(c,"book",None,None,None,b,"book_"+body.mode,body.themes or ["book"],accepted,evidence,None,k)
            item=c.execute("SELECT id FROM training_items WHERE item_key=?",(k,)).fetchone()[0]
            c.execute("UPDATE training_items SET active=1 WHERE id=?",(item,))
            if r["item_id"] and r["item_id"]!=item:c.execute("UPDATE training_items SET active=0 WHERE id=?",(r["item_id"],))
        else:
            # Draft preview never creates a training exercise.
            if r["item_id"]:c.execute("UPDATE training_items SET active=0 WHERE id=?",(r["item_id"],))
        c.execute("UPDATE book_candidates SET fen=?,author_lines=?,engine_lines=?,solution_page=?,note=?,status=?,item_id=? WHERE id=?",(b.fen(),json.dumps(author),json.dumps(motor_pv),body.solution_page,body.note,"approved" if item else "draft",item,cid))
    return {"item_id":item,"author_lines":author,"engine_lines":motor_pv,"different":difference,"approved":bool(item)}
class PositionReview(BaseModel):
    fen:str=Field(min_length=1,max_length=120)

@router.post("/candidates/{cid}/position")
def validate_position(cid:int,body:PositionReview):
    try:b=chess.Board(body.fen)
    except ValueError:raise HTTPException(422,"FEN inválida")
    if not b.is_valid():raise HTTPException(422,"Posição inválida")
    with connect() as c:
        c.execute("BEGIN IMMEDIATE");r=candidate(c,cid)
        if r["status"]=="approved" and r["fen"]!=b.fen():
            raise HTTPException(409,"Crie outro diagrama para alterar a posição de um exercício publicado")
        if r["status"]!="approved":
            if r["fen"]!=b.fen():
                c.execute("UPDATE book_candidates SET author_lines='[]',engine_lines='[]',solution_page=NULL WHERE id=?",(cid,))
            c.execute("UPDATE book_candidates SET fen=?,status='position' WHERE id=?",(b.fen(),cid))
    return {"id":cid,"fen":b.fen(),"status":"approved" if r["status"]=="approved" else "position"}

@router.get("/candidates/{cid}/fen",response_class=PlainTextResponse)
def export_fen(cid:int):
    with connect() as c:
        r=candidate(c,cid)
        if r["status"] not in ("approved","position"):raise HTTPException(409,"Posição não revisada")
        return r["fen"]
@router.get("/candidates/{cid}/pgn",response_class=PlainTextResponse)
def export_pgn(cid:int):
    import chess.pgn
    with connect() as c:
        r=candidate(c,cid)
        if r["status"] not in ("approved","position"):raise HTTPException(409,"Posição não revisada")
        g=chess.pgn.Game();g.setup(chess.Board(r["fen"]));g.headers["Event"]=r["label"]
        for pv in (json.loads(r["author_lines"]) or json.loads(r["engine_lines"])) if r["status"]=="approved" else []:
            node=g
            for u in pv:node=node.add_variation(chess.Move.from_uci(u))
        return str(g)+"\n"

@router.post("/{mid}/generate-reviewed")
def generate_reviewed(mid:int):
    """Generate engine-backed exercises in reading order, only after explicit position validation."""
    with connect() as c:
        material(c,mid)
        rows=[dict(x) for x in ordered_candidates(c,mid,reviewed=True)]
    ids=[];errors=[]
    for row in rows:
        if row["status"]=="approved" and row["item_id"]:
            ids.append(row["item_id"]);continue
        try:
            body=Review(fen=row["fen"],mode="auto",approved=True,note=row["note"],
                        author_lines=[" ".join(line) for line in json.loads(row["author_lines"])],
                        solution_page=row["solution_page"])
            result=review_candidate(row["id"],body,require_current=True)
            if result["item_id"]:ids.append(result["item_id"])
        except HTTPException as exc:
            logging.getLogger(__name__).warning("Diagram %s: %r", row["id"], exc.detail)
            errors.append({"id":row["id"],"message":"Revise a posição."})
    return {"item_ids":ids,"errors":errors}
