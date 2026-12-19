"""Private competitive profile and calendar; federation membership is explicit."""
import json
import re
from datetime import date,datetime,timezone
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field,model_validator
from chessbuilder.db import connect
from chessbuilder import chess_results as cr

router=APIRouter(prefix="/api/my-profile")
Federation=Literal["fide","cbx"]
def stamp():return datetime.now(timezone.utc).isoformat()
def schema(c):
    cr.schema(c)
    c.execute("""CREATE TABLE IF NOT EXISTS competitive_identity(
        federation TEXT PRIMARY KEY CHECK(federation IN ('fide','cbx')),
        external_id TEXT NOT NULL, ratings TEXT, fetched TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS competitive_results(
        event_id INTEGER NOT NULL REFERENCES cr_events(id), federation TEXT NOT NULL,
        player_key TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(event_id,federation))""")
    c.execute("""CREATE TABLE IF NOT EXISTS competitive_calendar(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, start_date TEXT NOT NULL,end_date TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('interested','registered')), venue TEXT NOT NULL,
        url TEXT NOT NULL, notes TEXT NOT NULL, tournament_id INTEGER UNIQUE REFERENCES tournaments(id),
        event_id INTEGER UNIQUE REFERENCES cr_events(id))""")

class Identity(BaseModel):
    external_id:str=Field(pattern=r"^[0-9]{1,15}$")
@router.put("/identity/{federation}")
def identity(federation:Federation,body:Identity):
    if int(body.external_id)==0:raise HTTPException(422,"Identificador inválido")
    with connect() as c:
        schema(c);c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT external_id FROM competitive_identity WHERE federation=?",(federation,)).fetchone()
        if old and old[0]!=body.external_id and c.execute("SELECT 1 FROM competitive_results WHERE federation=?",(federation,)).fetchone():
            raise HTTPException(409,"Remova os vínculos desta federação antes de trocar a identidade.")
        c.execute("""INSERT INTO competitive_identity(federation,external_id) VALUES(?,?)
        ON CONFLICT(federation) DO UPDATE SET ratings=CASE WHEN external_id=excluded.external_id THEN ratings ELSE NULL END,
        fetched=CASE WHEN external_id=excluded.external_id THEN fetched ELSE NULL END,external_id=excluded.external_id""",(federation,body.external_id))
    return {"external_id":body.external_id}

class CBXRating(BaseModel):
    standard:int|None=Field(default=None,ge=1,le=4000)
    rapid:int|None=Field(default=None,ge=1,le=4000)
    blitz:int|None=Field(default=None,ge=1,le=4000)
    period:date
@router.put("/ratings/cbx")
def cbx_rating(body:CBXRating):
    with connect() as c:
        schema(c)
        data=body.model_dump(mode="json");data["source"]="manual"
        if not c.execute("UPDATE competitive_identity SET ratings=?,fetched=? WHERE federation='cbx'",(json.dumps(data),stamp())).rowcount:
            raise HTTPException(409,"Cadastre primeiro o ID CBX")
    return data

@router.post("/ratings/fide")
def fide_rating():
    with connect() as c:
        schema(c);r=c.execute("SELECT external_id FROM competitive_identity WHERE federation='fide'").fetchone()
    if not r:raise HTTPException(409,"Cadastre primeiro o FIDE ID")
    fid=r[0]
    try:
        with cr.client() as h:
            page,_=cr.request(h,"https://ratings.fide.com/profile/"+fid,fide=True)
        ratings=cr.parse_fide_ratings(page)
        if not ratings:raise ValueError("rating table not recognized")
    except Exception as exc:raise HTTPException(502,"Não foi possível reconhecer o rating FIDE; os dados anteriores foram preservados.") from exc
    ratings["source"]="FIDE"
    with connect() as c:
        schema(c)
        if not c.execute("UPDATE competitive_identity SET ratings=?,fetched=? WHERE federation='fide' AND external_id=?",(json.dumps(ratings),stamp(),fid)).rowcount:
            raise HTTPException(409,"Identidade alterada durante a consulta")
    return ratings

class Classification(BaseModel):
    federations:list[Federation]=Field(max_length=2)
    confirmed:Literal[True]
@router.put("/results/{event_id}")
def classify(event_id:int,body:Classification):
    with connect() as c:
        schema(c);c.execute("BEGIN IMMEDIATE")
        event=cr.get_event(c,event_id)
        player=next((p for p in event["players"] if p["snr"]==event["selected"]),None)
        if body.federations and not player:raise HTTPException(409,"Marque primeiro seu resultado no Chess-Results")
        if player:
            cached=c.execute("SELECT payload FROM cr_players WHERE event_id=? AND snr=?",(event_id,player["snr"])).fetchone()
            detail=json.loads(cached[0]) if cached else {}
            data={**player,**detail,"event_id":event_id,"title":event["title"],"url":event["url"]}
            for fed in set(body.federations):
                row=c.execute("SELECT external_id FROM competitive_identity WHERE federation=?",(fed,)).fetchone()
                if not row:raise HTTPException(409,"Cadastre o ID "+fed.upper()+" antes de vincular resultados")
                if fed=="fide" and player.get("fide_id") and player["fide_id"]!=row[0]:
                    raise HTTPException(409,"FIDE ID do participante não corresponde ao perfil")
        c.execute("DELETE FROM competitive_results WHERE event_id=?",(event_id,))
        for fed in set(body.federations):
            c.execute("INSERT INTO competitive_results VALUES(?,?,?,?)",(event_id,fed,str(player.get("fide_id") or player["name"]),json.dumps(data,ensure_ascii=False)))
    return {"federations":sorted(set(body.federations))}

def online(c,source):
    accounts=[]
    for account in c.execute("SELECT id,username FROM accounts WHERE source=? ORDER BY username",(source,)).fetchall():
        games=c.execute("""SELECT g.id,g.played_at,g.speed,g.result,
            CASE WHEN ga.player_color='white' THEN g.white_rating WHEN ga.player_color='black' THEN g.black_rating END AS rating,
            ga.player_color AS color FROM game_accounts ga JOIN games g ON g.id=ga.game_id
            WHERE ga.account_id=? AND ga.player_color IS NOT NULL ORDER BY g.played_at DESC,g.id DESC""",(account["id"],)).fetchall()
        modes={}
        for g in games:
            m=modes.setdefault(g["speed"] or "unknown",{"games":0,"wins":0,"draws":0,"losses":0,"last_rating":None,"rating_date":None})
            m["games"]+=1
            if g["result"]=="1/2-1/2":m["draws"]+=1
            elif g["result"] in ("1-0","0-1"):
                won=(g["result"]=="1-0")== (g["color"]=="white")
                m["wins" if won else "losses"]+=1
            if m["last_rating"] is None and g["rating"] is not None and g["played_at"]:
                m["last_rating"]=g["rating"];m["rating_date"]=g["played_at"]
        accounts.append({**dict(account),"modes":modes})
    return accounts

@router.get("")
def profile():
    with connect() as c:
        schema(c)
        name=c.execute("SELECT name FROM profiles WHERE id=1").fetchone()[0]
        feds={}
        for fed in ("fide","cbx"):
            r=c.execute("SELECT * FROM competitive_identity WHERE federation=?",(fed,)).fetchone()
            results=[json.loads(x[0]) for x in c.execute("SELECT payload FROM competitive_results WHERE federation=? ORDER BY event_id DESC",(fed,))]
            feds[fed]={"external_id":r["external_id"] if r else None,"ratings":json.loads(r["ratings"]) if r and r["ratings"] else None,"fetched":r["fetched"] if r else None,"results":results}
        events=[]
        for r in c.execute("SELECT id FROM cr_events WHERE selected IS NOT NULL ORDER BY fetched DESC"):
            e=cr.get_event(c,r[0]);p=next((x for x in e["players"] if x["snr"]==e["selected"]),None)
            if p:events.append({"id":e["id"],"title":e["title"],"name":p["name"],"federations":[x[0] for x in c.execute("SELECT federation FROM competitive_results WHERE event_id=?",(e["id"],))]})
        return {"name":name,**feds,"lichess":online(c,"lichess"),"chess.com":online(c,"chess.com"),"events":events}

class CalendarEntry(BaseModel):
    name:str=Field(min_length=1,max_length=200)
    start_date:date
    end_date:date
    status:Literal["interested","registered"]
    venue:str=Field(default="",max_length=200)
    url:str=Field(default="",max_length=1000)
    notes:str=Field(default="",max_length=2000)
    resolve_dates:Literal["align","unlink"]|None=Field(default=None,exclude=True)
    tournament_id:int|None=Field(default=None,ge=1)
    event_id:int|None=Field(default=None,ge=1)
    @model_validator(mode="after")
    def check(self):
        if self.end_date<self.start_date:raise ValueError("Data final anterior à inicial")
        if self.url and not re.match(r"^https?://[^\s]+$",self.url):raise ValueError("URL inválida")
        if self.tournament_id and self.event_id:raise ValueError("Vincule apenas uma origem")
        return self

@router.get("/calendar")
def calendar():
    with connect() as c:
        schema(c)
        return [dict(r) for r in c.execute("SELECT * FROM competitive_calendar ORDER BY start_date,end_date,id")]

def write_calendar(body,cid=None):
    values=body.model_dump(mode="json")
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        schema(c)
        if cid is not None:
            old=c.execute("""SELECT a.tournament_id,a.start_date,a.end_date,t.start_date AS first,t.end_date AS last
                FROM competitive_calendar a LEFT JOIN tournaments t ON t.id=a.tournament_id WHERE a.id=?""",(cid,)).fetchone()
            if old and old["tournament_id"] and (old["start_date"],old["end_date"])!=(old["first"],old["last"]):
                if body.resolve_dates=="unlink" and not body.tournament_id and not body.event_id:
                    values.update(start_date=old["start_date"],end_date=old["end_date"])
                elif body.resolve_dates!="align" or body.tournament_id!=old["tournament_id"]:
                    raise HTTPException(409,"Confirme se deseja alinhar as datas ou desvincular o torneio.")
        if body.tournament_id:
            origin=c.execute("SELECT start_date,end_date FROM tournaments WHERE id=?",(body.tournament_id,)).fetchone()
            if not origin:raise HTTPException(409,"Torneio inexistente")
            values.update(dict(origin))
        try:
            if cid is None:
                cid=c.execute("INSERT INTO competitive_calendar("+",".join(values)+") VALUES("+",".join("?" for _ in values)+")",tuple(values.values())).lastrowid
            elif not c.execute("UPDATE competitive_calendar SET "+",".join(k+"=?" for k in values)+" WHERE id=?",(*values.values(),cid)).rowcount:
                raise HTTPException(404,"Evento não encontrado")
        except __import__("sqlite3").IntegrityError:raise HTTPException(409,"Vínculo inexistente ou evento já cadastrado")
        return dict(c.execute("SELECT * FROM competitive_calendar WHERE id=?",(cid,)).fetchone())
@router.post("/calendar")
def create_calendar(body:CalendarEntry):return write_calendar(body)
@router.put("/calendar/{cid}")
def update_calendar(cid:int,body:CalendarEntry):return write_calendar(body,cid)
@router.delete("/calendar/{cid}")
def remove_calendar(cid:int):
    with connect() as c:
        schema(c)
        if not c.execute("DELETE FROM competitive_calendar WHERE id=?",(cid,)).rowcount:raise HTTPException(404,"Evento não encontrado")
    return {"removed":True}
