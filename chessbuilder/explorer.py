"""Position explorer and historical event navigation over the local corpus."""
import chess
from fastapi import APIRouter,HTTPException,Query
from chessbuilder.db import connect
from chessbuilder.review import filters
from chessbuilder.historical_metadata import ensure_metadata,category_clause
router=APIRouter(prefix="/api/explorer")

def qualified_model_sql(alias="g"):
    """Qualify from explicit titles, verified champion collections, or known event identities."""
    from chessbuilder.champions import CHAMPIONS
    from chessbuilder.events import CATALOG
    # Names in trusted event PGNs normally use "Surname, Given". Initials
    # avoid treating an unrelated player with the same surname as a champion.
    initials={"Steinitz":"w","Lasker":"e","Capablanca":"j","Alekhine":"a","Euwe":"m","Botvinnik":"m","Smyslov":"v","Tal":"m","Petrosian":"t","Spassky":"b","Fischer":"rb","Karpov":"a","Kasparov":"g","Kramnik":"v","Anand":"v","Carlsen":"m","Ding":"l","Gukesh":"d","Khalifman":"a","Ponomariov":"r","Kasimdzhanov":"r","Topalov":"v"}
    names=[]
    for slug,_,_ in CHAMPIONS:
        for color in ("white","black"):
            for initial in initials[slug]:
                names.extend([f"lower({alias}.{color}) LIKE '{slug.lower()}, {initial}%'",f"lower({alias}.{color}) LIKE '{slug.lower()},{initial}%'",f"lower({alias}.{color}) LIKE '{slug.lower()} {initial}%'"])
    trusted=" OR ".join("(hc.edition='"+key.replace("'","''")+"' AND hc.provenance='"+value["url"].replace("'","''")+"')" for key,value in CATALOG.items())
    champion_ids=",".join("'"+slug+"'" for slug,_,_ in CHAMPIONS)
    return f"""({alias}.pgn LIKE '%[WhiteTitle "GM"]%' OR {alias}.pgn LIKE '%[BlackTitle "GM"]%' OR EXISTS (
      SELECT 1 FROM historical_entries he JOIN historical_corpora hc ON hc.id=he.corpus_id
      WHERE he.game_id={alias}.id AND (
      (hc.edition LIKE 'Champion:%' AND substr(hc.edition,10) IN ({champion_ids})
      AND hc.provenance='https://www.pgnmentor.com/players/' || substr(hc.edition,10) || '.zip'
      AND (lower({alias}.white)=lower(substr(hc.edition,10)) OR lower({alias}.black)=lower(substr(hc.edition,10))
       OR lower({alias}.white) LIKE lower(substr(hc.edition,10)) || ',%'
       OR lower({alias}.black) LIKE lower(substr(hc.edition,10)) || ',%'
       OR lower({alias}.white) LIKE lower(substr(hc.edition,10)) || ' %'
       OR lower({alias}.black) LIKE lower(substr(hc.edition,10)) || ' %'
       OR lower({alias}.white) LIKE lower(substr(hc.edition,10)) || '/%'
       OR lower({alias}.black) LIKE lower(substr(hc.edition,10)) || '/%'))
      OR (({trusted}) AND ({" OR ".join(names)})))))"""

def board_key(fen):
    try:b=chess.Board(fen)
    except ValueError:raise HTTPException(422,"FEN inválida")
    if not b.is_valid():raise HTTPException(422,"Posição inválida")
    return b," ".join(b.fen(en_passant="legal").split()[:4])

@router.get("/position")
def explore(fen:str=Query(max_length=120),scope:str="personal",account_id:int|None=None,corpus_id:int|None=None,player:str="",speed:str|None=None,start:str|None=None,end:str|None=None,color:str|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),qualified:bool=False):
    if scope not in ("personal","historical","all"):raise HTTPException(422,"Escopo inválido")
    board,k=board_key(fen)
    where,args=filters(source="historical" if scope=="historical" else None,speed=speed,start=start,end=end,color=color,account_id=account_id,search=player)
    clauses=[where[7:]] if where else []
    if qualified:clauses.append(qualified_model_sql())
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


def position_topics(board,phase_name):
    """Observable features, not a claim about a player's intended plan."""
    from chessbuilder.strategy import concrete_evidence
    if phase_name=="endgame":
        pieces=board.piece_map().values()
        if any(p.piece_type==chess.QUEEN for p in pieces):return ["queens"]
        if any(p.piece_type==chess.ROOK for p in pieces):return ["rooks"]
        if any(p.piece_type in (chess.BISHOP,chess.KNIGHT) for p in pieces):return ["minor"]
        return ["pawns"]
    topics=[]
    for color in (chess.WHITE,chess.BLACK):
        structure=concrete_evidence(board,color,"pawn_structure")
        if any(structure.values()):topics.append("pawn_structure")
        if any(concrete_evidence(board,color,"passed_pawns").values()):topics.append("passed_pawns")
        if any(concrete_evidence(board,color,"open_files").values()):topics.append("open_files")
        if len(board.pieces(chess.BISHOP,color))>=2:topics.append("bishop_pair")
        if len(concrete_evidence(board,color,"king_safety").get("Casas do entorno atacadas",[]))>=2:topics.append("king_safety")
    return list(dict.fromkeys(topics))

@router.get("/model-positions")
def model_positions(phase_name:str=Query(pattern="^(middlegame|endgame)$"),limit:int=Query(20,ge=1,le=100),offset:int=Query(0,ge=0),topic:str=""):
    from chessbuilder.tactics import phase
    valid={"middlegame":{"pawn_structure","passed_pawns","open_files","bishop_pair","king_safety"},"endgame":{"pawns","minor","rooks","queens"}}
    if phase_name not in valid or (topic and topic not in valid[phase_name]):raise HTTPException(422,"Tema inválido")
    with connect() as c:
        games=c.execute("SELECT g.id,g.white,g.black,g.result,g.played_at FROM games g WHERE "+qualified_model_sql()+" ORDER BY g.played_at DESC,g.id DESC")
        found=[]
        for g in games:
            for m in c.execute("SELECT ply,fen_after FROM moves WHERE game_id=? AND ply < (SELECT MAX(ply) FROM moves WHERE game_id=?) ORDER BY ply",(g["id"],g["id"])).fetchall():
                b=chess.Board(m["fen_after"])
                if phase(b)==phase_name and not b.is_game_over():
                    topics=position_topics(b,phase_name)
                    if topic and topic not in topics:continue
                    found.append({**dict(g),"ply":m["ply"],"fen":m["fen_after"],"topics":topics});break
            if len(found)>offset+limit:break
        return {"has_more":len(found)>offset+limit,"games":found[offset:offset+limit],"offset":offset,"limit":limit}


@router.get("/thematic-games")
def thematic_games(phase: str, topic: str, color: str = "", player: str = "",
                   path: str = Query("", max_length=3072), scope: str = "masters", exercise: bool = False,
                   opening: str = Query("", max_length=120),
                   limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    from chessbuilder.thematic_games import find_games

    return find_games(phase, topic, scope=scope, color=color, player=player,
                      path=path, opening=opening, limit=limit, offset=offset, exercise=exercise)

@router.get("/themes")
def theme_catalog():
    from chessbuilder.opening_catalog import FAMILIES
    from chessbuilder.study_themes import ENGINE_ONLY, GROUPS, TACTICAL_GROUPS, theme_groups
    return {"groups": GROUPS, "engine_only": sorted(ENGINE_ONLY),
            "all_groups": theme_groups(), "tactical_groups": TACTICAL_GROUPS,
            "openings": [{"key": key, "name": entry[0]} for key, entry in FAMILIES.items()]}

@router.get("/games/{gid}/themes")
def game_themes(gid: int):
    from chessbuilder.study_themes import LABELS
    from chessbuilder.thematic_games import initialize
    with connect() as c:
        if not c.execute("SELECT 1 FROM games WHERE id=?",(gid,)).fetchone():
            raise HTTPException(404,"Partida inexistente")
        initialize(c)
        pending=bool(c.execute("SELECT 1 FROM study_pending WHERE game_id=? UNION ALL SELECT 1 FROM study_refresh WHERE game_id=?",(gid,gid)).fetchone())
        rows=c.execute("SELECT phase,topic,color,ply,engine_move FROM study_hits WHERE game_id=? ORDER BY ply,topic",(gid,))
        return {"indexing":pending,"themes":[{**dict(r),"label":LABELS.get(r["topic"],r["topic"])} for r in rows]}

@router.post("/themes/analyze")
def analyze_sample(scope: str = "masters", opening: str = Query("", max_length=120),
                   player: str = Query("",max_length=120), limit: int = Query(5, ge=1, le=20)):
    from chessbuilder.engine import enqueue, QueueRequest, executable
    from chessbuilder.thematic_games import initialize, library_filter, opening_filter, SCOPES
    if scope not in SCOPES:raise HTTPException(422,"Acervo inválido")
    if not executable():raise HTTPException(409,"Stockfish não configurado")
    with connect() as c:
        initialize(c)
        clauses=[library_filter(scope), "EXISTS(SELECT 1 FROM moves m WHERE m.game_id=g.id)",
                 """NOT EXISTS(SELECT 1 FROM jobs j WHERE j.game_id=g.id AND (j.status IN ('queued','running')
                     OR (j.status='done' AND json_extract(j.settings,'$.level') IN ('deep','detailed'))))"""]
        args=[]
        if opening:
            clause,params=opening_filter(opening)
            clauses.append(clause);args.extend(params)
        if player:
            clauses.append("EXISTS(SELECT 1 FROM study_players p WHERE p.game_id=g.id AND p.name=?)")
            args.append(player)
        ids=[r[0] for r in c.execute("SELECT g.id FROM games g WHERE "+" AND ".join(clauses)
                                     +" ORDER BY g.played_at DESC,g.id DESC LIMIT ?",(*args,limit))]
    count=0
    for gid in ids:
        job=enqueue(QueueRequest(game_id=gid,level="deep",threads=1,hash_mb=32,auto_deepen=False))
        count+=job["queued"]+job["resumed"]
    return {"queued":count}
