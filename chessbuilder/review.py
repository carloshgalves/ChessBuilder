import json
import math
import chess
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import PlainTextResponse
from chessbuilder.game_dates import date_filters
from chessbuilder.perspective import perspectives, seat_filter
from chessbuilder.db import connect
from chessbuilder.replay_timing import annotate_timing
from chessbuilder.integrity import saved_sql,total_sql,complete_sql,valid_sql
router=APIRouter(prefix="/api")

METRIC_VERSION="win-loss-mean-v2"

def win_percent(score):
    mate=score.get("mate")
    if mate is not None: return 100.0 if mate>0 else 0.0
    cp=score.get("cp")
    if cp is None: return None
    return 100/(1+math.exp(-0.00368208*max(-10000,min(10000,cp))))

def expected_score(score):
    wdl=score.get("wdl")
    if (not isinstance(wdl,(tuple,list)) or len(wdl)!=3
        or not all(isinstance(n,int) and n>=0 for n in wdl) or sum(wdl)<=0):
        return None
    return (wdl[0]+wdl[1]/2)/sum(wdl)

def metrics(payload):
    best,played=payload["best"],payload["played"]
    before,after=win_percent(best),win_percent(played)
    if before is None or after is None: return None
    loss=max(0,before-after)
    accuracy=100.0 if loss==0 else max(0,min(100,103.1668*math.exp(-0.04354*loss)-3.1669))
    cp=max(0,best["cp"]-played["cp"]) if all(x.get("cp") is not None and x.get("mate") is None for x in (best,played)) else None
    e_before,e_after=expected_score(best),expected_score(played)
    expected_loss=max(0,e_before-e_after) if e_before is not None and e_after is not None else None
    return {"accuracy":accuracy,"win_loss":loss,"cp_loss":cp,"expected_score_loss":expected_loss,"classification":"blunder" if loss>=20 else "mistake" if loss>=10 else "inaccuracy" if loss>=5 else "good","before":before,"after":after}

def mean(values):
    return round(sum(values)/len(values),2) if values else None

def summarize(analyses,moves=None):
    analyses=list(analyses)
    result={}
    for color in ("white","black"):
        sample=[a for a in analyses if a["perspective"]==color]
        vals=[m for a in sample if (m:=metrics(a)) is not None]
        total=sum(move["color"]==color for move in moves) if moves is not None else len(sample)
        summary={"analysed":len(vals),"total":total}
        for name,field in (("accuracy","accuracy"),("acpl","cp_loss"),("expected_score_loss","expected_score_loss")):
            values=[m[field] for m in vals if m[field] is not None]
            summary[name]=mean(values)
            summary[name+"_n"]=len(values)
        result[color]=summary
    return result

JOB_ORDER="CASE WHEN "+complete_sql()+" THEN 0 ELSE 1 END, "+saved_sql()+" DESC, CASE json_extract(j.settings,'$.level') WHEN 'detailed' THEN 2 WHEN 'deep' THEN 1 ELSE 0 END DESC, CASE COALESCE(json_extract(j.settings,'$.search_policy'),'classic') WHEN 'classic' THEN 0 ELSE 1 END, j.id DESC"
def select_job(c,gid):
    return c.execute("SELECT j.* FROM jobs j WHERE j.game_id=? AND "+saved_sql()+">0 ORDER BY "+JOB_ORDER+" LIMIT 1",(gid,)).fetchone()

def get_analyses(c,job):
    return {r["ply"]:json.loads(r["payload"]) for r in c.execute("SELECT a.ply,a.payload FROM move_analysis a JOIN jobs j ON j.id=a.job_id JOIN moves m ON m.game_id=j.game_id AND m.ply=a.ply WHERE a.job_id=? AND ("+valid_sql()+") ORDER BY a.ply",(job["id"],))} if job else {}

def game_status_sql():
    return ("CASE WHEN NOT EXISTS(SELECT 1 FROM moves m WHERE m.game_id=g.id) THEN 'no_moves' "
        "WHEN EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND "+complete_sql()+") THEN 'done' "
        "WHEN EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND j.status='running') THEN 'running' "
        "WHEN EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND j.status='queued') THEN 'queued' "
        "WHEN EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND "+saved_sql()+">0) THEN 'partial' "
        "WHEN EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND j.status='failed') THEN 'failed' "
        "ELSE 'unanalysed' END")

def filters(source=None,speed=None,color=None,result=None,opening=None,search=None,start=None,end=None,status=None,account_id=None,tz="UTC"):
    clauses=[];args=[]
    for column,value in (("source",source),("speed",speed),("result",result)):
        if column=="source" and value=="nonhistorical":clauses.append("g.source!='historical'")
        elif value is not None and value!="": clauses.append("g."+column+"=?");args.append(value)
    seats,params=seat_filter(account_id,color)
    clauses.extend(seats);args.extend(params)
    if opening:
        clauses.append("(g.opening LIKE ? OR g.eco LIKE ?)");args.extend(["%"+opening+"%"]*2)
    if search:
        clauses.append("(g.white LIKE ? OR g.black LIKE ?)");args.extend(["%"+search+"%"]*2)
    date_filters(clauses,args,start,end,tz)
    if status: clauses.append(game_status_sql()+"=?");args.append(status)
    return (" WHERE "+" AND ".join(clauses) if clauses else ""),args

@router.get("/games")
def games(source:str|None=None,speed:str|None=None,color:str|None=None,result:str|None=None,opening:str|None=None,search:str|None=None,start:str|None=None,end:str|None=None,status:str|None=None,account_id:int|None=None,limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0),tz:str="UTC"):
    where,args=filters(source,speed,color,result,opening,search,start,end,status,account_id,tz)
    with connect() as c:
        c.execute("BEGIN")
        rows=c.execute("SELECT g.id,g.source,g.played_at,g.date_uncertain,g.speed,g.white,g.black,g.white_rating,g.black_rating,g.result,g.player_color,g.opening,g.eco,"+game_status_sql()+" AS analysis_status FROM games g"+where+" ORDER BY g.played_at DESC,g.id DESC LIMIT ? OFFSET ?",(*args,limit,offset))
        return perspectives(c,rows,account_id)

def position_status(board):
    outcome=board.outcome()
    return {"turn":"white" if board.turn else "black","check":board.is_check(),
            "result":outcome.result() if outcome else None,
            "termination":outcome.termination.name if outcome else None}

def line(board,pv,*,include_position=False):
    b=board.copy()
    result=[]
    for uci in pv:
        try:
            move=chess.Move.from_uci(uci)
        except ValueError:
            break
        if move not in b.legal_moves: break
        san=b.san(move);b.push(move)
        step={"uci":uci,"san":san,"fen":b.fen()}
        if include_position:
            step["position"]=position_status(b)
        result.append(step)
    return result

@router.get("/games/{game_id}")
def detail(game_id:int,job_id:int|None=None):
    with connect() as c:
        c.execute("BEGIN")
        game=c.execute("SELECT * FROM games WHERE id=?",(game_id,)).fetchone()
        if not game: raise HTTPException(404,"Partida não encontrada")
        moves=[dict(r) for r in c.execute("SELECT * FROM moves WHERE game_id=? ORDER BY ply",(game_id,))]
        job=select_job(c,game_id)
        available=[dict(j) for j in c.execute("SELECT j.id,j.settings,j.status,"+saved_sql()+" AS saved FROM jobs j WHERE j.game_id=? AND "+saved_sql()+">0 ORDER BY "+JOB_ORDER,(game_id,))]
        if job_id is not None:
            job=c.execute("SELECT j.* FROM jobs j WHERE j.game_id=? AND j.id=? AND "+saved_sql()+">0",(game_id,job_id)).fetchone()
            if not job:raise HTTPException(404,"Análise salva não encontrada nesta partida")
        analyses=get_analyses(c,job)
        active=c.execute("SELECT id,status,error FROM jobs WHERE game_id=? AND status IN ('queued','running') ORDER BY id DESC LIMIT 1",(game_id,)).fetchone()
        latest=c.execute("SELECT id,status,error FROM jobs WHERE game_id=? ORDER BY id DESC LIMIT 1",(game_id,)).fetchone()
    timing=annotate_timing(game,moves)
    from chessbuilder.tactics import diagnose,phase
    from chessbuilder.strategy import diagnose_strategy
    board=chess.Board(game["initial_fen"])
    initial_position=position_status(board)
    for move in moves:
        a=analyses.get(move["ply"])
        if a and a.get("perspective")!=move["color"]:a=None
        move["phase"]=phase(board)
        move["analysis"]=a
        if a:
            move["metrics"]=metrics(a)
            move["diagnosis"]=diagnose(board,chess.Move.from_uci(move["uci"]),a)
            move["strategy"]=diagnose_strategy(board,chess.Move.from_uci(move["uci"]),a)
            move["best_line"]=line(board,a["best"]["pv"],include_position=True)
            move["played_line"]=line(board,a["played"]["pv"],include_position=True)
            move["variations"]=[line(board,v["pv"],include_position=True) for v in a["alternatives"]]
        board.push_uci(move["uci"])
        move["position"]=position_status(board)
    from chessbuilder.historical_metadata import event_metadata
    metadata=event_metadata(None,game["pgn"],game["white"],game["black"],game["played_at"])
    return {"game":{**{k:game[k] for k in game.keys() if k!="pgn"},"event":metadata["event"],"year":metadata["year"]},"moves":moves,"initial_position":initial_position,"job":dict(job) if job else None,"available_jobs":available,"metrics":summarize((m["analysis"] for m in moves if m["analysis"]),moves),"metric_version":METRIC_VERSION,"timing":timing,"coverage":{"saved":len(analyses),"total":len(moves),"status":"no_moves" if not moves else "complete" if len(analyses)==len(moves) else "partial" if analyses else "unanalysed"},"active_job":dict(active) if active else None,"latest_job":dict(latest) if latest else None}

@router.get("/games/{game_id}/pgn",response_class=PlainTextResponse)
def export(game_id:int):
    with connect() as c:
        row=c.execute("SELECT pgn FROM games WHERE id=?",(game_id,)).fetchone()
    if not row: raise HTTPException(404,"Partida não encontrada")
    return PlainTextResponse(row[0],headers={"Content-Disposition":f'attachment; filename="game-{game_id}.pgn"'})
