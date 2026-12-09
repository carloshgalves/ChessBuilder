"""Local historical corpus inventory and curated exercises."""
import json
import chess
import httpx
from fastapi import APIRouter,HTTPException,Query
from typing import Literal
from pydantic import BaseModel,Field
from chessbuilder.db import connect
from chessbuilder.historical_metadata import ensure_metadata,category_clause
from chessbuilder.importer import is_daily,parse,store
from chessbuilder.training import insert_item,digest,verified_solutions
from chessbuilder.review import select_job,get_analyses

router=APIRouter(prefix="/api/historical")
EDITION_IDS=tuple(["WorldChamp"+y for y in "2024 2023 2021 2018 2016 2014 2013 2012 2010 2008 2007 2006 2004 2000 1990 1987 1986 1985 1984 1981 1978 1972 1969 1966 1963 1961 1960 1958 1957 1954 1951 1948 1937 1935 1934 1929 1927 1921 1910a 1910b 1909 1908 1907 1896 1894 1892 1890 1889 1886".split()]+["FideChamp"+y for y in "2005 2004 2002 2000 1999 1998 1996 1993".split()]+["PCAChamp1995","PCAChamp1993"])
EDITION_LABELS={
    "WorldChamp2024": "Ding Liren × Gukesh",
    "WorldChamp2023": "Ding Liren × Nepomniachtchi",
    "WorldChamp2021": "Carlsen × Nepomniachtchi",
    "WorldChamp2018": "Carlsen × Caruana",
    "WorldChamp2016": "Carlsen × Karjakin",
    "WorldChamp2014": "Carlsen × Anand",
    "WorldChamp2013": "Anand × Carlsen",
    "WorldChamp2012": "Anand × Gelfand",
    "WorldChamp2010": "Anand × Topalov",
    "WorldChamp2008": "Anand × Kramnik",
    "WorldChamp2007": "Torneio mundial · Anand",
    "WorldChamp2006": "Kramnik × Topalov",
    "WorldChamp2004": "Kramnik × Leko",
    "WorldChamp2000": "Kasparov × Kramnik",
    "WorldChamp1990": "Kasparov × Karpov",
    "WorldChamp1987": "Kasparov × Karpov",
    "WorldChamp1986": "Kasparov × Karpov",
    "WorldChamp1985": "Karpov × Kasparov",
    "WorldChamp1984": "Karpov × Kasparov",
    "WorldChamp1981": "Karpov × Korchnoi",
    "WorldChamp1978": "Karpov × Korchnoi",
    "WorldChamp1972": "Fischer × Spassky",
    "WorldChamp1969": "Petrosian × Spassky",
    "WorldChamp1966": "Petrosian × Spassky",
    "WorldChamp1963": "Botvinnik × Petrosian",
    "WorldChamp1961": "Tal × Botvinnik",
    "WorldChamp1960": "Botvinnik × Tal",
    "WorldChamp1958": "Smyslov × Botvinnik",
    "WorldChamp1957": "Botvinnik × Smyslov",
    "WorldChamp1954": "Botvinnik × Smyslov",
    "WorldChamp1951": "Botvinnik × Bronstein",
    "WorldChamp1948": "Torneio mundial · Botvinnik",
    "WorldChamp1937": "Euwe × Alekhine",
    "WorldChamp1935": "Alekhine × Euwe",
    "WorldChamp1934": "Alekhine × Bogoljubow",
    "WorldChamp1929": "Alekhine × Bogoljubow",
    "WorldChamp1927": "Capablanca × Alekhine",
    "WorldChamp1921": "Lasker × Capablanca",
    "WorldChamp1910a": "Lasker × Schlechter",
    "WorldChamp1910b": "Lasker × Janowski",
    "WorldChamp1909": "Lasker × Janowski",
    "WorldChamp1908": "Lasker × Tarrasch",
    "WorldChamp1907": "Lasker × Marshall",
    "WorldChamp1896": "Lasker × Steinitz",
    "WorldChamp1894": "Steinitz × Lasker",
    "WorldChamp1892": "Steinitz × Chigorin",
    "WorldChamp1890": "Steinitz × Gunsberg",
    "WorldChamp1889": "Steinitz × Chigorin",
    "WorldChamp1886": "Steinitz × Zukertort",
    "FideChamp2005": "Torneio FIDE · Topalov",
    "FideChamp2004": "Torneio FIDE · Kasimdzhanov",
    "FideChamp2002": "Torneio FIDE · Ponomariov",
    "FideChamp2000": "Torneio FIDE · Anand",
    "FideChamp1999": "Torneio FIDE · Khalifman",
    "FideChamp1998": "Torneio FIDE · Karpov",
    "FideChamp1996": "Karpov × Kamsky",
    "FideChamp1993": "Karpov × Timman",
    "PCAChamp1995": "Kasparov × Anand",
    "PCAChamp1993": "Kasparov × Short"
}
class Corpus(BaseModel):
    edition:str=Field(min_length=1,max_length=120)
    provenance:str=Field(min_length=1,max_length=500)
    pgn:str=Field(min_length=1,max_length=20_000_000)
    expected_games:int|None=Field(default=None,ge=1,le=10000)
@router.post("/import")
def import_corpus(body:Corpus):
    return ingest(body)

def ingest(body,stop=None):
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO historical_corpora(edition,provenance,expected_games) VALUES(?,?,?)",(body.edition,body.provenance,body.expected_games))
        cid=c.execute("SELECT id FROM historical_corpora WHERE edition=? AND provenance=?",(body.edition,body.provenance)).fetchone()[0]
        if body.expected_games is not None:c.execute("UPDATE historical_corpora SET expected_games=? WHERE id=?",(body.expected_games,cid))
    added=duplicates=0;errors=[]
    interrupted=False
    for i,(game,raw) in enumerate(parse(body.pgn),1):
        if stop is not None and stop.is_set():
            interrupted=True;break
        try:
            if not game.variations:raise ValueError("Partida sem lances")
            h=game.headers
            if is_daily(control=h.get("TimeControl"),event=h.get("Event")):continue
            identity=digest([game.board().fen(),h.get("White","").casefold(),h.get("Black","").casefold(),h.get("Result"),[m.uci() for m in game.mainline_moves()]])
            store(game,raw,"historical",identity)
            with connect() as c:
                gid=c.execute("SELECT id FROM games WHERE source='historical' AND external_id=?",(identity,)).fetchone()[0]
                c.execute("INSERT OR IGNORE INTO historical_entries VALUES(?,?,?,?)",(cid,gid,h.get("Event"),h.get("Round")))
                linked=c.execute("SELECT changes()").fetchone()[0]
            added+=linked;duplicates+=1-linked
        except (ValueError,TypeError,KeyError) as exc:errors.append({"game":i,"error":str(exc)})
    return {"corpus_id":cid,"added":added,"duplicates":duplicates,"errors":errors,"interrupted":interrupted}
@router.post("/download/{edition}")
def download(edition:str):
    return fetch_edition(edition)

def fetch_edition(edition,stop=None):
    if edition not in EDITION_IDS:raise HTTPException(404,"Edição fora do catálogo")
    url="https://www.pgnmentor.com/events/"+edition+".pgn"
    try:
        chunks=[];size=0
        with httpx.stream("GET",url,timeout=20,follow_redirects=False,headers={"User-Agent":"ChessBuilder/0.1"}) as r:
            r.raise_for_status()
            for chunk in r.iter_bytes():
                if stop is not None and stop.is_set():return {"added":0,"duplicates":0,"errors":[],"interrupted":True}
                size+=len(chunk)
                if size>20_000_000:raise ValueError("Arquivo excede limite")
                chunks.append(chunk)
        raw=b"".join(chunks)
        try:pgn=raw.decode("utf-8-sig")
        except UnicodeDecodeError:pgn=raw.decode("latin-1")
        return ingest(Corpus(edition=edition,provenance=url,pgn=pgn),stop)
    except (httpx.HTTPError,ValueError) as exc:raise HTTPException(502,"Não foi possível importar a edição: "+str(exc)) from exc
def registered_competitions():
    from chessbuilder.events import CATALOG
    return {key: event for key, event in CATALOG.items() if event["kind"] != "world"}

def collection_kind(edition,provenance):
    if edition.startswith("Champion:") and provenance=="https://www.pgnmentor.com/players/"+edition[9:]+".zip":return "champions"
    if edition in EDITION_IDS and provenance=="https://www.pgnmentor.com/events/"+edition+".pgn":return "championships"
    event=registered_competitions().get(edition)
    if event and provenance==event["url"]:return "competition"
    return "other"

@router.get("/catalog")
def catalog():
    with connect() as c:
        rows=[dict(r) for r in c.execute("""SELECT c.*,COUNT(e.game_id) AS imported FROM historical_corpora c LEFT JOIN historical_entries e ON e.corpus_id=c.id GROUP BY c.id ORDER BY c.edition""")]
    competitions=registered_competitions()
    for r in rows:
        r["kind"]=collection_kind(r["edition"],r["provenance"])
        if r["kind"]=="competition":
            r["label"]=competitions[r["edition"]]["label"]
        r["missing"]=max(0,r["expected_games"]-r["imported"]) if r["expected_games"] is not None else None
    return {"source":"https://www.pgnmentor.com/files.html","editions":[{"edition":e,"label":EDITION_LABELS.get(e,e),"imported":any(r["edition"]==e and r["kind"]=="championships" and r["imported"]>0 for r in rows)} for e in EDITION_IDS],"corpora":rows}
def collection_scope(kind):
    clauses=[];args=[]
    champion="(c.edition LIKE 'Champion:%' AND c.provenance='https://www.pgnmentor.com/players/' || substr(c.edition,10) || '.zip')"
    championship="(c.edition IN ("+",".join("?" for _ in EDITION_IDS)+") AND c.provenance='https://www.pgnmentor.com/events/' || c.edition || '.pgn')"
    if kind=="champions":clauses.append(champion)
    elif kind=="championships":clauses.append(championship);args.extend(EDITION_IDS)
    elif kind in ("other","competition"):
        competitions=registered_competitions()
        competition="(c.edition,c.provenance) IN (VALUES "+",".join("(?,?)" for _ in competitions)+")"
        if kind=="other":
            clauses.extend(["NOT "+champion,"NOT "+championship,"NOT ("+competition+")"])
            args.extend(EDITION_IDS)
        else:
            clauses.append(competition)
        args.extend(value for key,event in competitions.items() for value in (key,event["url"]))
    return clauses,args

@router.get("/games")
def games(corpus_id:int|None=None,player:str="",opening:str="",start:str="",end:str="",result:str="",kind:Literal["all","champions","championships","competition","other"]="all",category:str="",limit:int=Query(100,ge=1,le=500),offset:int=Query(0,ge=0)):
    clauses=["(? IS NULL OR e.corpus_id=?)","(g.white LIKE ? OR g.black LIKE ?)"]
    args=[corpus_id,corpus_id,"%"+player+"%","%"+player+"%"]
    scope,values=collection_scope(kind)
    clauses.extend(scope);args.extend(values)
    if opening:clauses.append("(g.opening LIKE ? OR g.eco LIKE ?)");args.extend(["%"+opening+"%"]*2)
    if start:clauses.append("g.played_at>=?");args.append(start)
    if end:clauses.append("substr(g.played_at,1,10)<=?");args.append(end)
    if result:clauses.append("g.result=?");args.append(result)
    condition,extra=category_clause(category);clauses.append(condition);args.extend(extra)
    with connect() as c:
        ensure_metadata(c,corpus_id)
        return [dict(r) for r in c.execute("""SELECT DISTINCT g.id,g.white,g.black,g.white_rating,g.black_rating,g.played_at,g.result,g.opening,g.eco,d.year,d.event,
            (SELECT COUNT(*) FROM moves m WHERE m.game_id=g.id) AS plies
            FROM historical_entries e JOIN historical_corpora c ON c.id=e.corpus_id JOIN games g ON g.id=e.game_id JOIN historical_display_v2 d ON d.game_id=e.game_id AND d.corpus_id=e.corpus_id WHERE """+" AND ".join(clauses)+" ORDER BY g.played_at DESC,g.id LIMIT ? OFFSET ?",(*args,limit,offset))]
class Curate(BaseModel):
    game_id:int
    ply:int=Field(ge=1)
    mode:str=Field(default="master",pattern="^(master|engine|line)$")
    themes:list[str]=Field(default_factory=list,max_length=12)
    difficulty:int=Field(default=3,ge=1,le=5)
    note:str=Field(default="",max_length=2000)
@router.post("/curate")
def curate(body:Curate):
    with connect() as c:
        g=c.execute("SELECT * FROM games WHERE id=? AND source='historical'",(body.game_id,)).fetchone()
        if not g:raise HTTPException(404,"Partida histórica inexistente")
        moves=c.execute("SELECT ply,uci FROM moves WHERE game_id=? ORDER BY ply",(body.game_id,)).fetchall()
        if body.ply>len(moves):raise HTTPException(422,"Lance fora da partida")
        b=chess.Board(g["initial_fen"])
        for m in moves[:body.ply-1]:b.push_uci(m["uci"])
        historical=moves[body.ply-1]["uci"];job=select_job(c,body.game_id);a=get_analyses(c,job).get(body.ply)
        if body.mode=="master":solutions=[[historical]]
        else:
            solutions=verified_solutions(b,a) if a else []
            if not solutions:raise HTTPException(409,"Analise a partida em nível profundo antes de curar solução do motor.")
            if body.mode=="engine":solutions=[pv[:1] for pv in solutions]
            else:solutions=[pv[:min(5,len(pv) if len(pv)%2 else len(pv)-1)] for pv in solutions]
        evidence={"historical_move":historical,"historical_san":b.san(chess.Move.from_uci(historical)),"engine_best":a.get("best") if a else None,"mode":body.mode,"note":body.note,"source_game":body.game_id}
        item_key=digest(["historical-v1",body.model_dump(),solutions])
        insert_item(c,"historical",body.game_id,body.ply,job["id"] if job else None,b,"historical_"+body.mode,body.themes or ["historical"],solutions,evidence,body.difficulty,item_key)
        return {"item_id":c.execute("SELECT id FROM training_items WHERE item_key=?",(item_key,)).fetchone()[0],"fen":b.fen()}
@router.get("/positions")
def positions(theme:str|None=None,player:str="",difficulty:int|None=None,corpus_id:int|None=None,kind:Literal["all","champions","championships","competition","other"]="all"):
    scope,args=collection_scope(kind)
    clauses=["e.game_id=g.id","(? IS NULL OR e.corpus_id=?)",*scope]
    restriction=""
    params=[theme,theme,difficulty,difficulty,"%"+player+"%","%"+player+"%"]
    if corpus_id is not None or kind!="all":
        restriction=" AND EXISTS(SELECT 1 FROM historical_entries e JOIN historical_corpora c ON c.id=e.corpus_id WHERE "+" AND ".join(clauses)+")"
        params.extend([corpus_id,corpus_id,*args])
    with connect() as c:
        return [{"id":r["id"],"game_id":r["game_id"],"ply":r["ply"],"themes":json.loads(r["themes"]),"kind":r["kind"],"difficulty":r["difficulty"],"white":r["white"],"black":r["black"]} for r in c.execute("""SELECT t.*,g.white,g.black FROM training_items t JOIN games g ON g.id=t.game_id WHERE t.source='historical' AND t.active=1 AND (? IS NULL OR EXISTS(SELECT 1 FROM json_each(t.themes) WHERE value=?)) AND (? IS NULL OR t.difficulty=?) AND (g.white LIKE ? OR g.black LIKE ?)"""+restriction+" ORDER BY t.id DESC LIMIT 200",params)]
