"""Initial local provisioning, independent of the Stockfish queue."""
import os
import threading
import logging
from fastapi import APIRouter
from chessbuilder.db import connect
from chessbuilder.champions import CHAMPIONS,fetch_champion
from chessbuilder.historical import EDITION_IDS,fetch_edition
from chessbuilder.events import CATALOG,published,initialize as initialize_events
from chessbuilder.event_seed import install

router=APIRouter(prefix="/api/historical")
log=logging.getLogger(__name__)
COLLECTIONS=tuple(("championships",e) for e in EDITION_IDS)+tuple(("champions",x[0]) for x in CHAMPIONS)
DONE=("ready","warnings")

def key(kind,slug):return kind+":"+slug

def enabled():return os.environ.get("CHESSBUILDER_AUTO_HISTORY","1")!="0"

def record(k,status,processed=0,rejected=0,error=None):
    with connect() as c:
        c.execute("""INSERT INTO historical_setup(collection,status,processed,rejected,error) VALUES(?,?,?,?,?)
            ON CONFLICT(collection) DO UPDATE SET status=excluded.status,processed=excluded.processed,rejected=excluded.rejected,error=excluded.error""",
            (k,status,processed,rejected,error))

def provision(stop,collections=COLLECTIONS):
    for kind,slug in collections:
        if stop.is_set():break
        k=key(kind,slug)
        with connect() as c:
            row=c.execute("SELECT status FROM historical_setup WHERE collection=?",(k,)).fetchone()
        if row and row[0] in DONE:continue
        try:
            record(k,"running")
            fn=fetch_champion if kind=="champions" else fetch_edition
            r=fn(slug,stop)
            count=r["added"]+r["duplicates"];rejected=len(r["errors"])
            if r.get("interrupted") or stop.is_set():
                record(k,"pending",count,rejected);break
            if not count:record(k,"failed",count,rejected,"Nenhuma partida válida recebida")
            else:record(k,"warnings" if rejected else "ready",count,rejected)
        except Exception as exc:
            record(k,"failed",error=str(getattr(exc,"detail",exc))[:400])
            log.warning("Historical collection %s: %s",k,exc)
        if stop.wait(.5):break

def provision_events(stop):
    # Recent major competitions first, then older editions. No interaction triggers downloads.
    priority={"olympiad":0,"cup":1,"candidates":2,"world":3}
    keys=sorted(CATALOG,key=lambda k:(priority[CATALOG[k]["kind"]],-CATALOG[k]["year"],k))
    # Install all event games and statistics from local bundles.
    for slug in keys:
        if stop.is_set():return
        try:install(slug)
        except Exception as exc:log.warning("Local event installation %s: %s",slug,exc)
    for slug in keys:
        if stop.is_set():break
        try:
            with connect() as c:
                initialize_events(c)
                publication=published(c,CATALOG[slug])
                has_official=c.execute('SELECT 1 FROM event_official WHERE event_key=?',(slug,)).fetchone()
            if not publication:continue
            if CATALOG[slug]['kind']=='world':
                record(key('championships',slug),'warnings' if publication['coverage']=='partial' else 'ready',publication['game_count'])
        except Exception as exc:
            log.warning("Historical event %s: %s",slug,exc)
        if stop.wait(.25):break

def provision_all(stop):
    provision_events(stop)
    provision(stop,tuple((kind,slug) for kind,slug in COLLECTIONS if kind=='champions'))
    # Retry errors and incomplete sources without re-downloading published editions.
    while not stop.wait(900):
        provision_events(stop)

class HistoricalSetup:
    def __init__(self):
        self.stop_event=threading.Event()
        self.thread=None
    def start(self):
        if enabled():
            self.thread=threading.Thread(target=provision_all,args=(self.stop_event,),name="historical-setup",daemon=True)
            self.thread.start()
    def stop(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=2)

@router.get("/setup")
def status():
    with connect() as c:rows={r["collection"]:dict(r) for r in c.execute("SELECT * FROM historical_setup")}
    return {"enabled":enabled(),"collections":[{"kind":kind,"slug":slug,**rows.get(key(kind,slug),{"status":"pending","processed":0,"rejected":0,"error":None})} for kind,slug in COLLECTIONS]}
