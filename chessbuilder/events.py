"""Historical competition views: observed results, not fabricated official standings."""
from collections import defaultdict
import math
import re
import threading
import httpx
from fastapi import APIRouter,HTTPException
from chessbuilder.db import connect
from chessbuilder.historical import EDITION_IDS,EDITION_LABELS
from chessbuilder.importer import parse,store,is_daily
from chessbuilder.training import digest
import chess.pgn
import io
import json
import hashlib
from chessbuilder.event_federations import country,explicit_federation,fetch_roster,roster_lookup,roster_url
from chessbuilder.db import db_path
from chessbuilder.chess_results import client as cr_client,get_page,event_url,number,normalized

router=APIRouter(prefix="/api/events")
PGN="https://www.pgnmentor.com/events/"
TWIC="https://theweekinchess.com/assets/files/pgn/"
CATALOG={}
def register(key,kind,label,year,url,section="open",format="league",boards=None,expected=None):
    CATALOG[key]=dict(key=key,kind=kind,label=label,year=year,url=url,section=section,format=format,boards=boards,expected=expected)
for key in EDITION_IDS:
    year=int(re.search(r"\d{4}",key)[0])
    register(key,"world","Campeonato Mundial "+str(year)+" · "+EDITION_LABELS.get(key,key),year,PGN+key+".pgn",format="match" if " × " in EDITION_LABELS.get(key,"") else "league")
for year in (1950,1953,1956,1959,1962,1965,1968,1971,1974,1977,1980,1983,1985,1988,1990,1994,2011,2013,2014,2016,2018,2020,2022,2024):
    key="Candidates"+str(year)
    register(key,"candidates","Candidatos "+str(year),year,PGN+key+".pgn",format="knockout" if year in (1965,1968,1971,1974,1977,1980,1983,1988,1990,1994,2011) else "league",expected=56 if year>=2013 else None)
for year in (2005,2007,2009,2011,2013,2015,2021,2023):
    key="WorldCup"+str(year)
    register(key,"cup","Copa do Mundo "+str(year),year,PGN+key+".pgn",format="knockout")
for year in (2017,2019):
    register("WorldCup"+str(year),"cup","Copa do Mundo "+str(year),year,TWIC+"wcup"+str(year)[-2:]+".pgn",format="knockout")
register("WorldCup2025","cup","Copa do Mundo 2025",2025,TWIC+"wcup25.pgn",format="knockout")
for section,suffix,label in (("open","","Aberta"),("women","w","Feminina")):
    register("Candidates2026"+suffix,"candidates","Candidatos 2026 · "+label,2026,TWIC+("wchcand26.pgn" if not suffix else "wchwcand26.pgn"),section,expected=56)
    for year in (2014,2016,2018,2022,2024,2026):
        register("Olympiad"+str(year)+suffix,"olympiad","Olimpíada "+str(year)+" · "+label,year,TWIC+"olym"+suffix+str(year)[-2:]+".pgn",section,"team",4)

CR_IDS={"Olympiad2014":140380,"Olympiad2014w":140381,"Olympiad2016":232875,"Olympiad2016w":232876,"Olympiad2018":368908,"Olympiad2018w":368909,"Olympiad2022":653631,"Olympiad2022w":653632,"Olympiad2024":967173,"Olympiad2024w":967172,"Olympiad2026":1469895,"Olympiad2026w":1469896}
for k,tid in CR_IDS.items():CATALOG[k]["results_url"]=event_url(tid,art=0)

SCHEMA="""
CREATE TABLE IF NOT EXISTS event_records(
 event_key TEXT NOT NULL,game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
 round_label TEXT,white_team TEXT,black_team TEXT,white_fide TEXT,black_fide TEXT,
 PRIMARY KEY(event_key,game_id));
CREATE TABLE IF NOT EXISTS event_game_federations(event_key TEXT NOT NULL,game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,white_country TEXT,black_country TEXT,PRIMARY KEY(event_key,game_id));
CREATE TABLE IF NOT EXISTS event_rosters(event_key TEXT PRIMARY KEY,payload TEXT NOT NULL,source TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS event_official(event_key TEXT PRIMARY KEY,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS event_statistics(event_key TEXT PRIMARY KEY, game_count INTEGER NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS event_publications(event_key TEXT PRIMARY KEY, game_count INTEGER NOT NULL, round_count INTEGER NOT NULL, source_hash TEXT, coverage TEXT NOT NULL, version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS event_imports(
 event_key TEXT PRIMARY KEY,status TEXT NOT NULL,accepted INTEGER NOT NULL DEFAULT 0,
 rejected INTEGER NOT NULL DEFAULT 0,error TEXT);
"""
def initialize(c):
    for sql in SCHEMA.split(";"):
        if sql.strip():c.execute(sql)

def entry(key):
    if key not in CATALOG:raise HTTPException(404,"Edição não catalogada")
    return CATALOG[key]

def field(h,*keys):
    for k in keys:
        v=h.get(k,"").strip()
        if v and v not in ("?","-"):return v
    return None

def tags(h):
    return (field(h,"Round"),field(h,"WhiteTeam"),field(h,"BlackTeam"),
            field(h,"WhiteFideId","WhiteFIDEId"),field(h,"BlackFideId","BlackFIDEId"))

# Exact PGN Event values from this corpus. Site and Round can be shared.
PHASES={
    "Candidates1950":{
        "main":("Torneio principal","Candidats Tournament"),
        "playoff":("Desempate","Candidats Playoff 1pl"),
    },
}

def phase_view(e, rows, phase=None):
    definitions=PHASES[e["key"]]
    groups={pid:[] for pid in definitions}
    by_event={event:pid for pid,(_,event) in definitions.items()}
    for game in rows:
        pid=by_event.get(game["source_event"],"pending") if game["from_event_source"] else "pending"
        groups.setdefault(pid,[]).append(game)
    phase=phase or "main"
    if phase!="inventory" and phase not in groups:raise HTTPException(404,"Fase desconhecida nesta edição")
    games=rows if phase=="inventory" else groups[phase]
    phases=[dict(id=pid,label=definitions[pid][0] if pid in definitions else "Fase pendente",
                 games=len(group),game_ids=[g["id"] for g in group]) for pid,group in groups.items()]
    summary=summarize(e,[] if phase in ("pending","inventory") else games)
    return games,dict(summary,phase=phase,phases=phases)

def ingest(key,pgn,stop=None,facts_only=False):
    e=entry(key);accepted=rejected=0
    with connect() as c:
        initialize(c)
        c.execute("INSERT OR IGNORE INTO historical_corpora(edition,provenance,expected_games) VALUES(?,?,?)",(key,e["url"],e["expected"]))
        cid=c.execute("SELECT id FROM historical_corpora WHERE edition=? AND provenance=?",(key,e["url"])).fetchone()[0]
    for game,raw in parse(pgn):
        if stop is not None and stop.is_set():raise InterruptedError("Provisionamento interrompido")
        h=game.headers
        if is_daily(control=h.get("TimeControl"),event=h.get("Event")):continue
        if (score(h.get("Result")) is None and not (key in PHASES and h.get("Result")=="*")) or game.errors or field(h,"White") is None or field(h,"Black") is None:
            rejected+=1;continue
        try:
            identity=digest([game.board().fen(),h["White"].casefold(),h["Black"].casefold(),h["Result"],[m.uci() for m in game.mainline_moves()]])
            # Preserve existing library IDs; retain the event-specific header separately.
            # Empty forfeits cannot share identities across rounds.
            if not game.variations:identity=digest([key,h.get("Round"),h["White"],h["Black"],h["Result"]])
            if facts_only:
                # Distribute factual moves/metadata only, not source commentary or variations.
                for node in game.mainline():
                    clock=node.clock();elapsed=node.emt()
                    node.comment="";node.starting_comment="";node.nags.clear()
                    if clock is not None:node.set_clock(clock)
                    if elapsed is not None:node.set_emt(elapsed)
                game.comment=""
                raw=game.accept(chess.pgn.StringExporter(headers=True,variations=False,comments=True))
            store(game,raw,"historical",identity)
            with connect() as c:
                row=c.execute("SELECT id FROM games WHERE source='historical' AND external_id=?",(identity,)).fetchone()
                if not row:raise ValueError("partida não importada")
                gid=row[0]
                c.execute("""INSERT INTO historical_entries VALUES(?,?,?,?)
                  ON CONFLICT(corpus_id,game_id) DO UPDATE SET event=excluded.event,round=excluded.round WHERE ?""",
                  (cid,gid,h.get("Event"),h.get("Round"),key in PHASES))
                c.execute("INSERT OR REPLACE INTO event_records VALUES(?,?,?,?,?,?,?)",(key,gid,*tags(h)))
                c.execute("INSERT OR REPLACE INTO event_game_federations VALUES(?,?,?,?)",(key,gid,explicit_federation(h,"white"),explicit_federation(h,"black")))
            accepted+=1
        except (ValueError,TypeError,KeyError):rejected+=1
    return accepted,rejected

def get_rows(c,key,*,source_only=False):
    e=entry(key)
    rows=c.execute("""SELECT g.id,g.white,g.black,g.white_rating,g.black_rating,g.result,g.played_at,g.opening,
      g.pgn,h.event AS source_event,h.round AS historical_round,er.round_label,er.white_team,er.black_team,er.white_fide,er.black_fide,ef.white_country,ef.black_country,
      er.game_id IS NOT NULL AS from_event_source,
      EXISTS(SELECT 1 FROM moves m WHERE m.game_id=g.id) AS playable
      FROM historical_corpora hc JOIN historical_entries h ON h.corpus_id=hc.id JOIN games g ON g.id=h.game_id
      LEFT JOIN event_records er ON er.event_key=? AND er.game_id=g.id
      LEFT JOIN event_game_federations ef ON ef.event_key=er.event_key AND ef.game_id=g.id
      WHERE hc.edition=? AND hc.provenance=? AND (NOT ? OR er.game_id IS NOT NULL)
      ORDER BY g.played_at,g.id""",(key,key,e["url"],source_only)).fetchall()
    roster=c.execute("SELECT payload FROM event_rosters WHERE event_key=?",(key,)).fetchone()
    lookup=roster_lookup(json.loads(roster[0]) if roster else [])
    out=[]
    for row in rows:
        d=dict(row)
        if not d["round_label"] or not d["white_country"] or not d["black_country"]:
            h=chess.pgn.read_headers(io.StringIO(d["pgn"])) or {}
            for tag,value in zip(("round_label","white_team","black_team","white_fide","black_fide"),tags(h)):
                if not d[tag]:d[tag]=value
            for color in ("white","black"):
                if not d[color+"_country"]:d[color+"_country"]=explicit_federation(h,color)
        for color in ("white","black"):
            col=color+"_country"
            if e["format"]=="team" and d[color+"_team"]:d[col]=country(d[color+"_team"])
            elif not d[col]:d[col]=lookup(d[color],d[color+"_fide"])
        d["round_label"]=d["round_label"] or d["historical_round"] or "?"
        del d["pgn"];del d["historical_round"]
        out.append(d)
    return sorted(out,key=lambda g:(round_key(g["round_label"]),g["played_at"] or "",g["id"]))

def round_key(label):
    return tuple(int(x) for x in re.findall(r"\d+",label)) or (9999,)
def stage(label):
    m=re.match(r"^(\d+)(?:[.\-]|$)",label)
    return int(m[1]) if m else None
def score(result):
    return {"1-0":1,"0-1":0,"1/2-1/2":.5}.get(result)
def metrics(records):
    # Each observation = (score, own rating, opponent rating, playable).
    completed=[r for r in records if r[0] is not None]
    rated=[r for r in completed if r[3] and r[1] and r[2]]
    opponents=[r for r in completed if r[3] and r[2]]
    perf=None
    if opponents:
        p=sum(r[0] for r in opponents)/len(opponents)
        diff=800 if p==1 else -800 if p==0 else 400*math.log10(p/(1-p))
        perf=round(sum(r[2] for r in opponents)/len(opponents)+max(-800,min(800,diff)))
    return dict(games=len(completed),points=sum(r[0] for r in completed),wins=sum(r[0]==1 for r in completed),
                draws=sum(r[0]==.5 for r in completed),losses=sum(r[0]==0 for r in completed),
                performance=perf,performance_games=len(opponents),rated_games=len(rated),
                rating_delta_k1=round(sum(r[0]-1/(1+10**((r[2]-r[1])/400)) for r in rated),3) if rated else None,
                average_rating=round(sum(r[1] for r in rated)/len(rated)) if rated else None)

def parse_team_ranking(page):
    # Read raw headers to distinguish +, = and - (the generic key() drops punctuation).
    for table in page.tables:
        for i,header in enumerate(table):
            cols=[x.strip().lower().rstrip(".") for x in header]
            if "fed" not in cols and cols.count("team")==2:
                cols[len(cols)-1-cols[::-1].index("team")]="fed"
            if "gms" in cols and "games" not in cols:cols[cols.index("gms")]="games"
            required=("rk","team","fed","games","tb1","tb3")
            if not all(k in cols for k in required):continue
            out=[]
            for row in table[i+1:]:
                if len(row)<len(cols):continue
                d=dict(zip(cols,row));rank=number(d["rk"],True)
                if not isinstance(rank,int) or not d["team"]:continue
                out.append(dict(rank=rank,name=d["team"],federation=d["fed"],matches=number(d["games"]),match_points=number(d["tb1"]),board_points=number(d["tb3"]),tie_break=number(d.get("tb2")),wins=number(d.get("+")),draws=number(d.get("=")),losses=number(d.get("-"))))
            if out and len({x["rank"] for x in out})==len(out):return out
    raise ValueError("Classificação oficial não reconhecida")

def official_ranking(key):
    if key not in CR_IDS:return []
    with cr_client() as client:
        page=get_page(client,event_url(CR_IDS[key],art=0,zeilen=99999))
    return parse_team_ranking(page)

def reconcile_teams(summary,official):
    if not official:return summary
    by_name={normalized(t["name"]):t for t in summary["teams"]}
    by_name.update({normalized(country(t["name"]) or t["name"]):t for t in summary["teams"]})
    for o in official:
        t=by_name.get(normalized(o["name"]))
        if t is None:
            # Only use federation codes if exactly one team has that federation.
            if sum(x["federation"]==o["federation"] for x in official)==1:
                t=by_name.get(normalized(o["federation"])) or by_name.get(normalized(country(o["federation"]) or ""))
        if t is None:
            t=dict(name=o["name"],**metrics([]),matches=0,complete_matches=0,match_wins=0,match_draws=0,match_losses=0,match_points=0)
            summary["teams"].append(t)
        t["official"]=o
    official_by_team={t["name"]:t["official"] for t in summary["teams"] if t.get("official")}
    for p in summary["players"]:
        o=official_by_team.get(p["team"])
        if o:p["country"]=country(o["name"]) if not o.get("federation") else country(o["federation"])
    summary["teams"].sort(key=lambda t:(t.get("official",{}).get("rank",9999),-t["match_points"],-t["points"],t["name"]))
    return summary

def summarize(e,rows):
    people=defaultdict(list);team_records=defaultdict(list);groups=defaultdict(list);rosters=defaultdict(set)
    names={};countries=defaultdict(set);unassigned=0
    for g in rows:
        s=score(g["result"])
        if s is None:continue
        for color,other,p in (("white","black",s),("black","white",1-s)):
            name=g[color];pid=g.get(color+"_fide") or name.casefold();team=g.get(color+"_team")
            names[pid]=name
            if g.get(color+"_country"):countries[(team if e["format"]=="team" else None,pid)].add(g[color+"_country"])
            record=(p,g[color+"_rating"],g[other+"_rating"],g["playable"])
            people[(team if e["format"]=="team" else None,pid)].append(record)
            if team and e["format"]=="team":
                rosters[team].add(pid);team_records[team].append(record)
        if e["format"]=="team":
            a,b=g["white_team"],g["black_team"]
            if not a or not b or a==b or stage(g["round_label"]) is None:unassigned+=1;continue
        elif e["format"] in ("knockout","match"):
            a,b=g["white"],g["black"]
        else:continue
        a,b=sorted((a,b))
        if e["format"]=="match":rd=0
        elif e["format"]=="knockout" and e["kind"]=="candidates" and e["year"]<2013:
            # Older Candidates use event/pair metadata inconsistently. Group each pair, not each game number.
            rd=None
        else:rd=stage(g["round_label"])
        groups[(rd,a,b)].append(g)
    matches=[]
    for (rd,a,b),games in groups.items():
        col="white_team" if e["format"]=="team" else "white"
        points=sum(score(g["result"]) if g[col]==a else 1-score(g["result"]) for g in games)
        n=len(games);complete=n==e["boards"] if e["format"]=="team" else False
        matches.append(dict(round=rd,a=a,b=b,score_a=points,score_b=n-points,games=n,complete=complete,
                            leader=a if points>n-points else b if points<n-points else None,game_ids=[g["id"] for g in games]))
    matches.sort(key=lambda m:(m["round"] if m["round"] is not None else 9999,m["a"],m["b"]))
    players=[dict(name=names[pid],id=pid,team=team,country=next(iter(countries[(team,pid)])) if len(countries[(team,pid)])==1 else None,**metrics(recs)) for (team,pid),recs in people.items()]
    players.sort(key=lambda p:(-p["points"],p["name"]))
    teams=[]
    for team,recs in team_records.items():
        ms=[m for m in matches if team in (m["a"],m["b"])]
        valid=[m for m in ms if m["complete"]]
        wins=sum(m["leader"]==team for m in valid);draws=sum(m["leader"] is None for m in valid)
        teams.append(dict(name=team,**metrics(recs),matches=len(ms),complete_matches=len(valid),match_wins=wins,
                          match_draws=draws,match_losses=len(valid)-wins-draws,match_points=2*wins+draws))
    teams.sort(key=lambda t:(-t["match_points"],-t["points"],t["name"]))
    return dict(players=players,teams=teams,matches=matches,unassigned=unassigned)

PROVISION_VERSION=2
EXPECTED_ROUNDS={k:11 for k,v in CATALOG.items() if v["format"]=="team"}

def local_count(c,e):
    # Historical imports may reuse the catalogue URL without proving source membership.
    return c.execute("""SELECT COUNT(DISTINCT h.game_id) FROM historical_corpora hc
      JOIN historical_entries h ON h.corpus_id=hc.id WHERE hc.edition=? AND hc.provenance=?
      AND (NOT ? OR EXISTS(SELECT 1 FROM event_records er WHERE er.event_key=hc.edition AND er.game_id=h.game_id))""",
      (e["key"],e["url"],e["key"] in PHASES)).fetchone()[0]

def published(c,e,count=None):
    count=local_count(c,e) if count is None else count
    p=c.execute("SELECT * FROM event_publications WHERE event_key=?",(e["key"],)).fetchone()
    s=c.execute("SELECT status FROM event_imports WHERE event_key=?",(e["key"],)).fetchone()
    if p and s and s[0] in ("ready","warnings") and p["version"]==PROVISION_VERSION and p["game_count"]==count and count>0 and c.execute("SELECT 1 FROM event_statistics WHERE event_key=? AND game_count=?",(e["key"],count)).fetchone():return dict(p)
    return None

def publish(c,key,accepted,rejected,source_hash=None,warning=None):
    """Publish only after the complete import, never during the row-by-row write."""
    e=entry(key);rows=get_rows(c,key,source_only=key in PHASES)
    count=len(rows)
    rounds={stage(g["round_label"]) for g in rows if stage(g["round_label"]) is not None}
    expected=EXPECTED_ROUNDS.get(key)
    notes=[]
    if rejected:notes.append(f"{rejected} registros rejeitados")
    if warning:notes.append(warning)
    if e["expected"] and count<e["expected"]:notes.append(f"{count}/{e['expected']} partidas esperadas")
    if expected and not set(range(1,expected+1)).issubset(rounds):
        reason=f"{len(rounds & set(range(1,expected+1)))}/{expected} rodadas identificadas; edição ainda incompleta"
        c.execute("DELETE FROM event_publications WHERE event_key=?",(key,))
        c.execute("INSERT OR REPLACE INTO event_imports VALUES(?,?,?,?,?)",(key,"incomplete",accepted,rejected,reason))
        return "incomplete"
    if e["format"]=="team":
        summary=summarize(e,rows)
        if summary["unassigned"]:notes.append(f"{summary['unassigned']} partidas sem equipe/rodada")
        official=c.execute("SELECT payload FROM event_official WHERE event_key=?",(key,)).fetchone()
        if official:
            roster=json.loads(official[0]);observed={normalized(t["name"]):t for t in summary["teams"]}
            missing=0
            for o in roster:
                t=observed.get(normalized(o["name"])) or observed.get(normalized(o["federation"]))
                if o.get("matches") and (not t or t["complete_matches"]<o["matches"]):missing+=1
            if missing:notes.append(f"{missing} equipes com cobertura PGN inferior ao número oficial de confrontos")
        else:notes.append("Classificação oficial indisponível")
    playable=sum(bool(g["playable"]) for g in rows)
    if not count or not playable:raise ValueError("Nenhuma partida com lances reproduzíveis")
    if playable<count:notes.append(f"{playable}/{count} partidas com lances reproduzíveis")
    if key in PHASES:
        _,summary=phase_view(e,rows)
        if any(p["id"]=="pending" for p in summary["phases"]):notes.append("Partidas com fase pendente")
        if any(score(g["result"]) is None for g in rows):notes.append("Resultado pendente")
    else:
        summary=reconcile_teams(summarize(e,rows),json.loads(official[0]) if e["format"]=="team" and official else [])
    c.execute("INSERT OR REPLACE INTO event_statistics VALUES(?,?,?)",(key,count,json.dumps(summary,ensure_ascii=False)))
    coverage="partial" if notes else "source"
    c.execute("INSERT OR REPLACE INTO event_publications VALUES(?,?,?,?,?,?)",(key,count,len(rounds),source_hash,coverage,PROVISION_VERSION))
    c.execute("INSERT OR REPLACE INTO event_imports VALUES(?,?,?,?,?)",(key,"warnings" if notes else "ready",accepted,rejected," · ".join(notes) or None))
    return coverage

@router.get("")
def catalog():
    with connect() as c:
        initialize(c)
        c.execute("BEGIN" if not c.in_transaction else "SELECT 1")
        statuses={r["event_key"]:dict(r) for r in c.execute("SELECT * FROM event_imports")}
        counts={(r[0],r[1]):r[2] for r in c.execute("SELECT hc.edition,hc.provenance,COUNT(DISTINCT h.game_id) FROM historical_corpora hc JOIN historical_entries h ON h.corpus_id=hc.id GROUP BY hc.edition,hc.provenance")}
        result=[]
        for k,e in sorted(CATALOG.items(),key=lambda p:-p[1]["year"]):
            count=counts.get((k,e["url"]),0);p=published(c,e,None if k in PHASES else count)
            s=statuses.get(k,{})
            status=s.get("status","pending")
            if not p and status in ("ready","warnings"):status="pending"
            result.append(dict(e,imported=p["game_count"] if p else 0,preparing_count=count,status=status,
                               available=bool(p),coverage=p["coverage"] if p else None,
                               round_count=p["round_count"] if p else None,expected_rounds=EXPECTED_ROUNDS.get(k),error=s.get("error")))
        return result

@router.get("/{key}")
def detail(key:str,phase:str|None=None):
    e=entry(key)
    with connect() as c:
        initialize(c)
        if not c.in_transaction:c.execute("BEGIN")
        state=c.execute("SELECT * FROM event_imports WHERE event_key=?",(key,)).fetchone()
        p=published(c,e)
        if not p:raise HTTPException(409,"Edição em preparação automática ou ainda não validada. Nenhuma estatística parcial será exibida.")
        rows=get_rows(c,key)
        official=c.execute("SELECT payload FROM event_official WHERE event_key=?",(key,)).fetchone()
        stats=c.execute("SELECT payload FROM event_statistics WHERE event_key=? AND game_count=?",(key,p["game_count"])).fetchone()
        if not stats:raise HTTPException(409,"Estatísticas locais ainda não instaladas")
        if key in PHASES:
            # A legacy publication may have the right count and combined scores.
            # Recount in the same read transaction, even on a warm cache.
            rows,summary=phase_view(e,rows,phase)
        elif phase is not None:raise HTTPException(404,"Fase desconhecida nesta edição")
        else:summary=json.loads(stats[0])
    return dict(event=e,games=rows,**summary,official_loaded=bool(official),import_status=dict(state) if state else None,publication=p,expected_rounds=EXPECTED_ROUNDS.get(key))

def prepare_roster(key):
    e=entry(key)
    if e["kind"]!="cup":return
    with connect() as c:
        initialize(c)
        if c.execute("SELECT 1 FROM event_rosters WHERE event_key=?",(key,)).fetchone():return
    rows=fetch_roster(e["year"])
    with connect() as c:c.execute("INSERT OR REPLACE INTO event_rosters VALUES(?,?,?)",(key,json.dumps(rows,ensure_ascii=False),roster_url(e["year"])))

LOCK=threading.Lock()
def cache_path(key):
    path=db_path().parent/"event_sources"
    path.mkdir(parents=True,exist_ok=True)
    return path/(key+".pgn")

def fetch_source(key,stop=None):
    e=entry(key);path=cache_path(key)
    if path.is_file() and path.stat().st_size<=40_000_000:return path.read_bytes()
    data=bytearray()
    urls=[e["url"]] if key!="WorldChamp2018" else [TWIC+"wch18.pgn",TWIC+"wchr18.pgn"]
    for url in urls:
        with httpx.stream("GET",url,timeout=45,follow_redirects=False,headers={"User-Agent":"ChessBuilder/0.1"}) as res:
            res.raise_for_status()
            for chunk in res.iter_bytes():
                if stop is not None and stop.is_set():raise InterruptedError("Provisionamento interrompido")
                data.extend(chunk)
                if len(data)>40_000_000:raise ValueError("Arquivo acima do limite")
        data.extend(b"\n\n")
    if b"[White " not in data or b"[Black " not in data:raise ValueError("Fonte não contém PGN")
    tmp=path.with_suffix(".tmp");tmp.write_bytes(data);tmp.replace(path)
    return bytes(data)

def prepare(key,stop=None,refresh=False):
    e=entry(key)
    with LOCK:
        if stop is not None and stop.is_set():return None
        with connect() as c:
            initialize(c)
            p=published(c,e)
            if p and not refresh:return p
            old=c.execute("SELECT status FROM event_imports WHERE event_key=?",(key,)).fetchone()
            refresh=refresh or bool(old and old[0]=="incomplete")
            c.execute("DELETE FROM event_publications WHERE event_key=?",(key,))
            c.execute("INSERT OR REPLACE INTO event_imports(event_key,status) VALUES(?,'running')",(key,))
        try:
            if refresh:cache_path(key).unlink(missing_ok=True)
            data=fetch_source(key,stop)
            try:pgn=data.decode("utf-8-sig")
            except UnicodeDecodeError:pgn=data.decode("latin-1")
            accepted,rejected=ingest(key,pgn,stop)
            if stop is not None and stop.is_set():raise InterruptedError("Provisionamento interrompido")
            if not accepted:raise ValueError("Nenhuma partida válida")
            warning=None
            if key in CR_IDS:
                try:
                    official=official_ranking(key)
                    with connect() as c:c.execute("INSERT OR REPLACE INTO event_official VALUES(?,?)",(key,json.dumps(official,ensure_ascii=False)))
                except (httpx.HTTPError,ValueError) as exc:warning="Classificação oficial indisponível: "+str(exc)[:300]
            with connect() as c:
                c.execute("BEGIN IMMEDIATE")
                coverage=publish(c,key,accepted,rejected,hashlib.sha256(data).hexdigest(),warning)
            return {"accepted":accepted,"rejected":rejected,"coverage":coverage}
        except InterruptedError:
            with connect() as c:c.execute("UPDATE event_imports SET status='pending' WHERE event_key=?",(key,))
            return None
        except Exception as exc:
            with connect() as c:c.execute("UPDATE event_imports SET status='failed',error=? WHERE event_key=?",(str(exc)[:500],key))
            raise

# The interactive API no longer starts expensive network imports.
@router.post("/{key}/download")
def download(key:str):
    entry(key)
    raise HTTPException(409,"O acervo é preparado automaticamente pelo serviço histórico.")
