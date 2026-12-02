"""One-time cleanup of correspondence games and their dependent training records."""
import json
import re
from chessbuilder.db import connect
from chessbuilder.importer import is_daily

def purge_daily():
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("CREATE TABLE IF NOT EXISTS data_cleanup(key TEXT PRIMARY KEY,removed INTEGER NOT NULL)")
        done=c.execute("SELECT removed FROM data_cleanup WHERE key='daily-v1'").fetchone()
        if done:return done[0]
        c.execute("CREATE TEMP TABLE daily_ids(id INTEGER PRIMARY KEY)")
        rows=c.execute("""SELECT id,speed,time_control,pgn FROM games WHERE lower(COALESCE(speed,'')) IN
            ('daily','correspondence','postal','diaria','diária') OR time_control LIKE '1/%'
            OR pgn LIKE '%correspondence%' OR pgn LIKE '%daily chess%' OR pgn LIKE '%postal chess%'
            OR pgn LIKE '%xadrez por correspond%'""")
        ids=[]
        for row in rows:
            event=re.search(r'^\[Event "([^"]*)"',row["pgn"],re.M)
            if is_daily(row["speed"],row["time_control"],event.group(1) if event else None):ids.append((row["id"],))
        c.executemany("INSERT INTO daily_ids VALUES(?)",ids)
        games="(SELECT id FROM daily_ids)"
        c.execute("CREATE TEMP TABLE daily_items(id INTEGER PRIMARY KEY)")
        c.execute(f"INSERT INTO daily_items SELECT id FROM training_items WHERE game_id IN {games} OR job_id IN (SELECT id FROM jobs WHERE game_id IN {games})")
        items="(SELECT id FROM daily_items)"
        attempts=f"(SELECT id FROM training_attempts WHERE item_id IN {items})"
        # Remove only affected items; preserve other games, positions, books, and attempts.
        for table in ("training_mistakes","review_events"):
            c.execute(f"DELETE FROM {table} WHERE attempt_id IN {attempts}")
        c.execute(f"DELETE FROM review_schedule WHERE item_id IN {items} OR last_attempt_id IN {attempts}")
        for table in ("coach_session_items","wood_cycle_items"):
            c.execute(f"DELETE FROM {table} WHERE item_id IN {items} OR attempt_id IN {attempts}")
        c.execute(f"UPDATE book_candidates SET item_id=NULL,status='position' WHERE item_id IN {items}")
        c.execute(f"DELETE FROM training_quarantine WHERE item_id IN {items}")
        c.execute(f"DELETE FROM training_attempts WHERE item_id IN {items}")
        c.execute(f"DELETE FROM training_items WHERE id IN {items}")
        retired={r[0] for r in c.execute("SELECT id FROM daily_items")}
        if retired:
            for row in c.execute("SELECT id,item_ids FROM wood_collections").fetchall():
                old=json.loads(row["item_ids"]);new=[i for i in old if i not in retired]
                if new!=old:c.execute("UPDATE wood_collections SET item_ids=? WHERE id=?",(json.dumps(new),row["id"]))
        game_ids={x[0] for x in ids}
        if game_ids:
            for row in c.execute("SELECT id,plan FROM coach_sessions").fetchall():
                plan=json.loads(row["plan"])
                if not isinstance(plan,dict):continue
                changed=False
                if isinstance(plan.get("items"),list):
                    old=plan["items"];plan["items"]=[x for x in old if x.get("item_id") not in retired];changed=changed or old!=plan["items"]
                scope=plan.get("scope")
                if isinstance(scope,dict) and isinstance(scope.get("game_ids"),list):
                    old=scope["game_ids"];scope["game_ids"]=[x for x in old if x not in game_ids];changed=changed or old!=scope["game_ids"]
                if isinstance(plan.get("opening_advice"),list):
                    old=plan["opening_advice"];plan["opening_advice"]=[x for x in old if (x.get("example") or {}).get("game_id") not in game_ids];changed=changed or old!=plan["opening_advice"]
                if changed:c.execute("UPDATE coach_sessions SET plan=? WHERE id=?",(json.dumps(plan),row["id"]))
        c.execute(f"DELETE FROM attempts WHERE exercise_id IN (SELECT id FROM exercises WHERE source_game IN {games})")
        c.execute(f"DELETE FROM exercises WHERE source_game IN {games}")
        c.execute(f"DELETE FROM findings WHERE game_id IN {games}")
        for table,column in (("bot_games","linked_game_id"),("tournament_rounds","game_id"),("book_fragments","game_id")):
            c.execute(f"UPDATE {table} SET {column}=NULL WHERE {column} IN {games}")
        c.execute(f"DELETE FROM historical_entries WHERE game_id IN {games}")
        for table in ("historical_display","historical_display_v2"):
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                c.execute(f"DELETE FROM {table} WHERE game_id IN {games}")
        c.execute(f"DELETE FROM jobs WHERE game_id IN {games}")
        c.execute(f"DELETE FROM games WHERE id IN {games}")
        c.execute("INSERT INTO data_cleanup VALUES('daily-v1',?)",(len(ids),))
        return len(ids)
