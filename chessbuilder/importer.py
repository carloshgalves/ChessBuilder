import hashlib
import math
from email.utils import parsedate_to_datetime
import io
import json
import re
import time
import threading
from datetime import datetime, timezone
from urllib.parse import quote, unquote, urlparse, urljoin

import chess
import chess.pgn
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from chessbuilder.account_ratings import sync_account_ratings
from chessbuilder.db import connect

router=APIRouter(prefix="/api")
HEADERS={"User-Agent":"ChessBuilder/0.1 (local chess analysis)"}
def iso(timestamp):
    return datetime.fromtimestamp(timestamp,tz=timezone.utc).isoformat() if timestamp is not None else None

def game_date(headers):
    value=headers.get("UTCDate",headers.get("Date",""))
    try:
        return datetime.strptime(value+" "+headers.get("UTCTime","00:00:00"),"%Y.%m.%d %H:%M:%S").replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return None

def integer(value):
    try:
        return int(value)
    except (ValueError,TypeError):
        return None

def speed(control):
    m=re.fullmatch(r"(\d+)(?:\+(\d+))?",control or "")
    if not m:
        return None
    seconds=int(m[1])+40*int(m[2] or 0)
    return "bullet" if seconds<180 else "blitz" if seconds<600 else "rapid" if seconds<3600 else "classical"

def is_daily(speed_value=None,control=None,event=None):
    if str(speed_value or "").strip().lower() in {"daily","correspondence","postal","diaria","diária"}:return True
    # Explicit per-move correspondence time control, not multi-stage OTB.
    if re.fullmatch(r"1/[0-9]+",control or "") and int(control.split("/")[1])>=86400:return True
    return bool(re.search(r"\b(?:daily chess|correspondence(?: chess)?|postal chess|xadrez por correspond[eê]ncia)\b",event or "",re.I))

def context_key(board):
    raw=board.root().fen(en_passant="fen")+"|"+" ".join(m.uci() for m in board.move_stack)
    return hashlib.sha256(raw.encode()).hexdigest()

def parse(text):
    stream=io.StringIO(text)
    while True:
        offset=stream.tell()
        game=chess.pgn.read_game(stream)
        if game is None:
            break
        raw=text[offset:stream.tell()].strip()
        yield game,raw

def opening_name(value):
    if not value:
        return None
    parsed=urlparse(value)
    if parsed.hostname in ("www.chess.com","chess.com") and parsed.path.startswith("/openings/"):
        return unquote(parsed.path.split("/openings/",1)[1]).replace("-"," ")
    return value

def link_account(conn,gid,account,color):
    if account is not None:
        conn.execute("""INSERT INTO game_accounts(game_id,account_id,player_color) VALUES(?,?,?)
            ON CONFLICT(game_id,account_id) DO UPDATE SET player_color=excluded.player_color WHERE game_accounts.player_color IS NULL AND excluded.player_color IS NOT NULL""",(gid,account,color))

def write_moves(conn,game_id,game):
    board=game.board()
    for ply,node in enumerate(game.mainline(),1):
        fen=board.fen()
        key=context_key(board)
        conn.execute("INSERT OR IGNORE INTO positions(fen,history_key) VALUES(?,?)",(fen,key))
        pos=conn.execute("SELECT id FROM positions WHERE history_key=?",(key,)).fetchone()[0]
        san=board.san(node.move)
        board.push(node.move)
        conn.execute("INSERT INTO moves VALUES(?,?,?,?,?,?,?)",(game_id,ply,pos,san,node.move.uci(),board.fen(),node.clock()))

def restore_empty_games():
    # Only reconstruct from a complete, locally stored, matching PGN.
    # Preserve genuine zero-move games and all existing nonempty histories.
    with connect() as c:
        ids=[r[0] for r in c.execute("SELECT id FROM games g WHERE NOT EXISTS(SELECT 1 FROM moves m WHERE m.game_id=g.id)")]
    restored=0
    for gid in ids:
        with connect() as c:
            c.execute("BEGIN IMMEDIATE")
            g=c.execute("SELECT initial_fen,pgn,white,black FROM games WHERE id=?",(gid,)).fetchone()
            if not g or c.execute("SELECT 1 FROM moves WHERE game_id=?",(gid,)).fetchone():continue
            try:
                parsed=list(parse(g["pgn"]))
                if len(parsed)!=1:continue
                game,_=parsed[0]
                if game.errors or not game.board().is_valid() or game.board().fen()!=g["initial_fen"] or game.headers.get("White","?")!=g["white"] or game.headers.get("Black","?")!=g["black"] or not game.variations:continue
            except (ValueError,TypeError):continue
            write_moves(c,gid,game);restored+=1
    return restored

def enrich_timing(conn,gid,incoming,control):
    """On repeated imports, fill missing clock annotations only for identical histories."""
    saved=conn.execute("SELECT pgn,initial_fen,time_control FROM games WHERE id=?",(gid,)).fetchone()
    rows=conn.execute("SELECT ply,uci,clock FROM moves WHERE game_id=? ORDER BY ply",(gid,)).fetchall()
    nodes=list(incoming.mainline())
    if incoming.board().fen()!=saved["initial_fen"] or [n.move.uci() for n in nodes]!=[m["uci"] for m in rows]:return
    if not any(n.clock() is not None or n.emt() is not None for n in nodes):return
    old=chess.pgn.read_game(io.StringIO(saved["pgn"]))
    if not old or old.errors or old.board().fen()!=saved["initial_fen"]:return
    prior=list(old.mainline())
    if [n.move.uci() for n in prior]!=[m["uci"] for m in rows]:return
    changed=False
    for row,n,p in zip(rows,nodes,prior):
        clock=p.clock()
        if clock is None and n.clock() is not None:
            clock=n.clock();p.set_clock(clock);changed=True
        if row["clock"] is None and clock is not None:
            conn.execute("UPDATE moves SET clock=? WHERE game_id=? AND ply=?",(clock,gid,row["ply"]))
        if p.emt() is None and n.emt() is not None:p.set_emt(n.emt());changed=True
    if control and not saved["time_control"]:
        conn.execute("UPDATE games SET time_control=? WHERE id=?",(control,gid))
        old.headers["TimeControl"]=control;changed=True
    if changed:
        conn.execute("UPDATE games SET pgn=? WHERE id=?",(old.accept(chess.pgn.StringExporter(headers=True,variations=True,comments=True)),gid))

def store(game,raw,source="pgn",external_id=None,account=None,username=None,meta=None):
    if game.errors:
        raise ValueError("PGN inválido: "+str(game.errors[0]))
    if game.headers.get("Variant","Standard") not in ("Standard","Chess"):
        raise ValueError("Variante não suportada")
    meta=meta or {}
    h=game.headers
    if is_daily(meta.get("speed"),h.get("TimeControl"),h.get("Event")):return False
    board=game.board()
    if not board.is_valid():
        raise ValueError("Posição inicial inválida")
    initial=board.fen()
    white,black=h.get("White","?"),h.get("Black","?")
    color=next((c for c,n in (("white",white),("black",black)) if username and n.casefold()==username.casefold()),None)
    control=h.get("TimeControl")
    external_id=external_id or hashlib.sha256(raw.encode()).hexdigest()
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        existing=conn.execute("SELECT id,player_color,account_id,initial_fen,white,black FROM games WHERE source=? AND external_id=?",(source,external_id)).fetchone()
        if existing:
            link_account(conn,existing["id"],account,color)
            if game.variations and existing["initial_fen"]==initial and existing["white"].casefold()==white.casefold() and existing["black"].casefold()==black.casefold() and not conn.execute("SELECT 1 FROM moves WHERE game_id=?",(existing["id"],)).fetchone():
                write_moves(conn,existing["id"],game)
                conn.execute("UPDATE games SET pgn=? WHERE id=?",(raw,existing["id"]))
            if existing["initial_fen"]==initial and existing["white"].casefold()==white.casefold() and existing["black"].casefold()==black.casefold():
                enrich_timing(conn,existing["id"],game,control)
            if existing["player_color"] is None and color is not None:
                conn.execute("UPDATE games SET player_color=?,account_id=COALESCE(account_id,?) WHERE id=?",(color,account,existing["id"]))
            return False
        cur=conn.execute("""INSERT INTO games(source,external_id,account_id,played_at,speed,white,black,white_rating,black_rating,result,player_color,opening,eco,termination,initial_fen,pgn,time_control) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (source,external_id,account,meta.get("played_at") or game_date(h),meta.get("speed") or speed(control),white,black,integer(h.get("WhiteElo")),integer(h.get("BlackElo")),h.get("Result","*"),color,h.get("Opening") or opening_name(meta.get("opening") or h.get("ECOUrl")),h.get("ECO"),meta.get("termination") or h.get("Termination"),initial,raw,control))
        game_id=cur.lastrowid
        link_account(conn,game_id,account,color)
        write_moves(conn,game_id,game)
    return True

def account_id(source,username):
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO accounts(source,username) VALUES(?,?)",(source,username))
        row=c.execute("SELECT * FROM accounts WHERE source=? AND username=?",(source,username)).fetchone()
        # A newly registered account can already occur in the opposite seat of
        # a previously imported game; link it without importing a duplicate.
        c.execute("""INSERT OR IGNORE INTO game_accounts(game_id,account_id,player_color)
            SELECT id,?,CASE WHEN white=? COLLATE NOCASE THEN 'white' ELSE 'black' END
            FROM games WHERE source=? AND (white=? COLLATE NOCASE OR black=? COLLATE NOCASE)""",(row["id"],username,source,username,username))
        return dict(row)

class RetryLater(httpx.HTTPError):
    def __init__(self,seconds):
        self.seconds=seconds
        super().__init__(f"A fonte pediu uma pausa. Tente novamente após {seconds} segundos.")


def retry_delay(headers,attempt):
    value=headers.get("Retry-After","").strip()
    if not value:
        return 2**attempt
    try:
        if value.isascii() and value.isdigit():
            seconds=int(value) if len(value)<=10 else 10**10
        else:
            seconds=math.ceil((parsedate_to_datetime(value)-datetime.now(timezone.utc)).total_seconds())
    except (TypeError,ValueError,OverflowError):
        return 2**attempt
    if seconds>60:
        raise RetryLater(seconds)
    return max(1,seconds)


def request(client,url,**kw):
    # Limit redirects to the official HTTPS API; never forward to arbitrary hosts.
    redirects=0
    for i in range(4):
        try:
            while True:
                res=client.get(url,follow_redirects=False,**kw)
                if res.status_code not in (301,302,303,307,308):
                    break
                location=res.headers.get("Location")
                if not location or redirects>=3:
                    res.raise_for_status()
                target=urljoin(str(res.url),location)
                parsed=urlparse(target)
                if parsed.scheme!="https" or parsed.hostname!="api.chess.com" or parsed.port not in (None,443) or parsed.username is not None or parsed.password is not None:
                    raise ValueError("Redirecionamento externo inválido")
                url=target
                redirects+=1
            if res.status_code not in (429,500,502,503,504):
                res.raise_for_status()
                return res
            if i==3:
                res.raise_for_status()
            time.sleep(retry_delay(res.headers,i))
        except httpx.TransportError:
            if i==3: raise
            time.sleep(2**i)
    raise RuntimeError("Falha na requisição")

SYNC_LOCK=threading.Lock()

def sync(source,username,client):
    with SYNC_LOCK:return sync_unlocked(source,username,client)

class MissingAccount(httpx.HTTPStatusError):
    """Only a definitive 404 from the game discovery endpoint."""


def discover(response):
    if response.status_code == 404:
        raise MissingAccount("Conta não encontrada", request=response.request, response=response)
    response.raise_for_status()


def sync_unlocked(source,username,client):
    if source=="chess.com":
        username=username.lower()
    with connect() as c:
        known=c.execute("SELECT cursor FROM accounts WHERE source=? AND username=?",(source,username)).fetchone()
    cursor=known[0] if known else None
    added=skipped=excluded=0
    errors=[]
    def ingest(raw,external,meta):
        nonlocal added,skipped,excluded
        try:
            parsed=list(parse(raw))
            if len(parsed)!=1: raise ValueError("Esperada uma partida")
            g,p=parsed[0]
            if is_daily(meta.get("speed"),g.headers.get("TimeControl"),g.headers.get("Event")):excluded+=1;return
            if g.headers.get("Result") not in ("1-0","0-1","1/2-1/2"):return
            if store(g,p,source,external,account["id"],username,meta): added+=1
            else: skipped+=1
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            errors.append({"id":external,"error":str(exc)})
    if source=="chess.com":
        try:
            urls=request(client,"https://api.chess.com/pub/player/"+quote(username,safe="")+"/games/archives").json()["archives"]
        except httpx.HTTPStatusError as exc:
            discover(exc.response)
            raise
        if not isinstance(urls,list): raise ValueError("Lista de arquivos inválida")
        account=account_id(source,username)
        completed=set(json.loads(account["cursor"] or "[]"))
        today=datetime.now(timezone.utc)
        current=today.strftime("%Y/%m")
        from datetime import timedelta
        previous=(today.replace(day=1)-timedelta(days=1)).strftime("%Y/%m")
        for url in reversed(urls):
            parsed_url=urlparse(url)
            if parsed_url.scheme!="https" or parsed_url.hostname!="api.chess.com": raise ValueError("Arquivo externo inválido")
            if url in completed and not (url.endswith(current) or (today.day<=2 and url.endswith(previous))): continue
            before=len(errors)
            for item in reversed(request(client,url).json()["games"]):
                if item.get("rules") not in (None,"chess"): continue
                if is_daily(item.get("time_class"),item.get("time_control")):excluded+=1;continue
                if not item.get("pgn") or not item.get("url"):
                    errors.append({"id":item.get("url"),"error":"Partida sem PGN ou identificador"})
                    continue
                ingest(item["pgn"],item["url"],{"played_at":iso(item.get("end_time")),"speed":item.get("time_class"),"opening":item.get("eco"),"termination":(item.get("white",{}).get("result") if item.get("white",{}).get("result")!="win" else item.get("black",{}).get("result"))})
            if len(errors)==before and not url.endswith(current): completed.add(url)
            with connect() as c: c.execute("UPDATE accounts SET cursor=? WHERE id=? AND cursor IS NOT ?",(json.dumps(sorted(completed)),account["id"],json.dumps(sorted(completed))))
    else:
        params={"pgnInJson":"true","clocks":"true","opening":"true","sort":"dateDesc","finished":"true","ongoing":"false","perfType":"ultraBullet,bullet,blitz,rapid,classical"}
        if cursor: params["since"]=max(0,int(cursor)-172800000)
        url="https://lichess.org/api/games/user/"+quote(username,safe="")
        latest=int(cursor or 0)
        for attempt in range(4):
            try:
                with client.stream("GET",url,params=params,headers={"Accept":"application/x-ndjson"}) as response:
                    if response.status_code in (429,500,502,503,504) and attempt<3:
                        delay=retry_delay(response.headers,attempt)
                    else:
                        discover(response)
                        account=account_id(source,username)
                        for line in response.iter_lines():
                            if not line.strip(): continue
                            try:
                                item=json.loads(line)
                                if item.get("variant")!="standard": continue
                                ts=item.get("createdAt")
                                if is_daily(item.get("speed"),event=item.get("perf")):excluded+=1;latest=max(latest,ts or 0);continue
                                if item.get("status") in ("created","started","aborted","noStart"):continue
                                ingest(item["pgn"],item["id"],{"played_at":iso(ts/1000) if ts is not None else None,"speed":item.get("speed"),"opening":(item.get("opening") or {}).get("name"),"termination":item.get("status")})
                                latest=max(latest,ts or 0)
                            except (ValueError,TypeError,KeyError,AttributeError) as exc:
                                errors.append({"error":"Registro Lichess inválido: "+str(exc)})
                        break
                time.sleep(delay)
            except httpx.TransportError:
                if attempt==3: raise
                time.sleep(2**attempt)
        if not errors:
            with connect() as c: c.execute("UPDATE accounts SET cursor=? WHERE id=? AND cursor IS NOT ?",(str(latest),account["id"],str(latest)))
    try:
        sync_account_ratings(account["id"],source,username,client,request)
    except (httpx.HTTPError,ValueError,TypeError,AttributeError):
        errors.append({"error":"Rating indisponível. Tente sincronizar novamente mais tarde."})
    return {"added":added,"skipped":skipped,"excluded":excluded,"errors":errors}

class SyncRequest(BaseModel):
    source:str
    username:str=Field(min_length=1,max_length=64,pattern=r"^[A-Za-z0-9_-]+$")

class PGNRequest(BaseModel):
    pgn:str=Field(min_length=1,max_length=20_000_000)
    username:str|None=None

@router.post("/import/sync")
def sync_endpoint(body:SyncRequest):
    if body.source not in ("chess.com","lichess"):
        raise HTTPException(422,"Fonte inválida")
    try:
        with httpx.Client(headers=HEADERS,timeout=httpx.Timeout(90,connect=15)) as client:
            return sync(body.source,body.username,client)
    except RetryLater as exc:
        raise HTTPException(503,f"{body.source} · {body.username}. {exc}",headers={"Retry-After":str(exc.seconds)}) from exc
    except MissingAccount as exc:
        raise HTTPException(404,f"{body.source} não encontrou a conta {body.username}. Confira a plataforma e o nome de usuário.") from exc
    except (httpx.HTTPError,ValueError,KeyError,TypeError) as exc:
        raise HTTPException(502,f"Não foi possível consultar {body.username} em {body.source}. Tente sincronizar novamente mais tarde.") from exc

@router.post("/import/pgn")
def import_pgn(body:PGNRequest):
    added=skipped=excluded=0
    errors=[]
    for i,(game,raw) in enumerate(parse(body.pgn),1):
        try:
            if is_daily(control=game.headers.get("TimeControl"),event=game.headers.get("Event")):excluded+=1;continue
            if store(game,raw,username=body.username): added+=1
            else: skipped+=1
        except ValueError as exc:
            errors.append({"game":i,"error":str(exc)})
    if not added and not skipped and not excluded and not errors: errors.append({"error":"Nenhuma partida encontrada"})
    return {"added":added,"skipped":skipped,"excluded":excluded,"errors":errors}

@router.get("/accounts")
def accounts():
    with connect() as c: return [dict(r) for r in c.execute("SELECT id,source,username FROM accounts ORDER BY source,username")]

