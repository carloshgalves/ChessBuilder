"""Incremental synchronization of registered public accounts."""
import logging
import os
import threading
import time
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter
from chessbuilder.db import connect
from chessbuilder.importer import HEADERS,SYNC_LOCK,RetryLater,sync_unlocked

router=APIRouter(prefix="/api/auto-sync")
log=logging.getLogger(__name__)

def enabled():
    return os.environ.get("CHESSBUILDER_AUTO_SYNC","1")!="0"

def interval(source):
    return 60 if source=="lichess" else 300

def stamp():
    return datetime.now(timezone.utc).isoformat()

def initialize():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS auto_sync_accounts(
            account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
            last_attempt TEXT,last_success TEXT,next_poll REAL NOT NULL DEFAULT 0,
            last_added INTEGER NOT NULL DEFAULT 0,total_added INTEGER NOT NULL DEFAULT 0,
            failures INTEGER NOT NULL DEFAULT 0,error TEXT,status TEXT NOT NULL DEFAULT 'idle')""")
        c.execute("UPDATE auto_sync_accounts SET status='idle' WHERE status='running'")

def sync_once(account,client,clock=time.time):
    aid=account["id"];source=account["source"]
    if not SYNC_LOCK.acquire(blocking=False):return False
    try:
        with connect() as c:
            c.execute("INSERT OR IGNORE INTO auto_sync_accounts(account_id) VALUES(?)",(aid,))
            c.execute("UPDATE auto_sync_accounts SET status='running',last_attempt=? WHERE account_id=?",(stamp(),aid))
        added=0;error=None;retry_after=0
        try:
            result=sync_unlocked(source,account["username"],client)
            added=result["added"]
            if result["errors"]:error=f'{len(result["errors"])} registros pendentes: '+str(result["errors"][0].get("error",""))[:300]
        except RetryLater as exc:
            retry_after=exc.seconds
            error=str(exc)
        except Exception as exc:
            error=str(exc)[:400];log.warning("Automatic synchronization %s/%s: %s",source,account["username"],error)
        with connect() as c:
            failures=c.execute("SELECT failures FROM auto_sync_accounts WHERE account_id=?",(aid,)).fetchone()[0]
            failures=failures+1 if error else 0
            delay=min(3600,max(interval(source),60)*2**min(failures,5))
            c.execute("""UPDATE auto_sync_accounts SET status=?,last_success=CASE WHEN ? IS NULL THEN ? ELSE last_success END,
              next_poll=?,last_added=?,total_added=total_added+?,failures=?,error=? WHERE account_id=?""",
              ("error" if error else "idle",error,stamp(),clock()+max(delay,retry_after),added,added,failures,error,aid))
        return True
    finally:
        SYNC_LOCK.release()

class AutoSync:
    def __init__(self):
        self.stop_event=threading.Event();self.thread=None
    def start(self):
        initialize()
        if not enabled():return
        self.thread=threading.Thread(target=self.run,name="account-auto-sync",daemon=True)
        self.thread.start()
    def run(self):
        # One request sequence at a time, shared with manual sync.
        with httpx.Client(headers=HEADERS,timeout=httpx.Timeout(45,connect=10)) as client:
            while not self.stop_event.is_set():
                try:
                    with connect() as c:
                        accounts=[dict(r) for r in c.execute("""SELECT a.id,a.source,a.username FROM accounts a
                          LEFT JOIN auto_sync_accounts s ON s.account_id=a.id
                          WHERE a.source IN ('lichess','chess.com') AND COALESCE(s.next_poll,0)<=?
                          ORDER BY COALESCE(s.next_poll,0),a.id""",(time.time(),))]
                    for account in accounts:
                        if self.stop_event.is_set():break
                        if not sync_once(account,client):break
                except Exception:
                    log.exception("Automatic synchronization cycle failed")
                self.stop_event.wait(10)
    def stop(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=2)

@router.get("")
def status():
    with connect() as c:
        rows=[dict(r) for r in c.execute("""SELECT a.id,a.source,a.username,s.last_attempt,s.last_success,s.next_poll,
            COALESCE(s.last_added,0) AS last_added,COALESCE(s.total_added,0) AS total_added,
            COALESCE(s.status,'pending') AS status,s.error FROM accounts a LEFT JOIN auto_sync_accounts s
            ON s.account_id=a.id WHERE a.source IN ('lichess','chess.com') ORDER BY a.id""")]
        cleanup=c.execute("SELECT removed FROM data_cleanup WHERE key='daily-v1'").fetchone()
    return {"enabled":enabled(),"accounts":rows,"total_added":sum(r["total_added"] for r in rows),"daily_removed":cleanup[0] if cleanup else 0}
