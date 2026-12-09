"""Local-first theoretical endgames and resumable play against exact or engine opposition."""
import json
import os
import threading
from datetime import datetime,timezone
from pathlib import Path
import chess
import chess.engine
import chess.syzygy
import httpx
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from chessbuilder.db import connect
from chessbuilder.engine import executable,serialize
from chessbuilder.training import insert_item,load_attempt,state,finish,reconstruct,expire_clock,renew_clock

router=APIRouter(prefix="/api/endgames")
LOCK=threading.Lock()
VERSION="endgame-v1"
# Original illustrative positions; no third-party book text or diagram is reproduced.
# Targets are training objectives, not asserted tablebase verdicts.
CATALOG=[
 ("queen","Mate de dama","7k/8/8/8/8/4K3/3Q4/8 w - - 0 1","win",1,"Restrinja o rei adversário e aproxime o seu rei; evite afogamento."),
 ("rook","Mate de torre","7k/8/8/8/8/4K3/3R4/8 w - - 0 1","win",1,"Use a torre para cortar o rei e o próprio rei para reduzir a área."),
 ("square","Regra do quadrado","7k/8/8/2P5/8/8/8/K7 w - - 0 1","win",1,"Compare a distância do rei defensor à casa de promoção."),
 ("opposition","Oposição e casas-chave","8/8/4k3/8/4K3/4P3/8/8 w - - 0 1","draw",2,"Identifique a oposição e as casas de entrada antes de escolher o lance."),
 ("zugzwang","Zugzwang de peões","8/8/4k3/8/4K3/4P3/8/8 b - - 0 1","draw",2,"Observe como a obrigação de mover muda as casas disponíveis."),
 ("lucena","Estrutura de Lucena","1K6/1P1k4/8/8/8/8/r7/7R w - - 0 1","win",4,"Procure cortar o rei defensor e construir uma ponte contra os xeques laterais."),
 ("philidor","Estrutura de Philidor","4k3/8/7r/4K3/4P3/8/8/R7 b - - 0 1","draw",4,"A torre defensora controla a sexta fileira; depois, considere xeques por trás."),
 ("bishops","Bispos de cores opostas","4k3/8/2b5/4P3/3B4/4K3/8/8 b - - 0 1","draw",3,"Bloqueie o avanço do peão e evite entregar casas de entrada."),
 ("knight","Cavalo e peão","7k/8/4K3/4P3/8/3N4/8/8 w - - 0 1","win",3,"Coordene rei e cavalo para apoiar a promoção."),
 ("two-rooks","Mate com duas torres","4k3/8/8/8/8/8/R6R/4K3 w - - 0 1","win",1,"Use as torres para reduzir as fileiras livres alternadamente."),
 ("two-rooks-2","Mate com duas torres — rei no centro","8/8/8/4k3/8/8/R6R/2K5 w - - 0 1","win",1,"Restrinja o rei e proteja as torres de ataques."),
 ("two-bishops","Mate com dois bispos","7k/8/8/8/8/4K3/2BB4/8 w - - 0 1","win",3,"Coordene bispos e rei para reduzir o espaço."),
 ("bishop-knight","Mate com bispo e cavalo","7k/8/8/8/8/4K3/2BN4/8 w - - 0 1","win",5,"Conduza o rei ao canto da cor do bispo."),
 ("queen-rook","Dama contra torre","7k/8/8/8/8/4K3/3Q4/r7 w - - 0 1","win",4,"Separe a torre do rei defensor e procure garfos."),
 ("pawn-promotion","Rei e peão — promoção","8/4k3/8/3KP3/8/8/8/8 w - - 0 1","win",2,"Conquiste casas-chave e use a oposição."),
 ("rook-pawn-defense","Torre e peão contra torre — defesa","4k3/8/8/4P3/4K3/7r/8/R7 b - - 0 1","draw",4,"Use a atividade da torre e impeça o avanço do rei."),
 ("queen-pawn","Dama contra peão avançado","8/8/8/4K3/8/8/2p2Q2/1k6 w - - 0 1","win",3,"Controle a promoção antes de aproximar o rei."),
 ("mixed","Torre contra peão","8/4k3/8/8/4p3/8/4K3/R7 w - - 0 1","win",3,"Avalie se a torre pode conter o peão sem abandonar o rei."),
]
def catalog_board(entry,variant):
    b=chess.Board(entry[2])
    if variant%2:b=b.transform(chess.flip_horizontal)
    if variant>=2:b=b.mirror()
    if not b.is_valid():raise RuntimeError("Invalid curated position: "+entry[0])
    return b

def exact_value(board,allow_remote=False):
    # Outcome is always from the side to move. A claimable draw is
    # automatically accepted by the training opponent.
    terminal=board.outcome(claim_draw=True)
    if terminal:return {"wdl":0 if terminal.winner is None else 2 if terminal.winner==board.turn else -2,"dtz":0,"effective":0 if terminal.winner is None else 1 if terminal.winner==board.turn else -1,"source":"rules"}
    if len(board.piece_map())>7 or board.castling_rights:return None
    wdl=dtz=None;source=None
    folder=os.environ.get("CHESSBUILDER_SYZYGY_DIR")
    if folder and Path(folder).is_dir():
        try:
            with chess.syzygy.open_tablebase(folder) as tb:
                wdl=tb.probe_wdl(board);source="syzygy"
                try:dtz=tb.probe_dtz(board)
                except KeyError:pass
        except (KeyError,OSError,ValueError):pass
    if wdl is None and allow_remote:
        try:
            r=httpx.get("https://tablebase.lichess.ovh/standard",params={"fen":board.fen()},timeout=5)
            r.raise_for_status();data=r.json()
            wdl={"win":2,"cursed-win":1,"draw":0,"blessed-loss":-1,"loss":-2}.get(data.get("category"))
            dtz=data.get("dtz");source="lichess"
        except (httpx.HTTPError,ValueError,TypeError):pass
    if wdl is None:return None
    # WDL ±1 is a 50-move draw. Without sufficient DTZ evidence at a
    # nonzero clock, do not certify a win/loss near the claim boundary.
    effective=0 if abs(wdl)<2 else (1 if wdl>0 else -1)
    if abs(wdl)==2 and board.halfmove_clock and (dtz is None or board.halfmove_clock+abs(dtz)>100):effective=None
    return {"wdl":wdl,"dtz":dtz,"effective":effective,"source":source}

def engine_move(board):
    path=executable()
    if not path:raise HTTPException(409,"Instale Stockfish ou configure Syzygy para continuar.")
    e=None
    try:
        e=chess.engine.SimpleEngine.popen_uci(path,timeout=10)
        e.configure({"Threads":1,"Hash":32})
        result=e.play(board,chess.engine.Limit(nodes=80000,time=1.5))
        if result.move not in board.legal_moves:raise HTTPException(503,"Motor não retornou lance legal.")
        return result.move
    except (OSError,chess.engine.EngineError,TimeoutError) as exc:raise HTTPException(503,"Stockfish indisponível.") from exc
    finally:
        if e:
            try:e.quit()
            except Exception:e.close()

def opponent_move(board,remote=False):
    # Only use tablebase ranking if every legal child has a known result.
    # Remote lookup is bounded to a single root request for the opponent.
    moves=[]
    if os.environ.get("CHESSBUILDER_SYZYGY_DIR"):
        for m in board.legal_moves:
            child=board.copy();child.push(m);v=exact_value(child)
            if not v or v["effective"] is None:break
            rank=-v["effective"]
            dtz=abs(v["dtz"]) if v["dtz"] is not None else 1000
            moves.append((rank,-dtz if rank>0 else dtz if rank<0 else -dtz,m.uci(),m))
        else:
            if moves:return max(moves,key=lambda x:x[:3])[3]
    if remote and len(board.piece_map())<=7 and not board.castling_rights:
        try:
            r=httpx.get("https://tablebase.lichess.ovh/standard",params={"fen":board.fen()},timeout=5);r.raise_for_status()
            for row in r.json().get("moves",[]):
                m=chess.Move.from_uci(row["uci"])
                if m in board.legal_moves:return m
        except (httpx.HTTPError,ValueError,KeyError,TypeError):pass
    return engine_move(board)

def category(key):
    if key in ("queen","rook","two-rooks","two-rooks-2","two-bishops","bishop-knight"):return "mates"
    if key in ("square","opposition","zugzwang","pawn-promotion"):return "pawns"
    if key in ("bishops","knight"):return "minor"
    if key in ("lucena","philidor","mixed","rook-pawn-defense"):return "rooks"
    return "queens"

@router.get("/catalog")
def catalog():
    return [{"category":category(e[0]),"topic":"two-rooks" if e[0]=="two-rooks-2" else e[0],"key":e[0],"title":e[1],"fen":e[2],"goal":e[3],"difficulty":e[4],"theory":e[5],"variants":[catalog_board(e,i).fen() for i in range(4)],"provenance":"Original illustrative position; objective checked by tablebase when available."} for e in CATALOG]

class Start(BaseModel):
    key:str
    variant:int=Field(default=0,ge=0,le=3)
    remote:bool=False

@router.post("/prepare")
def prepare(body:Start):
    e=next((x for x in CATALOG if x[0]==body.key),None)
    if not e:raise HTTPException(404,"Final não encontrado")
    b=catalog_board(e,body.variant);v=exact_value(b,body.remote)
    goal=e[3]
    if v and v["effective"] is not None:
        goal="win" if v["effective"]==1 else "draw" if v["effective"]==0 else "survive"
    key=f"{VERSION}:{e[0]}:{body.variant}:{int(body.remote)}:{goal}"
    evidence={"title":e[1],"theory":e[5],"goal":goal,"remote":body.remote,"initial_value":v,"catalog_key":e[0]}
    with connect() as c:
        insert_item(c,"endgame",None,None,None,b,"endgame_"+goal,[e[0]],[],evidence,e[4],key)
        row=c.execute("SELECT id FROM training_items WHERE item_key=?",(key,)).fetchone()
    return {"item_id":row[0],"objective":goal,"evaluation":v,"fen":b.fen()}

def move_feedback(v, san, uci, ply):
    # exact_value() is from the NEXT side to move; report from the mover.
    effective = v["effective"] if v else None
    return {"san":san,"uci":uci,"ply":ply,"outcome":None if effective is None else {-1:"win",0:"draw",1:"loss"}[effective],
            "source":v["source"] if v else None,"wdl":-v["wdl"] if v else None,"dtz":v["dtz"] if v else None}

def store_feedback(c,aid,feedback):
    c.execute("""CREATE TABLE IF NOT EXISTS endgame_move_feedback(
        attempt_id INTEGER NOT NULL REFERENCES training_attempts(id) ON DELETE CASCADE,
        ply INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(attempt_id,ply))""")
    c.execute("INSERT INTO endgame_move_feedback VALUES(?,?,?)",(aid,feedback["ply"],json.dumps(feedback)))

def latest_feedback(c,aid):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='endgame_move_feedback'").fetchone():
        return None
    row=c.execute("SELECT payload FROM endgame_move_feedback WHERE attempt_id=? ORDER BY ply DESC LIMIT 1",(aid,)).fetchone()
    return json.loads(row[0]) if row else None

def defense_completed(board,user,goal,remote=False,initial=None):
    # Pedagogical completion, not a declaration of a rules-based draw.
    if goal!="draw" or initial is None or not initial.pieces(chess.PAWN,not user) or board.pieces(chess.PAWN,not user):return False
    if board.pieces(chess.PAWN,user):return False
    v=exact_value(board,remote)
    if v and v["effective"] is not None:return v["effective"]*(1 if board.turn==user else -1)>=0
    # Bare opposite-colour bishops: the target pawn has been neutralized.
    if len(board.piece_map())!=4:return False
    white=list(board.pieces(chess.BISHOP,chess.WHITE));black=list(board.pieces(chess.BISHOP,chess.BLACK))
    return bool(len(white)==len(black)==1 and bool(chess.BB_SQUARES[white[0]] & chess.BB_LIGHT_SQUARES)!=bool(chess.BB_SQUARES[black[0]] & chess.BB_LIGHT_SQUARES)
                and not board.is_check() and not any((lambda child: child.is_checkmate())(after_move(board,m)) for m in board.legal_moves))

def after_move(board,move):
    child=board.copy();child.push(move);return child

def play_answer(aid,body,received_at=None):
    received_at=received_at or datetime.now(timezone.utc)
    # Read and perform potentially slow searches outside the database write lock.
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        a,t=load_attempt(c,aid)
        if expired := expire_clock(c,a,t,received_at):return expired
        a,t=dict(a),dict(t)
    if t["source"]!="endgame" or a["status"]!="active":raise HTTPException(409,"Tentativa encerrada ou tipo incorreto")
    answers=json.loads(a["answers"])
    if len(answers)!=body.expected_ply:raise HTTPException(409,"Posição mudou")
    ev=json.loads(t["evidence"]);b=reconstruct(t["initial_fen"],json.loads(t["history"])+answers);user=b.turn
    try:m=chess.Move.from_uci(body.uci)
    except ValueError:raise HTTPException(422,"Lance inválido")
    if m not in b.legal_moves:raise HTTPException(422,"Lance ilegal")
    if not LOCK.acquire(blocking=False):raise HTTPException(409,"Outra análise em andamento")
    try:
        san=b.san(m);b.push(m);answers.append(m.uci())
        v=exact_value(b,ev["remote"])
        feedback=move_feedback(v,san,m.uci(),len(answers))
        bad=bool(body.retry and ((ev["goal"]=="win" and feedback["outcome"] in ("draw","loss")) or (ev["goal"]=="draw" and feedback["outcome"]=="loss")))
        if bad:
            from chessbuilder.training import mistake_schema
            with connect() as c:
                c.execute("BEGIN IMMEDIATE");current,t=load_attempt(c,aid)
                if current["status"]!="active" or current["answers"]!=a["answers"]:raise HTTPException(409,"Posição mudou")
                mistake_schema(c)
                c.execute("INSERT INTO training_mistakes(attempt_id,ply,uci,san) VALUES(?,?,?,?)",(aid,len(answers)-1,m.uci(),san))
                return {**state(current,t,conn=c),"feedback":"wrong","wrong_move":m.uci(),"move_feedback":feedback}
        initial=reconstruct(t["initial_fen"],json.loads(t["history"]))
        reached=not b.outcome(claim_draw=True) and defense_completed(b,user,ev["goal"],ev["remote"],initial)
        if not reached and not b.outcome(claim_draw=True):
            reply=opponent_move(b,ev["remote"]);b.push(reply);answers.append(reply.uci())
        outcome=b.outcome(claim_draw=True)
        reached=not outcome and (reached or defense_completed(b,user,ev["goal"],ev["remote"],initial))
    finally:LOCK.release()
    with connect() as c:
        c.execute("BEGIN IMMEDIATE");current,t=load_attempt(c,aid)
        if current["status"]!="active" or current["answers"]!=a["answers"]:raise HTTPException(409,"Posição mudou")
        if outcome or reached:
            win=bool(outcome and outcome.winner==user);draw=bool(outcome and outcome.winner is None)
            passed=reached or win or (draw and ev["goal"]!="win")
            finish(c,current,"passed" if passed else "failed",answers)
            if passed and c.execute("SELECT 1 FROM training_mistakes WHERE attempt_id=?",(aid,)).fetchone():c.execute("UPDATE training_attempts SET correct=0 WHERE id=?",(aid,))
        else:
            c.execute("UPDATE training_attempts SET answers=? WHERE id=?",(json.dumps(answers),aid))
            renew_clock(c,aid)
        store_feedback(c,aid,feedback)
        current,t=load_attempt(c,aid);result=state(current,t,conn=c)
    result["tablebase_after_move"]=v
    result["feedback"]="correct" if feedback["outcome"]=="win" or (ev["goal"]=="draw" and feedback["outcome"]=="draw") else None
    if outcome:result["result"]=outcome.result()
    if reached:result["completion_reason"]="Peão adversário neutralizado; objetivo defensivo alcançado."
    return result

def endgame_hint(aid):
    with connect() as c:
        a,t=load_attempt(c,aid);a,t=dict(a),dict(t)
    if a["status"]!="active":raise HTTPException(409,"Tentativa encerrada")
    b=reconstruct(t["initial_fen"],json.loads(t["history"])+json.loads(a["answers"]))
    if not LOCK.acquire(blocking=False):raise HTTPException(409,"Outra análise em andamento")
    try:m=opponent_move(b,json.loads(t["evidence"])["remote"])
    finally:LOCK.release()
    with connect() as c:
        c.execute("BEGIN IMMEDIATE");current,_=load_attempt(c,aid)
        if current["status"]!="active" or current["answers"]!=a["answers"]:raise HTTPException(409,"Posição mudou")
        n=current["hints"]+1;c.execute("UPDATE training_attempts SET hints=? WHERE id=?",(n,aid))
    return {"hint":"Considere "+b.san(m) if n>1 else "Considere a peça em "+chess.square_name(m.from_square),"hints":n,"from":chess.square_name(m.from_square),"to":chess.square_name(m.to_square) if n>1 else None}

class Recognition(Start):
    guess:int=Field(ge=-1,le=1)

@router.post("/recognize")
def recognize(body:Recognition):
    e=next((x for x in CATALOG if x[0]==body.key),None)
    if not e:raise HTTPException(404,"Final não encontrado")
    b=catalog_board(e,body.variant);v=exact_value(b,body.remote)
    if not v or v["effective"] is None:return {"graded":False,"evaluation":v}
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        key=f"{VERSION}:recognition:{e[0]}:{body.variant}"
        insert_item(c,"endgame_recognition",None,None,None,b,"recognition",[e[0]],[],{"title":e[1],"theory":e[5]},e[4],key)
        item=c.execute("SELECT id FROM training_items WHERE item_key=?",(key,)).fetchone()[0]
        c.execute("UPDATE training_items SET active=0 WHERE id=?",(item,))
        from chessbuilder.training import now
        stamp=now();correct=int(body.guess==v["effective"])
        c.execute("INSERT INTO training_attempts(item_id,started_at,finished_at,answers,hints,correct,elapsed_ms,status) VALUES(?,?,?,'[]',0,?,NULL,?)",(item,stamp,stamp,correct,"passed" if correct else "failed"))
    return {"graded":True,"correct":bool(correct),"evaluation":v}

class HistoricalEndgame(BaseModel):
    game_id:int=Field(ge=1)
    ply:int=Field(ge=1)
    goal:str=Field(pattern='^(win|draw)$')
    remote:bool=False

@router.post('/historical-prepare')
def historical_prepare(body:HistoricalEndgame):
    from chessbuilder.explorer import qualified_model_sql
    from chessbuilder.thematic_games import position_phase
    with connect() as c:
        row=c.execute('SELECT g.white,g.black,m.fen_after FROM games g JOIN moves m ON m.game_id=g.id WHERE g.id=? AND m.ply=? AND '+qualified_model_sql(),(body.game_id,body.ply)).fetchone()
        if not row:raise HTTPException(404,'Posição histórica qualificada não encontrada')
        b=chess.Board(row['fen_after'])
        if position_phase(b)!='endgame' or b.is_game_over():raise HTTPException(422,'Posição fora do final jogável')
        v=exact_value(b,body.remote)
        goal=('win' if v['effective']==1 else 'draw' if v['effective']==0 else 'survive') if v and v['effective'] is not None else body.goal
        evidence={'title':row['white']+' × '+row['black'],'theory':'Jogue a posição da partida. Sem tablebase, o objetivo escolhido não é uma avaliação exata.','goal':goal,'remote':body.remote,'initial_value':v,'source_game':body.game_id}
        key=f'historical-endgame-v1:{body.game_id}:{body.ply}:{goal}:{int(body.remote)}'
        insert_item(c,'endgame',body.game_id,body.ply,None,b,'endgame_'+goal,['historical'],[],evidence,None,key)
        return {'item_id':c.execute('SELECT id FROM training_items WHERE item_key=?',(key,)).fetchone()[0],'evaluation':v,'objective':goal}
