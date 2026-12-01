"""Position explorer and historical event navigation over the local corpus."""
import chess
from fastapi import APIRouter,HTTPException,Query
from chessbuilder.db import connect
from chessbuilder.review import filters
from chessbuilder.historical_metadata import ensure_metadata,category_clause
router=APIRouter(prefix="/api/explorer")

def board_key(fen):
    try:b=chess.Board(fen)
    except ValueError:raise HTTPException(422,"FEN inválida")
    if not b.is_valid():raise HTTPException(422,"Posição inválida")
    return b," ".join(b.fen(en_passant="legal").split()[:4])

@router.get("/position")
def explore(fen:str=Query(max_length=120),scope:str="personal",account_id:int|None=None,corpus_id:int|None=None,player:str="",speed:str|None=None,start:str|None=None,end:str|None=None,color:str|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0)):
    if scope not in ("personal","historical","all"):raise HTTPException(422,"Escopo inválido")
    board,k=board_key(fen)
    where,args=filters(source="historical" if scope=="historical" else None,speed=speed,start=start,end=end,color=color,account_id=account_id,search=player)
    clauses=[where[7:]] if where else []
    if scope=="personal":clauses.append("g.source!='historical' AND (g.player_color IS NOT NULL OR EXISTS(SELECT 1 FROM game_accounts ga WHERE ga.game_id=g.id))")
    if corpus_id is not None:
        clauses.append("EXISTS(SELECT 1 FROM historical_entries he WHERE he.game_id=g.id AND he.corpus_id=?)");args.append(corpus_id)
    condition=" AND ".join(clauses) or '1'
    with connect() as c:
        # Repetitions count once per game, using its first occurrence.
        sql="""WITH hits AS (
          SELECT id AS game_id,0 AS ply FROM games WHERE initial_fen>=? AND initial_fen<?
          UNION ALL SELECT game_id,ply FROM moves WHERE fen_after>=? AND fen_after<?
          ), first_hits AS (SELECT game_id,MIN(ply) AS at_ply FROM hits GROUP BY game_id),
          matched AS (SELECT g.*,h.at_ply FROM first_hits h JOIN games g ON g.id=h.game_id WHERE """+condition+"""), next_moves AS (
          SELECT g.id,g.result,g.white,g.black,g.played_at,g.opening,g.eco,g.at_ply,m.uci
          FROM matched g LEFT JOIN moves m ON m.game_id=g.id AND m.ply=g.at_ply+1)
          """
        params=[k+" ",k+"!",k+" ",k+"!",*args]
        total=c.execute(sql+"SELECT COUNT(*) FROM next_moves",params).fetchone()[0]
        rows=c.execute(sql+"""SELECT uci,COUNT(*) n,SUM(result='1-0') white,SUM(result='0-1') black,
          SUM(result='1/2-1/2') draws FROM next_moves WHERE uci IS NOT NULL GROUP BY uci ORDER BY n DESC,uci""",params).fetchall()
        game_rows=[dict(r) for r in c.execute(sql+"SELECT * FROM next_moves ORDER BY played_at DESC,id DESC LIMIT ? OFFSET ?",(*params,limit,offset))]
        openings=[dict(r) for r in c.execute(sql+"SELECT COALESCE(NULLIF(opening,''),'Não classificada') AS name,eco,COUNT(*) AS n,SUM(result='1-0') white,SUM(result='0-1') black,SUM(result='1/2-1/2') draws FROM next_moves GROUP BY 1,2 ORDER BY n DESC,name LIMIT 50",params)]
    continuations=[]
    for r in rows:
        try:san=board.san(board.parse_uci(r["uci"]))
        except ValueError:continue
        completed=r["white"]+r["black"]+r["draws"]
        continuations.append({**dict(r),"san":san,"frequency":100*r["n"]/total if total else None,"completed":completed})
    return {"total":total,"continuations":continuations,"openings":openings,"games":game_rows,"offset":offset,"limit":limit}

@router.get("/events")
def events(corpus_id:int=Query(ge=1),player:str="",event:str|None=None,year:str|None=None,category:str="",limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):
    clauses=["e.corpus_id=?"];args=[corpus_id]
    if player:clauses.append("(g.white LIKE ? OR g.black LIKE ?)");args.extend(["%"+player+"%"]*2)
    name="d.event"
    yr="d.year"
    if event is not None:clauses.append(name+"=?");args.append(event)
    if year is not None:clauses.append(yr+"=?");args.append(year)
    condition,extra=category_clause(category);clauses.append(condition);args.extend(extra)
    base=" FROM historical_entries e JOIN games g ON g.id=e.game_id JOIN historical_display_v2 d ON d.game_id=e.game_id AND d.corpus_id=e.corpus_id WHERE "+" AND ".join(clauses)
    with connect() as c:
        ensure_metadata(c,corpus_id)
        if event is None:
            return {"events":[dict(r) for r in c.execute("SELECT "+name+" AS event,"+yr+" AS year,COUNT(*) AS games,MIN(g.played_at) AS first_date"+base+" GROUP BY 1,2 ORDER BY year DESC,event LIMIT ? OFFSET ?",(*args,limit,offset))]}
        # Numeric round ordering for undated games; preserve uncertainty for missing data.
        result=[dict(r) for r in c.execute("SELECT g.id,g.white,g.black,g.result,g.played_at,e.round,d.year,d.event"+base+" ORDER BY g.played_at IS NULL,g.played_at,CAST(e.round AS INTEGER),e.round,g.id LIMIT ? OFFSET ?",(*args,limit,offset))]
    return {"games":result}

@router.get("/categories")
def categories(corpus_id:int=Query(ge=1)):
    with connect() as c:
        ensure_metadata(c,corpus_id)
        counts={r[0]:r[1] for r in c.execute("SELECT category,COUNT(*) FROM historical_display_v2 WHERE corpus_id=? GROUP BY category",(corpus_id,))}
        counts["matches"]=c.execute("SELECT COUNT(*) FROM (SELECT event,year FROM historical_display_v2 WHERE corpus_id=? AND is_match=1 GROUP BY event,year)",(corpus_id,)).fetchone()[0]
        return counts
