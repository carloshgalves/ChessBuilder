"""Local exercise generation, curated puzzle ingestion and attempt state."""
import csv
import hashlib
import io
import json
import threading
from datetime import date,datetime,timedelta,timezone
from typing import Literal
import chess
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field
from chessbuilder.book_lines import BOOK_ENDINGS, engine_exercise_lines, playable_lines
from chessbuilder.adaptive import TACTICAL_SOURCES,DifficultyMode,adaptive_selection,difficulty_profile
from chessbuilder.db import connect
from chessbuilder.performance_timeline import Interval,calendar_window,query_bounds,timeline
from chessbuilder.review import select_job,get_analyses,metrics,win_percent,filters
from chessbuilder.study_themes import PHASES,canonical_theme,exercise_themes
from chessbuilder.tactics import diagnose,phase,legal_line
from chessbuilder.integrity import saved_sql, complete_sql

router=APIRouter(prefix="/api/training")
VERSION="exercise-v1"
ADJUDICATION_LOCK=threading.Lock()
def now():return datetime.now(timezone.utc).isoformat()
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def reconstruct(initial,history):
    b=chess.Board(initial)
    for uci in history:b.push_uci(uci)
    return b

def equivalent(best,candidate):
    # A winning mate must remain a winning mate; a forced loss must not
    # become shorter by more than one move.
    bm,cm=best.get("mate"),candidate.get("mate")
    if bm is not None:
        if bm>0:return cm is not None and 0<cm<=bm+1
        if bm<0:return cm is None or cm>0 or cm<=bm+1
    if cm is not None:return cm>0
    if best.get("cp") is None or candidate.get("cp") is None:return False
    return best["cp"]-candidate["cp"]<=30 and win_percent(best)-win_percent(candidate)<=2

def verified_solutions(board,payload,exclude=None):
    best=payload["best"]
    settings=payload.get("settings",{})
    if settings.get("level") not in ("deep","detailed"):return []
    if (best.get("depth") or 0)<10:return []
    if not best.get("pv") or best["pv"][0]==exclude:return []
    if exclude and any(s.get("pv") and s["pv"][0]==exclude and equivalent(best,s) for s in payload.get("alternatives",[])):return []
    result={}
    for score in [best,*payload.get("alternatives",[])]:
        pv=score.get("pv") or []
        if not pv or pv[0]==exclude or not legal_line(board,pv):continue
        if (score.get("depth") or 0)<10 or not equivalent(best,score):continue
        if pv[0] not in result:result[pv[0]]=pv
    return list(result.values())

def insert_item(c,source,game_id,ply,job_id,board,kind,themes,solutions,evidence,difficulty,key=None):
    history=[m.uci() for m in board.move_stack]
    initial=board.root().fen(en_passant="fen")
    key=key or digest([VERSION,source,initial,history,board.fen(),kind,solutions])
    c.execute("""INSERT OR IGNORE INTO training_items(item_key,source,game_id,ply,job_id,initial_fen,history,fen,kind,themes,phase,solution,evidence,difficulty,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(key,source,game_id,ply,job_id,initial,json.dumps(history),board.fen(),kind,json.dumps(sorted(set(themes))),phase(board),json.dumps(solutions),json.dumps(evidence),difficulty,now()))
    return c.execute("SELECT changes()").fetchone()[0]

class Generate(BaseModel):
    game_ids:list[int]|None=Field(default=None,max_length=1000)
    speed:str|None=None
    start:str|None=None
    end:str|None=None
    limit:int=Field(default=100,ge=1,le=1000)
    offset:int=Field(default=0,ge=0)

@router.post("/generate")
def generate(body:Generate):
    added=eligible=unstable=0
    where,args=filters(source="nonhistorical",speed=body.speed,start=body.start,end=body.end)
    base=where+(" AND " if where else " WHERE ")+"g.player_color IS NOT NULL"
    if body.game_ids is not None:
        base+=" AND g.id IN ("+",".join("?" for _ in body.game_ids)+")" if body.game_ids else " AND 0"
        args.extend(body.game_ids)
    analysed=" AND EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND "+saved_sql()+">0)"
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        total=c.execute("SELECT COUNT(*) FROM games g"+base,args).fetchone()[0]
        available=c.execute("SELECT COUNT(*) FROM games g"+base+analysed,args).fetchone()[0]
        games=c.execute("SELECT g.* FROM games g"+base+analysed+" ORDER BY g.played_at DESC,g.id DESC LIMIT ? OFFSET ?",(*args,body.limit,body.offset)).fetchall()
        for g in games:
            job=select_job(c,g["id"])
            if not job:continue
            analyses=get_analyses(c,job)
            # Do not retire verified exercises because the selected job is partial or quick.
            if c.execute("SELECT "+complete_sql()+" FROM jobs j WHERE j.id=?",(job["id"],)).fetchone()[0] and all(a.get("settings",{}).get("level") in ("deep","detailed") for a in analyses.values()):
                c.execute("UPDATE training_items SET active=0 WHERE source='personal' AND game_id=?",(g["id"],))
            b=chess.Board(g["initial_fen"])
            for row in c.execute("SELECT ply,uci FROM moves WHERE game_id=? ORDER BY ply",(g["id"],)).fetchall():
                m=chess.Move.from_uci(row["uci"])
                a=analyses.get(row["ply"])
                if a and a["perspective"]==g["player_color"]:
                    met=metrics(a)
                    if met and met["win_loss"]>=5:
                        eligible+=1
                        solutions=verified_solutions(b,a,exclude=m.uci()) if a.get("played",{}).get("pv",[None])[0:1]==[m.uci()] else []
                        if not solutions:unstable+=1
                        else:
                            d=diagnose(b,m,a)
                            themes=[f["theme"] for f in d["findings"] if f["confidence"]=="line_witness" and f["kind"] in ("missed","allowed")]
                            from chessbuilder.strategy import diagnose_strategy
                            strategic=diagnose_strategy(b,m,a)
                            themes.extend(f["theme"] for f in strategic["findings"] if f["kind"]=="missed")
                            kind="mate" if (a["best"].get("mate") or 0)>0 else "defense" if met["before"]<55 else "conversion" if met["before"]>=75 else "best_move"
                            evidence={"diagnosis":d,"strategy":strategic,"loss_pp":met["win_loss"],"played":m.uci(),"reference":a["best"],"analysis_digest":digest(a),"game_id":g["id"],"ply":row["ply"],"mode":"first"}
                            def add_exercise(position,exercise_kind,lines,labels,details):
                                nonlocal added
                                initial=position.root().fen(en_passant="fen")
                                history=json.dumps([x.uci() for x in position.move_stack])
                                duplicate=c.execute("SELECT 1 FROM training_items WHERE active=1 AND source='personal' AND initial_fen=? AND history=? AND kind=? AND game_id<>?",(initial,history,exercise_kind,g["id"])).fetchone()
                                if duplicate:return
                                key=digest([VERSION,"strategy-v1",g["id"],row["ply"],digest(a),exercise_kind])
                                added+=insert_item(c,"personal",g["id"],row["ply"],job["id"],position,exercise_kind,labels or ["unclassified"],lines,details,None,key)
                                c.execute("UPDATE training_items SET active=1 WHERE item_key=?",(key,))
                            add_exercise(b,kind,solutions,themes,evidence)
                            # Full calculation only where a supplied winning mate line
                            # actually terminates in checkmate within a bounded horizon.
                            if kind=="mate":
                                complete=[pv for pv in solutions if len(pv)%2==1 and 3<=len(pv)<=9 and legal_line(b,pv)[-1][2].is_checkmate()]
                                if complete:add_exercise(b,"calculation",complete,["mate"],{**evidence,"mode":"line","goal":"mate"})
                            allowed=[f["theme"] for f in d["findings"] if f["confidence"]=="line_witness" and f["kind"]=="allowed"]
                            badpv=a["played"].get("pv",[])
                            if allowed and len(badpv)>1 and legal_line(b,badpv):
                                after=b.copy();after.push(m)
                                # This PV is evidence of a refutation, not an independently
                                # exhaustive list of the opponent's best alternatives.
                                add_exercise(after,"refutation",[badpv[1:]],allowed,{**evidence,"played":None,"reference":None,"mode":"first"})
                b.push(m)
    return {"added":added,"eligible":eligible,"unstable":unstable,"games_scanned":len(games),"games_with_analysis":available,"games_without_analysis":total-available,"next_offset":body.offset+len(games) if body.offset+len(games)<available else None}

class PuzzleImport(BaseModel):
    csv_text:str=Field(min_length=1,max_length=10_000_000)
    theme:str|None=None
    limit:int=Field(default=500,ge=1,le=5000)

@router.post("/puzzles/import")
def import_puzzles(body:PuzzleImport):
    reader=csv.DictReader(io.StringIO(body.csv_text))
    required={"PuzzleId","FEN","Moves","Rating","Themes"}
    if not required.issubset(reader.fieldnames or []):raise HTTPException(422,"CSV Lichess sem cabeçalho obrigatório")
    added=skipped=invalid=selected=0
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        for row in reader:
            if selected>=body.limit:break
            themes=(row.get("Themes") or "").split()
            if body.theme and body.theme not in themes:continue
            selected+=1
            try:
                b=chess.Board(row["FEN"]);pv=row["Moves"].split()
                if not b.is_valid() or len(pv)<2 or len(pv)%2!=0 or not legal_line(b,pv):raise ValueError("PV inválida")
                b.push_uci(pv[0]);solution=pv[1:]
                rating=int(row["Rating"])
                if not row["PuzzleId"]:raise ValueError("ID vazio")
                normalized=exercise_themes(themes,"lichess") | (set(themes) & set(PHASES))
                n=insert_item(c,"lichess",None,None,None,b,"calculation",normalized,[solution],{"puzzle_id":row["PuzzleId"],"license":"CC0","url":"https://lichess.org/training/"+row["PuzzleId"]},rating,"lichess:"+row["PuzzleId"])
                added+=n;skipped+=1-n
            except (ValueError,TypeError,KeyError,AttributeError):invalid+=1
    return {"added":added,"skipped":skipped,"invalid":invalid}

def eligible_sql(alias="t"):
    # A historical move alone is not a tactical exercise. Preserve old records for study.
    return (f"{alias}.active=1 AND NOT EXISTS(SELECT 1 FROM training_quarantine q WHERE q.item_id={alias}.id)"
            f" AND ({alias}.source!='historical' OR ({alias}.kind='historical_tactics' AND json_extract({alias}.evidence,'$.previous_error') IS NOT NULL"
            f" AND substr({alias}.fen,1,instr({alias}.fen,' ')-1)!='{chess.Board().board_fen()}'))")

def neutral_attempt(c,a,t,reason,quarantine=False):
    if quarantine:
        c.execute("INSERT OR IGNORE INTO training_quarantine(item_id,reason) VALUES(?,?)",(t["id"],reason))
    c.execute("UPDATE training_attempts SET status='abandoned',correct=NULL,finished_at=?,elapsed_ms=NULL WHERE id=? AND status='active'",(now(),a["id"]))
    a,t=load_attempt(c,a["id"])
    return {**state(a,t,conn=c),"feedback":"invalid","invalid_reason":reason}

def public_item(row):
    return {k:row[k] for k in ("id","source","game_id","ply","fen","kind","phase","difficulty","created_at")}|{"themes":json.loads(row["themes"]),"turn":"white" if chess.Board(row["fen"]).turn else "black"}

def register_theme_filter(c):
    c.create_function("has_exercise_theme",3,lambda encoded,source,theme: int(
        canonical_theme(theme) in exercise_themes(json.loads(encoded),source)
    ),deterministic=True)

@router.get("/items")
def items(theme:str|None=None,source:str|None=None,start:str|None=None,end:str|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0)):
    clauses=[eligible_sql()];args=[]
    if theme:clauses.append("has_exercise_theme(t.themes,t.source,?)");args.append(theme)
    if source:clauses.append("t.source=?");args.append(source)
    if start:clauses.append("substr(COALESCE(g.played_at,t.created_at),1,10)>=?");args.append(start)
    if end:clauses.append("substr(COALESCE(g.played_at,t.created_at),1,10)<=?");args.append(end)
    with connect() as c:
        if theme:register_theme_filter(c)
        rows=c.execute("SELECT t.* FROM training_items t LEFT JOIN games g ON g.id=t.game_id WHERE "+" AND ".join(clauses)+" ORDER BY t.created_at DESC,t.id DESC LIMIT ? OFFSET ?",(*args,limit,offset)).fetchall()
        return [public_item(r) for r in rows]

def load_attempt(c,aid):
    a=c.execute("SELECT * FROM training_attempts WHERE id=?",(aid,)).fetchone()
    if not a:raise HTTPException(404,"Tentativa não encontrada")
    t=c.execute("SELECT * FROM training_items WHERE id=?",(a["item_id"],)).fetchone()
    return a,t

def mistake_schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS training_mistakes(
        id INTEGER PRIMARY KEY,attempt_id INTEGER NOT NULL REFERENCES training_attempts(id),
        ply INTEGER NOT NULL,uci TEXT NOT NULL,san TEXT NOT NULL)""")

def timeline_root(c,t):
    root=reconstruct(t["initial_fen"],json.loads(t["history"]))
    # Some imported positions store a FEN without a move stack. Recover the
    # source prefix only when it reaches exactly the exercise position.
    if t["game_id"] and not root.move_stack and t["ply"]:
        game=c.execute("SELECT initial_fen FROM games WHERE id=?",(t["game_id"],)).fetchone()
        if game:
            board=chess.Board(game["initial_fen"])
            for row in c.execute("SELECT uci FROM moves WHERE game_id=? AND ply<=? ORDER BY ply",(t["game_id"],t["ply"])):
                board.push_uci(row["uci"])
                if board.fen()==root.fen():return board
    return root

def attempt_solution(c,a,t):
    evidence=json.loads(t["evidence"])
    if t["source"]=="book":
        row=c.execute("SELECT payload FROM training_book_solutions WHERE attempt_id=?",(a["id"],)).fetchone()
        if row:
            return json.loads(row["payload"])
    return {"lines":json.loads(t["solution"]), "source":evidence.get("solution_source"),
            "endings":evidence.get("solution_endings", {}), "page":evidence.get("solution_page")}


def prepare_book_attempt(aid):
    """Resolve a legacy exercise once per active attempt, before a move or hint."""
    with connect() as c:
        a,t=load_attempt(c,aid)
        if t["source"]!="book" or a["status"]!="active" or json.loads(a["answers"]):
            return
        evidence=json.loads(t["evidence"])
        if evidence.get("solution_source") or c.execute(
            "SELECT 1 FROM training_book_solutions WHERE attempt_id=?", (aid,)
        ).fetchone():
            return
        row=c.execute("SELECT * FROM book_candidates WHERE item_id=?",(t["id"],)).fetchone()

    board=reconstruct(t["initial_fen"],json.loads(t["history"]))
    page=evidence.get("solution_page")
    author=playable_lines(line for line in evidence.get("author_lines", []) if legal_line(board,line))
    if a["hints"] and t["kind"]!="book_author":
        author=[]
    if not author and not a["hints"] and row and row["fen"] == board.fen():
        from chessbuilder.book_solutions import find_book_solution
        if found := find_book_solution(row,board,allow_ocr=False):
            page,author=found
    if author:
        lines=author
        endings={" ".join(line):"author" for line in lines}
    else:
        lines,endings=engine_exercise_lines(board,evidence.get("engine_lines", []))
        lines=lines or json.loads(t["solution"])
        page=None
    payload={"lines":lines,"endings":endings,"source":"author" if author else "engine","page":page}
    with connect() as c:
        c.execute("""INSERT OR IGNORE INTO training_book_solutions(attempt_id,payload)
            SELECT id,? FROM training_attempts WHERE id=? AND status='active' AND json_array_length(answers)=0""",
            (json.dumps(payload),aid))


def state(a,t,reveal=False,conn=None):
    answers=json.loads(a["answers"])
    if conn is not None:
        solution=attempt_solution(conn,a,t)
    else:
        with connect() as sc:solution=attempt_solution(sc,a,t)
    solutions=solution["lines"]
    b=reconstruct(t["initial_fen"],json.loads(t["history"]))
    for u in answers:b.push_uci(u)
    data={"id":a["id"],"item":public_item(t),"fen":b.fen(),"answers":answers,"status":a["status"],"hints":a["hints"],"legal_moves":[m.uci() for m in b.legal_moves] if a["status"]=="active" else [],"correct":a["correct"],"elapsed_ms":a["elapsed_ms"]}
    data["started_at"]=a["started_at"]
    def get_clock(c):
        return c.execute("SELECT minutes,deadline,expired FROM training_clocks WHERE attempt_id=?",(a["id"],)).fetchone()
    if conn is not None:clock=get_clock(conn)
    else:
        with connect() as tc:clock=get_clock(tc)
    if clock:
        data["clock"]=dict(clock)
        if clock["expired"]:data["completion_reason"]="Tempo para o lance esgotado."
    ev=json.loads(t["evidence"])
    data["title"]=ev.get("title") or ev.get("book_title")
    if t["source"]=="book":
        data["solution_source"]=solution["source"]
        if a["status"]!="active":
            data["solution_page"]=solution["page"]
        if a["status"]=="passed":
            data["completion_reason"]=BOOK_ENDINGS.get(solution["endings"].get(" ".join(answers)))
    root=reconstruct(t["initial_fen"],json.loads(t["history"]))
    data["last_move"]=answers[-1] if answers else (root.peek().uci() if root.move_stack else None)
    data["answer_san"]=[step[3] for step in legal_line(root,answers)] if answers else []
    if conn is not None:context=timeline_root(conn,t)
    else:
        with connect() as hc:context=timeline_root(hc,t)
    history_board=context.root()
    history=[];positions=[history_board.fen()]
    for u in (m.uci() for m in context.move_stack):
        history.append({"uci":u,"san":history_board.san(chess.Move.from_uci(u)),"move_number":history_board.fullmove_number,"color":"white" if history_board.turn else "black"})
        history_board.push_uci(u);positions.append(history_board.fen())
    for u in answers:
        history_board.push_uci(u);positions.append(history_board.fen())
    data["history"]=history
    data["positions"]=positions
    data["start_move_number"]=root.fullmove_number
    data["start_turn"]="white" if root.turn else "black"
    def errors(c):
        return [dict(r) for r in c.execute("SELECT ply,uci,san FROM training_mistakes WHERE attempt_id=? ORDER BY id",(a["id"],))]
    if conn is not None:data["mistakes"]=errors(conn)
    else:
        with connect() as mc:data["mistakes"]=errors(mc)
    if t["game_id"]:
        def origin(c):
            g=c.execute("SELECT white,black,played_at,pgn FROM games WHERE id=?",(t["game_id"],)).fetchone()
            if not g:return None
            from chessbuilder.historical_metadata import event_metadata
            metadata=event_metadata(None,g["pgn"],g["white"],g["black"],g["played_at"])
            return {**{k:g[k] for k in ("white","black","played_at")},**metadata,"move_number":(t["ply"]+1)//2 if t["ply"] else None}
        if conn is not None:data["origin"]=origin(conn)
        else:
            with connect() as oc:data["origin"]=origin(oc)
    if t["source"]=="endgame":
        ev=json.loads(t["evidence"])
        data["objective"]=ev["goal"];data["theory"]=ev["theory"]
        from chessbuilder.endgames import latest_feedback
        if conn is not None:data["move_feedback"]=latest_feedback(conn,a["id"])
        else:
            with connect() as feedback_conn:data["move_feedback"]=latest_feedback(feedback_conn,a["id"])
        outcome=b.outcome(claim_draw=True)
        if outcome:data["result"]=outcome.result()
        elif a["status"]=="passed":data["completion_reason"]="Objetivo defensivo alcançado."
    if reveal or a["status"]!="active":
        data["solutions"]=solutions;data["evidence"]=json.loads(t["evidence"])
        root=reconstruct(t["initial_fen"],json.loads(t["history"]))
        data["solution_san"]=[[step[3] for step in legal_line(root,pv)] for pv in solutions]
        data["solution_positions"]=[[root.fen(),*[step[2].fen() for step in legal_line(root,pv)]] for pv in solutions]
    return data

@router.get("/items/{item_id}/attempts/{aid}")
def resume_free_attempt(item_id: int, aid: int):
    with connect() as c:
        c.execute("BEGIN")
        attempt, item = load_attempt(c, aid)
        if attempt["item_id"] != item_id or c.execute("""
            SELECT 1 FROM coach_session_items WHERE attempt_id=?
            UNION ALL SELECT 1 FROM wood_cycle_items WHERE attempt_id=?
        """, (aid, aid)).fetchone():
            raise HTTPException(404, "Tentativa de treino livre não encontrada")
        return state(attempt, item, conn=c)


@router.post("/items/{item_id}/start")
def start_attempt(item_id:int):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        t=c.execute("SELECT * FROM training_items WHERE id=? AND active=1",(item_id,)).fetchone()
        if not t:raise HTTPException(404,"Exercício não encontrado")
        a=c.execute("SELECT * FROM training_attempts a WHERE item_id=? AND status='active' AND NOT EXISTS(SELECT 1 FROM coach_session_items s WHERE s.attempt_id=a.id) AND NOT EXISTS(SELECT 1 FROM wood_cycle_items w WHERE w.attempt_id=a.id) ORDER BY id DESC LIMIT 1",(item_id,)).fetchone()
        if not a:
            aid=c.execute("INSERT INTO training_attempts(item_id,started_at) VALUES(?,?)",(item_id,now())).lastrowid
            a=c.execute("SELECT * FROM training_attempts WHERE id=?",(aid,)).fetchone()
        if c.execute("SELECT 1 FROM training_quarantine WHERE item_id=?",(item_id,)).fetchone():return neutral_attempt(c,a,t,"Posição fora dos critérios atuais; avance sem penalização.")
        return state(a,t,conn=c)


def judge_alternative(item,uci):
    from chessbuilder.engine import executable,serialize
    import chess.engine
    board=reconstruct(item["initial_fen"],json.loads(item["history"]))
    try:move=chess.Move.from_uci(uci)
    except ValueError:raise HTTPException(422,"Lance inválido")
    if move not in board.legal_moves:raise HTTPException(422,"Lance ilegal")
    path=executable()
    if not path:raise HTTPException(409,"Stockfish necessário para verificar esta alternativa")
    if not ADJUDICATION_LOCK.acquire(blocking=False):raise HTTPException(409,"Outra alternativa está em análise")
    engine=None
    try:
        engine=chess.engine.SimpleEngine.popen_uci(path,timeout=10)
        engine.configure({"Threads":1,"Hash":16})
        limit=chess.engine.Limit(nodes=120000,time=2)
        best=serialize(engine.analyse(board,limit),board.turn)
        played=serialize(engine.analyse(board,limit,root_moves=[move]),board.turn)
        if min(best.get("depth") or 0,played.get("depth") or 0)<10 or not legal_line(board,played.get("pv")):
            raise HTTPException(409,"Análise insuficiente; alternativa não pontuada")
        evidence=json.loads(item["evidence"])
        ref=evidence.get("reference")
        if ref is not None and not equivalent(ref,best):
            raise HTTPException(409,"A avaliação da posição mudou; regenere o exercício")
        if evidence.get("goal")=="mate" and not (best.get("mate") or 0)>0:
            raise HTTPException(409,"Mate não demonstrado nesta busca")
        if equivalent(best,played):
            if evidence.get("mode")=="line" and not legal_line(board,played["pv"])[-1][2].is_checkmate():
                raise HTTPException(409,"Linha de mate incompleta; alternativa não pontuada")
            return played["pv"]
        before,after=win_percent(best),win_percent(played)
        if before is None or after is None or before-after<5:
            raise HTTPException(409,"Alternativa inconclusiva; não pontuada")
        return []
    except (chess.engine.EngineError,OSError,TimeoutError) as exc:
        raise HTTPException(503,"Stockfish indisponível para validação") from exc
    finally:
        try:
            if engine:
                try:engine.quit()
                except Exception:engine.close()
        finally:ADJUDICATION_LOCK.release()

class Answer(BaseModel):
    uci:str=Field(min_length=4,max_length=5)
    expected_ply:int=Field(ge=0)
    retry:bool=False

def finish(c,a,status,answers):
    elapsed=max(0,int((datetime.now(timezone.utc)-datetime.fromisoformat(a["started_at"])).total_seconds()*1000))
    c.execute("UPDATE training_attempts SET answers=?,status=?,correct=?,elapsed_ms=?,finished_at=? WHERE id=?",(json.dumps(answers),status,int(status=="passed"),elapsed,now(),a["id"]))

def renew_clock(c, aid):
    row = c.execute("SELECT minutes FROM training_clocks WHERE attempt_id=?", (aid,)).fetchone()
    if row:
        deadline = datetime.now(timezone.utc) + timedelta(minutes=row["minutes"])
        c.execute("UPDATE training_clocks SET deadline=? WHERE attempt_id=?", (deadline.isoformat(), aid))

def expire_clock(c, a, t, received_at):
    row = c.execute("SELECT deadline FROM training_clocks WHERE attempt_id=?", (a["id"],)).fetchone()
    if a["status"] != "active" or not row or received_at < datetime.fromisoformat(row["deadline"]):
        return None
    elapsed = max(0, int((datetime.fromisoformat(row["deadline"]) - datetime.fromisoformat(a["started_at"])).total_seconds() * 1000))
    c.execute("UPDATE training_attempts SET status='failed',correct=0,elapsed_ms=?,finished_at=? WHERE id=?",
              (elapsed,row["deadline"],a["id"]))
    c.execute("UPDATE training_clocks SET expired=1 WHERE attempt_id=?", (a["id"],))
    a,t=load_attempt(c,a["id"])
    return state(a,t,conn=c)

class PerMoveTime(BaseModel):
    minutes: int = Field(default=5, ge=1, le=120)

@router.post("/attempts/{aid}/clock")
def start_clock(aid: int, body: PerMoveTime):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        a,t=load_attempt(c,aid)
        moment=datetime.now(timezone.utc)
        if a["status"]=="active":
            deadline=moment + timedelta(minutes=body.minutes)
            c.execute("INSERT OR IGNORE INTO training_clocks(attempt_id,minutes,deadline) VALUES(?,?,?)",
                      (aid,body.minutes,deadline.isoformat()))
        return expire_clock(c,a,t,moment) or state(a,t,conn=c)

@router.post("/attempts/{aid}/clock/expire")
def timeout_attempt(aid: int):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        a,t=load_attempt(c,aid)
        return expire_clock(c,a,t,datetime.now(timezone.utc)) or state(a,t,conn=c)

@router.post("/attempts/{aid}/answer")
def answer(aid:int,body:Answer):
    received_at=datetime.now(timezone.utc)
    with connect() as c:
        _,item=load_attempt(c,aid)
        special=item["source"]=="endgame"
    if special:
        from chessbuilder.endgames import play_answer
        return play_answer(aid,body,received_at)
    if item["source"]=="book" and body.expected_ply==0:
        prepare_book_attempt(aid)
    alternative=None
    with connect() as c:
        a,t=load_attempt(c,aid)
        previous=json.loads(a["answers"])
        if a["status"]!="active" or len(previous)!=body.expected_ply:raise HTTPException(409,"Tentativa ou posição mudou")
        deadline=c.execute("SELECT deadline FROM training_clocks WHERE attempt_id=?",(aid,)).fetchone()
        if deadline and received_at>=datetime.fromisoformat(deadline[0]):
            return timeout_attempt(aid)
        if t["source"]=="personal":
            known={pv[len(previous)] for pv in json.loads(t["solution"]) if pv[:len(previous)]==previous and len(pv)>len(previous)}
            evidence=json.loads(t["evidence"])
            wrong=evidence.get("played") if not previous else None
            if body.uci not in known and body.uci!=wrong:
                candidate=dict(t)
                candidate["history"]=json.dumps(json.loads(t["history"])+previous)
                if previous:
                    evidence["reference"]=None
                    candidate["evidence"]=json.dumps(evidence)
                alternative=(candidate,body.uci)
    try:verdict=judge_alternative(*alternative) if alternative else None
    except HTTPException as exc:
        if not body.retry or exc.detail!="A avaliação da posição mudou; regenere o exercício":raise
        with connect() as c:
            c.execute("BEGIN IMMEDIATE");a,t=load_attempt(c,aid)
            if a["status"]!="active" or len(json.loads(a["answers"]))!=body.expected_ply:raise HTTPException(409,"Posição mudou")
            return neutral_attempt(c,a,t,"A análise de referência não é mais reproduzível. Posição retirada para nova análise, sem penalização.",True)
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        a,t=load_attempt(c,aid)
        if a["status"]!="active":raise HTTPException(409,"Tentativa encerrada")
        answers=json.loads(a["answers"])
        if len(answers)!=body.expected_ply:raise HTTPException(409,"Posição mudou")
        if expired := expire_clock(c,a,t,received_at):return expired
        b=reconstruct(t["initial_fen"],json.loads(t["history"]))
        for u in answers:b.push_uci(u)
        try:m=chess.Move.from_uci(body.uci)
        except ValueError:raise HTTPException(422,"Lance inválido")
        if m not in b.legal_moves:raise HTTPException(422,"Lance ilegal")
        candidates=[pv for pv in attempt_solution(c,a,t)["lines"] if pv[:len(answers)]==answers and len(pv)>len(answers) and pv[len(answers)]==body.uci]
        if not candidates and t["source"]=="personal" and (answers or body.uci!=json.loads(t["evidence"]).get("played")):
            if verdict is None:raise HTTPException(409,"Alternativa não verificada; repita a tentativa com o motor disponível")
            if verdict:
                full=answers+verdict
                candidates=[full]
                stored=json.loads(t["solution"])
                if full not in stored:
                    stored.append(full)
                    c.execute("UPDATE training_items SET solution=? WHERE id=?",(json.dumps(stored),t["id"]))
        if not candidates and body.retry:
            mistake_schema(c)
            c.execute("INSERT INTO training_mistakes(attempt_id,ply,uci,san) VALUES(?,?,?,?)",(aid,len(answers),body.uci,b.san(m)))
            return {**state(a,t,conn=c),"feedback":"wrong","wrong_move":body.uci}
        answers.append(body.uci)
        if not candidates:finish(c,a,"failed",answers)
        elif (t["source"]=="personal" and json.loads(t["evidence"]).get("mode")!="line") or any(len(pv)==len(answers) for pv in candidates):
            finish(c,a,"passed",answers)
        else:
            # Multi-move exercises include the opponent's scripted reply.
            chosen=candidates[(aid+len(answers))%len(candidates)] if t["source"]=="opening" else candidates[0]
            if len(chosen)>len(answers):answers.append(chosen[len(answers)])
            if len(chosen)==len(answers):finish(c,a,"passed",answers)
            else:
                c.execute("UPDATE training_attempts SET answers=? WHERE id=?",(json.dumps(answers),aid))
                renew_clock(c,aid)
        mistake_schema(c)
        if c.execute("SELECT 1 FROM training_mistakes WHERE attempt_id=?",(aid,)).fetchone():
            c.execute("UPDATE training_attempts SET correct=0 WHERE id=? AND status='passed'",(aid,))
        a,t=load_attempt(c,aid)
        return {**state(a,t,conn=c),"feedback":"correct" if candidates else "wrong"}

@router.post("/attempts/{aid}/hint")
def hint(aid:int):
    with connect() as c:
        _,item=load_attempt(c,aid)
        special=item["source"]=="endgame"
    if special:
        from chessbuilder.endgames import endgame_hint
        return endgame_hint(aid)
    if item["source"]=="book":
        prepare_book_attempt(aid)
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        a,t=load_attempt(c,aid)
        if a["status"]!="active":raise HTTPException(409,"Tentativa encerrada")
        answers=json.loads(a["answers"])
        pv=next(p for p in attempt_solution(c,a,t)["lines"] if p[:len(answers)]==answers and len(p)>len(answers))
        m=pv[len(answers)]
        hints=a["hints"]+1
        c.execute("UPDATE training_attempts SET hints=? WHERE id=?",(hints,aid))
        return {"hint":"Peça na casa "+m[:2] if hints==1 else "Destino "+m[2:4] if hints==2 else "Lance "+m,"hints":hints,"from":m[:2],"to":m[2:4] if hints>=2 else None}

@router.post("/attempts/{aid}/reveal")
def reveal(aid:int):
    prepare_book_attempt(aid)
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        a,t=load_attempt(c,aid)
        if expired := expire_clock(c,a,t,datetime.now(timezone.utc)):return expired
        if a["status"]=="active":finish(c,a,"abandoned",json.loads(a["answers"]))
        a,t=load_attempt(c,aid)
        return state(a,t,conn=c)

class MasterGenerate(BaseModel):
    limit:int=Field(default=50,ge=1,le=200)
    offset:int=Field(default=0,ge=0)

@router.post("/generate-masters")
def generate_masters(body:MasterGenerate):
    added=0;scanned=0;eligible=0
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("UPDATE training_items SET active=0 WHERE source='historical' AND kind='historical_tactics' AND json_extract(evidence,'$.previous_error') IS NULL")
        scope=" FROM games g WHERE g.source='historical' AND EXISTS(SELECT 1 FROM historical_entries e JOIN historical_corpora h ON h.id=e.corpus_id WHERE e.game_id=g.id AND (h.edition LIKE 'Champion:%' OR h.edition LIKE 'WorldChamp%' OR h.edition LIKE 'FideChamp%' OR h.edition LIKE 'PCAChamp%')) AND EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND "+saved_sql()+">0)"
        total=c.execute("SELECT COUNT(*)"+scope).fetchone()[0]
        for g in c.execute("SELECT g.*"+scope+" ORDER BY g.id LIMIT ? OFFSET ?",(body.limit,body.offset)).fetchall():
            scanned+=1;job=select_job(c,g["id"]);analyses=get_analyses(c,job)
            b=chess.Board(g["initial_fen"])
            prior=None
            for m in c.execute("SELECT ply,uci FROM moves WHERE game_id=? ORDER BY ply",(g["id"],)):
                a=analyses.get(m["ply"]);move=chess.Move.from_uci(m["uci"])
                if prior and a and a.get("perspective")==("white" if b.turn else "black"):
                    pa,pm,pb=prior
                    loss=metrics(pa) if pa else None
                    if loss and loss["win_loss"]>=10 and pa["played"].get("pv",[])[:1]==[pm.uci()]:
                        d=diagnose(pb,pm,pa)
                        themes={x["theme"] for x in d["findings"] if x["confidence"]=="line_witness" and x["kind"]=="allowed"}
                        solutions=verified_solutions(b,a)
                        # Require a concrete gain or demonstrated mate and a unique first move
                        # among searched candidates; abstain from generic positional improvements.
                        alternatives=[s for s in a.get("alternatives",[]) if s.get("pv") and s["pv"][0]!=a["best"].get("pv",[None])[0] and (s.get("depth") or 0)>=10]
                        firsts={pv[0] for pv in solutions}
                        if b.ply()>=6 and themes and len(firsts)==1 and (alternatives or b.legal_moves.count()==1) and all(not equivalent(a["best"],s) and win_percent(a["best"]) is not None and win_percent(s) is not None and win_percent(a["best"])-win_percent(s)>=5 for s in alternatives):
                            pv=solutions[0]
                            value={1:1,2:3,3:3,4:5,5:9,6:0}
                            def balance(pos):
                                return sum(value[p.piece_type]*(1 if p.color==b.turn else -1) for p in pos.piece_map().values())
                            steps=legal_line(b,pv[:7])
                            winning_mate=(a["best"].get("mate") or 0)>0 and any(step[2].is_checkmate() for step in steps)
                            # Material gain must survive the immediate reply when one exists.
                            gains=[(i,step) for i,step in enumerate(steps) if i%2==0 and balance(step[2])-balance(b)>=1 and (i+1==len(steps) or balance(steps[i+1][2])-balance(b)>=1)]
                            if winning_mate or gains:
                                stop=next((i for i,s in enumerate(steps) if s[2].is_checkmate()),gains[0][0] if gains else 0)
                                line=pv[:stop+1]
                                if len(line)%2==1:
                                    eligible+=1
                                    key=digest(["master-tactics-v2",g["id"],m["ply"],line])
                                    added+=insert_item(c,"historical",g["id"],m["ply"],job["id"],b,"historical_tactics",sorted(themes),[line],{"historical_san":b.san(move),"engine_best":a["best"],"diagnosis":d,"mode":"line","source_game":g["id"],"previous_error":pm.uci()},None,key)
                prior=(a,move,b.copy())
                b.push(move)
    return {"added":added,"eligible":eligible,"games_scanned":scanned,"games_with_analysis":total,"next_offset":body.offset+scanned if body.offset+scanned<total else None}

@router.get("/difficulty")
def training_difficulty():
    with connect() as c:return difficulty_profile(c)


def session_candidates(c, sources, theme, start, end, phase_name, tactics_only, exclude=None):
    args = []
    clause = eligible_sql()
    if tactics_only:
        clause += " AND t.source IN (?,?,?,?)";args.extend(TACTICAL_SOURCES)
    if sources:
        marks = ",".join("?" for _ in sources)
        clause += f" AND t.source IN ({marks})"
        args.extend(sources)
    if phase_name:
        if phase_name not in PHASES:
            raise HTTPException(422,"Fase inválida")
        clause += " AND t.phase=?";args.append(phase_name)
    if theme:
        register_theme_filter(c)
        clause += " AND has_exercise_theme(t.themes,t.source,?)";args.append(theme)
    if start:
        clause += " AND substr(COALESCE(g.played_at,t.created_at),1,10)>=?";args.append(start)
    if end:
        clause += " AND substr(COALESCE(g.played_at,t.created_at),1,10)<=?";args.append(end)
    if exclude is not None:
        clause += " AND t.id<>?";args.append(exclude)
    sql = """SELECT t.*,EXISTS(SELECT 1 FROM training_attempts a
        WHERE a.item_id=t.id AND a.status IN ('passed','failed')) AS attempted
        FROM training_items t LEFT JOIN games g ON g.id=t.game_id WHERE """ + clause
    return sql,args


@router.get("/session-items")
def session_items(source:str="",theme:str="",start:str="",end:str="",exclude:int|None=None,tactics_only:bool=False,limit:int=Query(100,ge=1,le=200),phase_name:str="",difficulty:DifficultyMode="off",seen:str=""):
    ids=seen.split(",") if seen else []
    if len(ids)>200 or any(not item.isascii() or not item.isdigit() or len(item)>18 for item in ids):
        raise HTTPException(422,"Histórico da sessão inválido")
    with connect() as c:
        sql,args=session_candidates(c,(source,) if source else (),theme,start,end,phase_name,tactics_only,exclude)
        if difficulty!="off":
            c.execute("BEGIN")
            return [{**public_item(row),"adaptive":info} for row,info in adaptive_selection(c,c.execute(sql,args),difficulty,limit,[int(item) for item in ids])]
        rows=c.execute(sql+" ORDER BY attempted,t.id DESC LIMIT ?",(*args,limit))
        return [public_item(r) for r in rows]


class TacticsSelection(BaseModel):
    source: Literal["","personal","historical","lichess","book"] = ""
    sources: list[Literal["personal","historical","lichess","book"]] | None = Field(default=None, min_length=1, max_length=4)
    personal_objective: Literal["correction","refutation"] | None = None
    theme: str = Field(default="", max_length=120)
    phase_name: Literal["","opening","middlegame","endgame"] = ""
    start: date | None = None
    end: date | None = None
    difficulty: Literal["easy","normal","hard"] = "normal"
    seen: list[int] = Field(default_factory=list)
    after: int | None = Field(default=None, ge=1)


@router.post("/tactics/next")
def next_tactic(body: TacticsSelection):
    if any(not 0 < item <= 2**63-1 for item in body.seen):
        raise HTTPException(422,"Histórico da sessão inválido")
    if body.start and body.end and body.start>body.end:
        raise HTTPException(422,"A data inicial deve vir antes da data final")
    with connect() as c:
        c.execute("BEGIN")
        if body.seen or body.after is not None:
            attempt = c.execute("SELECT item_id,status FROM training_attempts WHERE id=?", (body.after,)).fetchone()
            if not body.seen or not attempt or attempt["item_id"]!=body.seen[-1] or attempt["status"]=="active":
                raise HTTPException(409,"Encerre a posição atual antes de avançar")
        sources = body.sources or ((body.source,) if body.source else ())
        sql,args = session_candidates(c,sources,body.theme,body.start.isoformat() if body.start else "",
                                      body.end.isoformat() if body.end else "",body.phase_name,True)
        if body.personal_objective == "correction":
            sql += " AND (t.source!='personal' OR t.kind!='refutation')"
        elif body.personal_objective == "refutation":
            sql += " AND (t.source!='personal' OR t.kind='refutation')"
        choice = adaptive_selection(c,c.execute(sql,args),body.difficulty,1,body.seen,sample=True)
        if not choice:
            return None
        row,info = choice[0]
        return {**public_item(row),"adaptive":info}


def attempt_stats(c):
    rows=c.execute("""SELECT a.*,t.source,t.themes,t.fen FROM training_attempts a JOIN training_items t ON t.id=a.item_id WHERE a.finished_at IS NOT NULL AND a.correct IS NOT NULL ORDER BY a.finished_at,a.id""").fetchall()
    seen=set();first=[];repeat=[]
    for r in rows:
        position=" ".join(r["fen"].split()[:4])
        target=repeat if position in seen else first
        seen.add(position);target.append(r)
    def stats(xs):
        n=len(xs);k=sum(r["correct"]==1 and r["hints"]==0 for r in xs)
        return {"attempts":n,"unassisted_correct":k,"rate":round(k/n,4) if n else None}
    by_source={}
    for source in ("personal","lichess","endgame","opening","endgame_recognition","historical","book"):
        by_source[source]={"novel":stats([r for r in first if r["source"]==source]),"repeat":stats([r for r in repeat if r["source"]==source])}
    last_by_position={};delayed=[]
    for r in rows:
        key=" ".join(r["fen"].split()[:4])
        when=datetime.fromisoformat(r["finished_at"])
        if key in last_by_position and (when-last_by_position[key]).total_seconds()>=3*86400:
            delayed.append(r)
        last_by_position[key]=when
    return {"novel":stats(first),"repeat":stats(repeat),"retention_3d":stats(delayed),"by_source":by_source,"unseen_external":by_source["lichess"]["novel"],"elapsed_minutes":round(sum(r["elapsed_ms"] or 0 for r in rows)/60000,1)}


def performance_attempts(c,source,start,end=None):
    sql="""SELECT a.id,a.item_id,a.finished_at,a.correct,a.hints,t.themes,t.source,t.phase,g.speed
            FROM training_attempts a JOIN training_items t ON t.id=a.item_id LEFT JOIN games g ON g.id=t.game_id
            WHERE a.status IN ('passed','failed','abandoned') AND a.correct IS NOT NULL AND a.finished_at>=?"""
    args=[start]
    if end:sql+=" AND a.finished_at<?";args.append(end)
    if source:sql+=" AND t.source=?";args.append(source)
    return c.execute(sql+" ORDER BY a.finished_at DESC,a.id DESC",args)


def attempt_context(row):
    tags=json.loads(row["themes"])
    phase=next((tag for tag in PHASES if row["source"]=="lichess" and tag in tags),row["phase"])
    return exercise_themes(tags,row["source"]),phase,row["speed"] or "unknown"


@router.get("/performance/timeline")
def training_timeline(interval:Interval="month",periods:int=Query(12,ge=2,le=60),end:date|None=None,tz:str="UTC",source:str=""):
    window=calendar_window(interval,periods,end,tz)
    with connect() as c:
        def events():
            for row in performance_attempts(c,source,*query_bounds(window)):
                themes,phase,speed=attempt_context(row)
                for theme in themes:
                    yield row["finished_at"],"own",theme,phase,speed,row["correct"]==1
        return timeline(window,events())


@router.get("/performance")
def performance(source:str="",days:int=Query(30,ge=1,le=36500),include_positions:bool=False):
    today=datetime.now(timezone.utc)
    cutoff=(today-timedelta(days=days)).isoformat()
    with connect() as c:
        c.execute("BEGIN")
        rows=performance_attempts(c,source,cutoff).fetchall()
        groups={};by_context={}
        for r in rows:
            themes,position_phase,speed=attempt_context(r)
            for theme in themes:
                group=groups.setdefault(theme,{"theme":theme,"attempts":0,"correct":0})
                group["attempts"]+=1;group["correct"]+=int(r["correct"]==1)
                context=by_context.setdefault((theme,position_phase,speed),[])
                context.append({"attempt_id":r["id"],"item_id":r["item_id"],"finished_at":r["finished_at"],
                                "correct":bool(r["correct"]),"hints":r["hints"],"source":r["source"]})
        pending=c.execute("SELECT COUNT(*) FROM training_items t WHERE t.active=1"+(" AND t.source=?" if source else "")+" AND EXISTS(SELECT 1 FROM training_attempts a WHERE a.item_id=t.id AND a.correct=0 AND a.status!='active' AND a.id=(SELECT MAX(b.id) FROM training_attempts b WHERE b.item_id=t.id AND b.status IN ('passed','failed','abandoned')))",([source] if source else [])).fetchone()[0]
        correct=sum(r["correct"]==1 for r in rows)
        contexts=[]
        for (theme,position_phase,speed),attempts in by_context.items():
            successes=sum(r["correct"] for r in attempts)
            contexts.append({"theme":theme,"phase":position_phase,"speed":speed,"attempts":len(attempts),
                             "correct":successes,"incorrect":len(attempts)-successes,
                             "unique_items":len({r["item_id"] for r in attempts}),
                             **({"positions":attempts} if include_positions else {})})
        from chessbuilder.adaptive import practice_profile
        return {"attempts":len(rows),"correct":correct,"incorrect":len(rows)-correct,
                "unique_items":len({r["item_id"] for r in rows}),"repeat":pending,
                "themes":sorted(groups.values(),key=lambda x:(-x["attempts"],x["theme"])),
                "contexts":sorted(contexts,key=lambda x:(-x["attempts"],x["theme"],x["phase"],x["speed"])),
                **({"practice":attempt_stats(c),"adaptive_practice":practice_profile(c,today.date())} if include_positions else {})}

@router.get("/attempts/{aid}")
def review_attempt(aid:int):
    with connect() as c:
        c.execute("BEGIN")
        attempt,item=load_attempt(c,aid)
        if attempt["correct"] is None or attempt["finished_at"] is None:
            raise HTTPException(409,"Tentativa sem resultado para revisar")
        return state(attempt,item,conn=c)

@router.post("/attempts/{aid}/skip")
def skip_attempt(aid:int):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE");a,t=load_attempt(c,aid)
        if expired := expire_clock(c,a,t,datetime.now(timezone.utc)):return expired
        if a["status"]!="active":return state(a,t,conn=c)
        return neutral_attempt(c,a,t,"Posição pulada; não contabilizada como erro.")

class HistoricalStudy(BaseModel):
    game_id:int=Field(ge=1)
    ply:int=Field(ge=0)
    mode:str=Field(default="historical",pattern="^(historical|engine)$")

@router.post('/historical-study')
def historical_study(body:HistoricalStudy):
    from chessbuilder.explorer import qualified_model_sql
    with connect() as c:
        game=c.execute('SELECT g.* FROM games g WHERE g.id=? AND '+qualified_model_sql(),(body.game_id,)).fetchone()
        if not game:raise HTTPException(404,'Partida qualificada não encontrada')
        fen=game['initial_fen'] if body.ply==0 else None
        if body.ply:
            pos=c.execute('SELECT fen_after FROM moves WHERE game_id=? AND ply=?',(body.game_id,body.ply)).fetchone()
            if not pos:raise HTTPException(404,'Posição não encontrada')
            fen=pos['fen_after']
        board=chess.Board(fen)
        if phase(board)!='middlegame':raise HTTPException(422,'Posição fora do meio-jogo')
        moves=[r[0] for r in c.execute('SELECT uci FROM moves WHERE game_id=? AND ply>? ORDER BY ply LIMIT 3',(body.game_id,body.ply))]
        if len(moves)%2==0:moves=moves[:-1]
        if not moves:raise HTTPException(422,'Partida sem continuação para praticar')
        job=None;payload=None
        if body.mode=='engine':
            job=select_job(c,body.game_id)
            payload=get_analyses(c,job).get(body.ply+1) if job else None
            solutions=verified_solutions(board,payload) if payload else []
            if not solutions:raise HTTPException(409,'Esta posição ainda não tem análise profunda suficiente. Analise a partida antes de praticar com o motor.')
            solutions=[pv[:min(5,len(pv) if len(pv)%2 else len(pv)-1)] for pv in solutions]
            title='Encontre uma continuação avaliada pelo motor'
        else:
            solutions=[moves];title='Reproduza a continuação da partida'
        key=digest(['historical-study-v2',body.game_id,body.ply,body.mode,solutions])
        insert_item(c,'historical_study',body.game_id,body.ply+1,job['id'] if job else None,board,'historical_line',['middlegame'],solutions,{'title':title,'source_game':body.game_id,'mode':body.mode,'reference':payload.get('best') if payload else None},None,key)
        return {'item_id':c.execute('SELECT id FROM training_items WHERE item_key=?',(key,)).fetchone()[0]}


class AttemptEvaluation(BaseModel):
    step:int=Field(ge=0)
    line:int|None=Field(default=None,ge=0)

@router.post("/attempts/{aid}/evaluate")
def evaluate_attempt(aid:int,body:AttemptEvaluation):
    with connect() as c:
        a,t=load_attempt(c,aid)
        if a["status"]=="active":raise HTTPException(409,"Avaliação disponível após encerrar o exercício")
        context=timeline_root(c,t)
        history=[m.uci() for m in context.move_stack]
        continuation=json.loads(a["answers"])
        if body.line is not None:
            solutions=attempt_solution(c,a,t)["lines"]
            if body.line>=len(solutions):raise HTTPException(422,"Variante inválida")
            continuation=solutions[body.line]
        moves=history+continuation
        if body.step>len(moves):raise HTTPException(422,"Lance fora do histórico")
        board=reconstruct(context.root().fen(),moves[:body.step])
    from chessbuilder.explore import evaluate_board
    return evaluate_board(board,multipv=1)
