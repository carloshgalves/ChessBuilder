"""Bounded, on-demand import of public individual Chess-Results events."""
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlencode, urljoin
from html.parser import HTMLParser

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from chessbuilder.db import connect

router = APIRouter(prefix="/api/chess-results")
HOST = "chess-results.com"
BASE = "https://chess-results.com"
MAX_BYTES = 5_000_000
MAX_PLAYERS = 3000

def normalized(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", s.casefold()) if not unicodedata.combining(c)).replace(",", " ").split())

def key(s):
    return re.sub(r"[^a-z0-9]", "", normalized(s).replace("+/-", " delta ").replace("±", " delta "))

def number(s, positive=False):
    try:
        s = str(s).strip().replace("½", ".5" if str(s).strip() != "½" else "0.5").replace(",", ".")
        if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", s):
            return None
        n = float(s)
        return (int(n) if n.is_integer() else n) if not positive or n > 0 else None
    except (ValueError, TypeError, OverflowError):
        return None

def allowed(url, fide=False):
    p = urlsplit(url)
    if p.scheme != "https" or not (p.hostname == "ratings.fide.com" if fide else re.fullmatch(r"(?:(?:s[1-9]\d*|www)\.)?chess-results\.com", p.hostname or "")) or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Use uma URL HTTPS oficial do Chess-Results")
    return p

def event_id(url):
    p = allowed(url)
    m = re.fullmatch(r"/tnr(\d{1,12})\.aspx", p.path, re.I)
    if not m:
        raise ValueError("Informe o endereço de um evento (tnr...aspx)")
    return int(m[1])

def event_url(tid, **params):
    return f"{BASE}/tnr{tid}.aspx?" + urlencode({"lan": 1, **params})

class Page(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.headings = []
        self.links = []
        self.row_links = {}
        self.forms = []
        self.stack = []
        self.row = None
        self.cell = None
        self.heading = None
        self.anchor = None
        self.form = None
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self.tables.append([])
            self.stack.append((self.row, self.cell, self.tables[-1]))
            self.row = self.cell = None
        elif tag == "tr" and self.stack:
            self.row = []
            self.stack[-1][2].append(self.row)
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
        elif tag in ("h1", "h2", "h3"):
            self.heading = []
        elif tag == "a":
            self.anchor = (a.get("href", ""), [])
            if self.row is not None: self.row_links.setdefault(id(self.row), []).append(self.anchor)
        elif tag == "form":
            self.form = {"action": a.get("action", ""), "inputs": []}
            self.forms.append(self.form)
        elif tag == "input" and self.form is not None:
            self.form["inputs"].append(a)
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)
        if self.heading is not None: self.heading.append(data)
        if self.anchor is not None: self.anchor[1].append(data)
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr": self.row = None
        elif tag == "table" and self.stack:
            self.row, self.cell, _ = self.stack.pop()
        elif tag in ("h1", "h2", "h3") and self.heading is not None:
            self.headings.append(" ".join("".join(self.heading).split()))
            self.heading = None
        elif tag == "a" and self.anchor is not None:
            self.links.append((self.anchor[0], " ".join("".join(self.anchor[1]).split())))
            self.anchor = None
        elif tag == "form": self.form = None

def request(client, url, data=None, fide=False):
    for _ in range(4):
        allowed(url, fide=fide)
        with client.stream("POST" if data is not None else "GET", url, data=data) as r:
            if r.status_code in (301,302,303,307,308):
                url = urljoin(url, r.headers["location"])
                if r.status_code in (301,302,303): data = None
                continue
            r.raise_for_status()
            buf = bytearray()
            for part in r.iter_bytes():
                buf.extend(part)
                if len(buf) > MAX_BYTES: raise ValueError("Página excede o limite de importação")
            return Page(bytes(buf).decode(r.encoding or "utf-8", errors="replace")), url
    raise ValueError("Redirecionamentos demais")

def get_page(client, url):
    page, final = request(client, url)
    # Follow the site's explicit public details button, not a guessed bypass.
    for form in page.forms:
        button = next((i for i in form["inputs"] if i.get("name") and "show tournament details" in i.get("value","").casefold()), None)
        if button:
            fields = {i["name"]:i.get("value","") for i in form["inputs"] if i.get("name") and i.get("type","").lower()=="hidden"}
            fields[button["name"]] = button.get("value","")
            time.sleep(.5)
            return request(client, urljoin(final, form["action"] or final), fields)[0]
    return page

def rows(page, required):
    for table in page.tables:
        for i, row in enumerate(table):
            ks = [key(x) for x in row]
            if all(any(alias in ks for alias in choices) for choices in required):
                for vals in table[i+1:]:
                    if len(vals) >= len(ks):
                        yield {**dict(zip(ks, vals[:len(ks)])), "__links": [(href," ".join("".join(parts).split())) for href,parts in page.row_links.get(id(vals),[])]}
                return

def pick(d, *names):
    return next((d[k] for k in names if d.get(k)), "")

def roster(page):
    found = []
    for row in rows(page, [("no","snr","sno","nr"), ("name",)]):
        snr = number(pick(row,"no","snr","sno","nr"), True)
        name = pick(row,"name")
        if not isinstance(snr,int) or not name: continue
        fide = pick(row,"fideid")
        found.append({"snr":snr,"name":name,"fide_id":fide if fide.isdigit() and int(fide)>0 else None,
            "federation":pick(row,"fed","federation"),"club":pick(row,"clubcity","club"),
            "rating_international":number(pick(row,"rtgi"),True),"rating_published":number(pick(row,"rtg","rtgi","rtgn"),True),
            "rating_national":number(pick(row,"rtgn"),True),
            "rank":None,"points":None,"performance":None})
    if not found or len(found)>MAX_PLAYERS or len({p["snr"] for p in found})!=len(found):
        raise ValueError("Lista individual indisponível, não reconhecida ou acima do limite")
    return found

def standings(page, players):
    by = {p["snr"]:p for p in players}
    for row in rows(page,[("rk","rank"),("snr","sno"),("pts","points")]):
        p = by.get(number(pick(row,"snr","sno")))
        if p:
            p.update(rank=number(pick(row,"rk","rank"),True),points=number(pick(row,"pts","points")),performance=number(pick(row,"rp","rtgperf","performance"),True))

def parse_detail(page, player, *, require_id=False):
    labels = {}
    for table in page.tables:
        for row in table:
            if len(row)==2: labels[key(row[0])] = row[1]
    rounds = []
    for row in rows(page,[("rd","round"),("name",),("res","result")]):
        rd = number(pick(row,"rd","round"),True)
        if not isinstance(rd,int): continue
        result = pick(row,"res","result")
        col = pick(row,"c","color").lower()
        combined = re.fullmatch(r"([wb])\s*(.+)",result,re.I)
        if combined: col,result=combined[1].lower(),combined[2].strip()
        rounds.append({"round":rd,"opponent":pick(row,"name"),"opponent_snr":number(pick(row,"snr","sno"),True),
            "rating":number(pick(row,"rtgi","rtg"),True),"color":{"w":"white","b":"black"}.get(col),
            "result":result,"rating_change":number(pick(row,"rtgdelta","deltartg","rtgchange"))})
    delta = number(pick(labels,"fidertgdelta","fideratingdelta","ratingdifference","ratingchange"))
    initial = number(pick(labels,"ratinginternational","internationalrating"),True) or player["rating_international"]
    if not labels.get("startingrank") or number(labels["startingrank"]) != player["snr"] or not labels.get("name") or normalized(labels["name"]) != normalized(player["name"]):
        raise ValueError("Ficha individual não corresponde ao participante")
    if require_id and (not player["fide_id"] or labels.get("fideid") != player["fide_id"]):
        raise HTTPException(409,"Ficha de homônimo sem confirmação do ID FIDE. Atualize a lista e confira a seleção.")
    if labels.get("fideid") and player["fide_id"] and labels["fideid"] != player["fide_id"]:
        raise ValueError("FIDE ID divergente")
    played = [r for r in rounds if r["opponent_snr"] and r["color"] and r["result"] in ("1","0","½","0.5","1/2")]
    return {**player,"rating_international":initial,
        "rank":number(pick(labels,"rank","place"),True) or player["rank"],
        "points":number(pick(labels,"points","pts","totalpoints")) if pick(labels,"points","pts","totalpoints") else player["points"],
        "performance":number(pick(labels,"ratingperformance","performancerating","performance","rp"),True) or player["performance"],
        "rating_change":delta,"projected_rating":round(initial+delta,1) if initial is not None and delta is not None else None,
        "official_ratings":None,"rounds":rounds,
        "wins":sum(r["result"]=="1" for r in played),"draws":sum(r["result"] in ("½","0.5","1/2") for r in played),
        "losses":sum(r["result"]=="0" for r in played)}

def parse_fide_ratings(page):
    for row in rows(page,[("period",),("stdrating",),("rpd",),("blz",)]):
        period = pick(row,"period")
        if re.fullmatch(r"\d{4}-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)",period):
            return {"period":period,"standard":number(row["stdrating"],True),"rapid":number(row["rpd"],True),"blitz":number(row["blz"],True)}
    return None

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS cr_events(id INTEGER PRIMARY KEY, payload TEXT NOT NULL, selected INTEGER, fetched TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS cr_players(event_id INTEGER NOT NULL REFERENCES cr_events(id) ON DELETE CASCADE, snr INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(event_id,snr))")

    c.execute("""CREATE TABLE IF NOT EXISTS cr_previous_cards(
        event_id INTEGER NOT NULL REFERENCES cr_events(id),
        fetched TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(event_id,payload))""")


def unique_numbers(players):
    by_id = {}
    for player in players:
        fid = player["fide_id"]
        if fid:
            by_id[fid] = player["snr"] if fid not in by_id else None
    return {fid: snr for fid, snr in by_id.items() if snr is not None}


def update_cards(c, previous, players):
    """Remap a full roster atomically, including swapped opponent numbers."""
    tid = previous["id"]
    current = unique_numbers(players)
    mapping = {old: current[fid] for fid, old in unique_numbers(previous["players"]).items()
               if fid in current}
    roster_by_number = {p["snr"]: p for p in players}
    cards = c.execute("SELECT snr,payload FROM cr_players WHERE event_id=?", (tid,)).fetchall()
    c.execute("DELETE FROM cr_players WHERE event_id=?", (tid,))
    for old, raw in cards:
        detail = json.loads(raw)
        new = mapping.get(old)
        c.execute("INSERT OR IGNORE INTO cr_previous_cards VALUES(?,?,?)", (tid, previous["fetched"], raw))
        if not new or detail.get("fide_id") != roster_by_number[new]["fide_id"]:
            continue
        detail.update(snr=new, name=roster_by_number[new]["name"])
        for rd in detail.get("rounds", []):
            rd["opponent_snr"] = mapping.get(rd.get("opponent_snr"))
        detail["cached_at"] = detail.get("cached_at", previous["fetched"])
        c.execute("INSERT INTO cr_players VALUES(?,?,?)", (tid, new, json.dumps(detail,ensure_ascii=False)))
    return mapping.get(previous["selected"])


def get_event(c, tid):
    row = c.execute("SELECT * FROM cr_events WHERE id=?",(tid,)).fetchone()
    if not row: raise HTTPException(404,"Evento não importado")
    return {**json.loads(row["payload"]), "selected":row["selected"],"fetched":row["fetched"]}

def client():
    return httpx.Client(timeout=15, follow_redirects=False, trust_env=False, headers={"User-Agent":"ChessBuilder/0.1 (interactive event import)"})

class ImportEvent(BaseModel):
    url:str=Field(max_length=1000)
    name:str=Field(default="",max_length=200)

@router.get("/events")
def events():
    with connect() as c:
        schema(c)
        return [get_event(c,r[0]) for r in c.execute("SELECT id FROM cr_events ORDER BY fetched DESC")]

@router.post("/events")
def import_event(body:ImportEvent):
    try:
        tid=event_id(body.url)
        with client() as h:
            page=get_page(h,event_url(tid,art=0))
            players=roster(page)
            title=next((x for x in page.headings if x and key(x) not in ("startingrank","alphabeticallist","chessresultscom")),f"Evento {tid}")
            # art=1 without rd normally selects the latest available ranking.
            time.sleep(.5)
            try: standings(get_page(h,event_url(tid,art=1)),players)
            except (httpx.HTTPError,ValueError): pass
    except (httpx.HTTPError,ValueError) as e:
        raise HTTPException(422,f"Não foi possível importar o Chess-Results: {e}") from e
    q=normalized(body.name)
    matches=[p["snr"] for p in players if q and (normalized(p["name"])==q or all(t in normalized(p["name"]).split() for t in q.split()))]
    event={"id":tid,"title":title,"url":event_url(tid),"players":players,"matches":matches}
    with connect() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        selected=None
        if c.execute("SELECT 1 FROM cr_events WHERE id=?",(tid,)).fetchone():
            selected=update_cards(c,get_event(c,tid),players)
        elif len(matches)==1 and matches[0] in unique_numbers(players).values():
            selected=matches[0]
        c.execute("INSERT INTO cr_events VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,selected=excluded.selected,fetched=excluded.fetched",
            (tid,json.dumps(event,ensure_ascii=False),selected,datetime.now(timezone.utc).isoformat()))
        return get_event(c,tid)

class Selection(BaseModel):
    fetched:str|None=None
    snr:int=Field(ge=1)

@router.put("/events/{tid}/selection")
def select_player(tid:int, body:Selection):
    with connect() as c:
        schema(c); c.execute("BEGIN IMMEDIATE")
        e=get_event(c,tid)
        if body.fetched and body.fetched != e["fetched"]:
            raise HTTPException(409,"Lista alterada. Reabra o evento antes de confirmar.")
        if not any(p["snr"]==body.snr for p in e["players"]): raise HTTPException(404,"Jogador não encontrado")
        c.execute("UPDATE cr_events SET selected=? WHERE id=?",(body.snr,tid))
        return get_event(c,tid)

@router.get("/events/{tid}/players/{snr}")
def player_detail(tid:int,snr:int,refresh:bool=False):
    with connect() as c:
        schema(c); e=get_event(c,tid)
        player=next((p for p in e["players"] if p["snr"]==snr),None)
        if player is None: raise HTTPException(404,"Jogador não encontrado")
        cached=c.execute("SELECT payload FROM cr_players WHERE event_id=? AND snr=?",(tid,snr)).fetchone()
        if cached and not refresh: return json.loads(cached[0])
    try:
        with client() as h:
            page=get_page(h,event_url(tid,art=9,snr=snr))
        homonym=any(p["snr"]!=snr and normalized(p["name"])==normalized(player["name"]) for p in e["players"])
        if homonym and unique_numbers(e["players"]).get(player["fide_id"]) != snr:
            raise HTTPException(409,"Homônimos sem ID FIDE único. Confira a lista antes de atualizar a ficha.")
        detail=parse_detail(page,player,require_id=homonym)
        if player["fide_id"]:
            try:
                with client() as h:
                    profile,_=request(h,"https://ratings.fide.com/profile/"+player["fide_id"],fide=True)
                detail["official_ratings"]=parse_fide_ratings(profile)
            except (httpx.HTTPError,ValueError): pass
        if not detail["rounds"]: detail["warning"]="Ficha de rodadas não disponível ou formato não reconhecido."
    except (httpx.HTTPError,ValueError):
        raise HTTPException(502,"Ficha individual indisponível no Chess-Results; tente novamente.")
    with connect() as c:
        schema(c)
        c.execute("BEGIN IMMEDIATE")
        if get_event(c,tid)["fetched"] != e["fetched"]:
            raise HTTPException(409,"Lista alterada. Reabra o evento.")
        if cached:
            c.execute("INSERT OR IGNORE INTO cr_previous_cards VALUES(?,?,?)",(tid,e["fetched"],cached[0]))
        c.execute("INSERT INTO cr_players VALUES(?,?,?) ON CONFLICT(event_id,snr) DO UPDATE SET payload=excluded.payload",(tid,snr,json.dumps(detail,ensure_ascii=False)))
    return detail

@router.get("/history/{tid}/{snr}")
def history(tid:int,snr:int):
    with connect() as c:
        schema(c); e=get_event(c,tid)
        player=next((p for p in e["players"] if p["snr"]==snr),None)
        if player is None: raise HTTPException(404,"Jogador não encontrado")
        matches=[]
        for row in c.execute("SELECT payload,fetched FROM cr_events ORDER BY fetched DESC"):
            event=json.loads(row["payload"])
            for p in event["players"]:
                # Never automatically merge namesakes without an ID.
                if (player["fide_id"] and p["fide_id"]==player["fide_id"]) or (event["id"]==tid and p["snr"]==snr):
                    saved=c.execute("SELECT payload FROM cr_players WHERE event_id=? AND snr=?",(event["id"],p["snr"])).fetchone()
                    stats=json.loads(saved[0]) if saved else p
                    matches.append({"event_id":event["id"],"title":event["title"],"url":event["url"],**{k:stats.get(k) for k in (*p.keys(),"rating_change","projected_rating")}})
        return {"events":matches,"search_url":BASE+"/SpielerSuche.aspx?lan=10",
            "fide_url":f"https://ratings.fide.com/profile/{player['fide_id']}" if player["fide_id"] else None,
            "scope":"Eventos importados localmente; sem FIDE ID não há associação automática entre torneios."}

def search_form(page, fide_id):
    """Only submit a recognized public FIDE-ID search field and search button."""
    for form in page.forms:
        inputs=form["inputs"]
        field=next((i for i in inputs if i.get("name") and i.get("type","text").lower() in ("text","number","search") and "fide" in key(i.get("name","")+i.get("id",""))),None)
        button=next((i for i in inputs if i.get("name") and i.get("type","").lower()=="submit" and ("search" in normalized(i.get("value","")) or "suche" in key(i.get("name","")))),None)
        if not field or not button: continue
        data={i["name"]:i.get("value","") for i in inputs if i.get("name") and (i.get("type","").lower()=="hidden" or (i.get("type","text").lower() in ("text","number","search")) or (i.get("type","").lower() in ("checkbox","radio") and "checked" in i))}
        data[field["name"]]=fide_id
        data[button["name"]]=button.get("value","")
        return form["action"],data
    raise ValueError("Formulário de pesquisa não reconhecido")

def search_results(page, final, fide_id):
    result={}
    recognized=False
    for row in rows(page,[("fideid",),("tournament","tournamentname","nameoftournament")]):
        recognized=True
        if pick(row,"fideid").strip()!=fide_id: continue
        for href, label in row["__links"]:
            try: tid=event_id(urljoin(final,href))
            except ValueError: continue
            result[tid]={"event_id":tid,"title":pick(row,"tournament","tournamentname","nameoftournament") or label,"url":event_url(tid)}
    if not recognized:
        raise ValueError("Não foi possível reconhecer a lista de resultados da pesquisa")
    return list(result.values())[:100]

@router.get("/history/{tid}/{snr}/discover")
def discover(tid:int,snr:int):
    with connect() as c:
        schema(c); e=get_event(c,tid)
        p=next((x for x in e["players"] if x["snr"]==snr),None)
        if not p: raise HTTPException(404,"Jogador não encontrado")
        if not p["fide_id"]: raise HTTPException(422,"A pesquisa automática exige FIDE ID; use a pesquisa manual por nome.")
    try:
        with client() as h:
            page,final=request(h,BASE+"/SpielerSuche.aspx?lan=1")
            action,data=search_form(page,p["fide_id"])
            destination=urljoin(final,action or final)
            if urlsplit(destination).path.lower() not in ("/spielersuche.aspx","/test/spielersuche.aspx"):
                raise ValueError("Destino da pesquisa inesperado")
            time.sleep(.5)
            response,final=request(h,destination,data)
            results=search_results(response,final,p["fide_id"])
        return {"events":results,"scope":"Resultados reconhecidos da consulta pública por FIDE ID (até 100; cobertura não garantida)."}
    except (httpx.HTTPError,ValueError) as exc:
        raise HTTPException(502,"Pesquisa automática indisponível; use o link de pesquisa externa.") from exc
