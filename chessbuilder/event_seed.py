"""Local event SQLite snapshots. Network collection is a build-time operation only."""
import gzip
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from chessbuilder.db import connect,migrate,db_path
from chessbuilder import events

log=logging.getLogger(__name__)
ROOT=Path(__file__).resolve().parent/"event_seeds"
GAME_COLS="source,external_id,played_at,speed,white,black,white_rating,black_rating,result,opening,eco,termination,initial_fen,pgn,time_control"

def install(key,root=ROOT):
    e=events.entry(key)
    with connect() as c:
        events.initialize(c)
        publication=events.published(c,e)
    seed=root/(key+".sqlite3.gz")
    manifest=root/(key+".json")
    if not seed.is_file() or not manifest.is_file():
        if publication:return False
        # Existing local cache may be used, but never fetch games over HTTP.
        cache=events.cache_path(key)
        if cache.is_file():
            data=cache.read_bytes()
            try:raw=data.decode("utf-8-sig")
            except UnicodeDecodeError:raw=data.decode("latin-1")
            accepted,rejected=events.ingest(key,raw)
            with connect() as c:
                events.initialize(c);events.publish(c,key,accepted,rejected,hashlib.sha256(data).hexdigest())
            return True
        with connect() as c:
            events.initialize(c)
            c.execute("INSERT OR REPLACE INTO event_imports(event_key,status,error) VALUES(?,'missing_seed','Acervo ainda não distribuído nesta versão')",(key,))
        return False
    meta=json.loads(manifest.read_text())
    if meta["key"]!=key or hashlib.sha256(seed.read_bytes()).hexdigest()!=meta["sha256"]:raise ValueError("Snapshot inválido: "+key)
    if publication and publication["game_count"]>=meta["games"] and publication["source_hash"]==meta["sha256"]:
        if key in events.PHASES:
            with connect() as c:
                c.execute("BEGIN IMMEDIATE")
                if events.published(c,e)==publication:
                    _,summary=events.phase_view(e,events.get_rows(c,key,source_only=True))
                    payload=json.dumps(summary,ensure_ascii=False)
                    c.execute("UPDATE event_statistics SET payload=? WHERE event_key=? AND payload<>?",
                              (payload,key,payload))
        return False
    with tempfile.TemporaryDirectory(dir=db_path().parent) as td:
        path=Path(td)/"seed.sqlite3"
        with gzip.open(seed,"rb") as src,path.open("wb") as dst:shutil.copyfileobj(src,dst)
        with connect() as c:
            events.initialize(c)
            c.execute("ATTACH DATABASE ? AS seed",(str(path),))
            if c.execute("PRAGMA seed.quick_check").fetchone()[0]!="ok":raise ValueError("Snapshot corrompido")
            if c.execute("SELECT COUNT(*) FROM seed.games").fetchone()[0]!=meta["games"]:raise ValueError("Contagem do snapshot divergente")
            c.execute("BEGIN IMMEDIATE")
            c.execute(f"INSERT OR IGNORE INTO main.games({GAME_COLS}) SELECT {GAME_COLS} FROM seed.games WHERE source='historical'")
            c.execute("CREATE TEMP TABLE seed_game_map AS SELECT s.id AS old_id,g.id AS new_id FROM seed.games s JOIN main.games g ON g.source=s.source AND g.external_id=s.external_id")
            c.execute("CREATE UNIQUE INDEX seed_game_map_idx ON seed_game_map(old_id)")
            # Never overwrite a user's existing analysis, moves, clock values or comments.
            c.execute("CREATE TEMP TABLE seed_missing_moves AS SELECT m.old_id,m.new_id FROM seed_game_map m WHERE NOT EXISTS(SELECT 1 FROM main.moves x WHERE x.game_id=m.new_id)")
            c.execute("CREATE UNIQUE INDEX seed_missing_moves_idx ON seed_missing_moves(old_id)")
            c.execute("INSERT OR IGNORE INTO main.positions(fen,history_key) SELECT fen,history_key FROM seed.positions")
            c.execute("""INSERT OR IGNORE INTO main.moves(game_id,ply,position_id,san,uci,fen_after,clock)
                SELECT gm.new_id,m.ply,p.id,m.san,m.uci,m.fen_after,m.clock FROM seed.moves m
                JOIN seed_missing_moves gm ON gm.old_id=m.game_id
                LEFT JOIN seed.positions sp ON sp.id=m.position_id LEFT JOIN main.positions p ON p.history_key=sp.history_key""")
            c.execute("INSERT OR IGNORE INTO main.historical_corpora(edition,provenance,expected_games) SELECT edition,provenance,expected_games FROM seed.historical_corpora")
            # The source can confirm phase metadata for a game already linked by a manual import.
            c.execute("""INSERT INTO main.historical_entries(corpus_id,game_id,event,round)
              SELECT hc.id,gm.new_id,h.event,h.round FROM seed.historical_entries h JOIN seed.historical_corpora sc ON sc.id=h.corpus_id
              JOIN main.historical_corpora hc ON hc.edition=sc.edition AND hc.provenance=sc.provenance
              JOIN seed_game_map gm ON gm.old_id=h.game_id
              WHERE 1 ON CONFLICT(corpus_id,game_id) DO UPDATE SET event=excluded.event,round=excluded.round
              WHERE ? AND (historical_entries.event IS NOT excluded.event OR historical_entries.round IS NOT excluded.round)""",
              (key in events.PHASES,))
            c.execute("""INSERT OR REPLACE INTO main.event_records
              SELECT e.event_key,gm.new_id,e.round_label,e.white_team,e.black_team,e.white_fide,e.black_fide FROM seed.event_records e JOIN seed_game_map gm ON gm.old_id=e.game_id WHERE e.event_key=?""",(key,))
            c.execute("""INSERT OR REPLACE INTO main.event_game_federations
              SELECT e.event_key,gm.new_id,e.white_country,e.black_country FROM seed.event_game_federations e JOIN seed_game_map gm ON gm.old_id=e.game_id WHERE e.event_key=?""",(key,))
            c.execute("INSERT OR REPLACE INTO main.event_rosters SELECT * FROM seed.event_rosters WHERE event_key=?",(key,))
            c.execute("INSERT OR REPLACE INTO main.event_official SELECT * FROM seed.event_official WHERE event_key=?",(key,))
            count=events.local_count(c,e)
            if count<meta["games"]:raise ValueError("Acervo local incompleto após instalação")
            playable=sum(bool(g["playable"]) for g in events.get_rows(c,key,source_only=key in events.PHASES))
            if playable<meta.get("playable",1):raise ValueError("Faltam lances após instalação do snapshot")
            coverage=events.publish(c,key,count,meta["rejected"],meta["sha256"])
            if coverage=="incomplete":raise ValueError("Snapshot não cobre as rodadas esperadas")
    return True

def build(key,root=ROOT):
    """Run in an isolated build environment. No user database is touched."""
    root.mkdir(parents=True,exist_ok=True)
    e=events.entry(key)
    dest=root/(key+".sqlite3.gz")
    manifest=root/(key+".json")
    if dest.exists() and manifest.exists():
        meta=json.loads(manifest.read_text())
        if meta.get("bundle_version")==2 and hashlib.sha256(dest.read_bytes()).hexdigest()==meta["sha256"]:return
    old=os.environ.get("CHESSBUILDER_DATA_DIR")
    try:
        with tempfile.TemporaryDirectory() as td:
            os.environ["CHESSBUILDER_DATA_DIR"]=td
            migrate()
            data=events.fetch_source(key)
            try:raw=data.decode("utf-8-sig")
            except UnicodeDecodeError:raw=data.decode("latin-1")
            accepted,rejected=events.ingest(key,raw,facts_only=True)
            if not accepted:raise ValueError("Nenhuma partida válida")
            with connect() as c:
                events.initialize(c)
                coverage=events.publish(c,key,accepted,rejected,hashlib.sha256(data).hexdigest())
                count=events.local_count(c,e)
                if coverage=="incomplete":raise ValueError("Rodadas incompletas")
            # Optional country/official metadata must not prevent publishing the games.
            try:events.prepare_roster(key)
            except Exception as exc:log.warning("%s roster: %s",key,exc)
            if key in events.CR_IDS:
                try:
                    official=events.official_ranking(key)
                    with connect() as c:c.execute("INSERT OR REPLACE INTO event_official VALUES(?,?)",(key,json.dumps(official,ensure_ascii=False)))
                except Exception as exc:log.warning("%s official: %s",key,exc)
            with connect() as c:
                events.publish(c,key,accepted,rejected,hashlib.sha256(data).hexdigest())
                playable=sum(bool(g["playable"]) for g in events.get_rows(c,key))
                if not playable:raise ValueError("No playable games")
            with connect() as c:
                c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                c.execute("PRAGMA journal_mode=DELETE")
                c.execute("VACUUM")
            tmp=dest.with_suffix(".tmp")
            with db_path().open("rb") as src,gzip.open(tmp,"wb",compresslevel=6) as dst:shutil.copyfileobj(src,dst)
            if tmp.stat().st_size>90_000_000:tmp.unlink();raise ValueError("Snapshot exceeds git file limit")
            tmp.replace(dest)
            manifest.write_text(json.dumps(dict(key=key,bundle_version=2,games=count,playable=playable,rejected=rejected,source=e["url"],source_sha256=hashlib.sha256(data).hexdigest(),sha256=hashlib.sha256(dest.read_bytes()).hexdigest()),indent=2)+"\n")
            print(key,count,"games",flush=True)
    finally:
        if old is None:os.environ.pop("CHESSBUILDER_DATA_DIR",None)
        else:os.environ["CHESSBUILDER_DATA_DIR"]=old

def refresh_cup_roster(key,root=ROOT):
    """Enrich an existing bundle without fetching or altering its moves."""
    e=events.entry(key)
    if e["kind"]!="cup":raise ValueError("Only cup metadata")
    dest=root/(key+".sqlite3.gz");manifest=root/(key+".json")
    if not dest.is_file() or not manifest.is_file():raise ValueError("Missing event bundle")
    meta=json.loads(manifest.read_text())
    if hashlib.sha256(dest.read_bytes()).hexdigest()!=meta["sha256"]:raise ValueError("Invalid event bundle")
    old=os.environ.get("CHESSBUILDER_DATA_DIR")
    try:
        with tempfile.TemporaryDirectory() as td:
            os.environ["CHESSBUILDER_DATA_DIR"]=td
            with gzip.open(dest,"rb") as src,db_path().open("wb") as out:shutil.copyfileobj(src,out)
            migrate()
            with connect() as c:
                events.initialize(c)
                before=events.summarize(e,events.get_rows(c,key))
                old_roster=c.execute("SELECT payload,source FROM event_rosters WHERE event_key=?",(key,)).fetchone()
            before_n=sum(bool(p.get("country")) for p in before["players"])
            rows=events.fetch_roster(e["year"])
            with connect() as c:
                c.execute("INSERT OR REPLACE INTO event_rosters VALUES(?,?,?)",(key,json.dumps(rows,ensure_ascii=False),events.roster_url(e["year"])))
                after=events.summarize(e,events.get_rows(c,key))
                after_n=sum(bool(p.get("country")) for p in after["players"])
                if after_n<before_n:
                    if old_roster:c.execute("INSERT OR REPLACE INTO event_rosters VALUES(?,?,?)",(key,old_roster[0],old_roster[1]))
                    else:c.execute("DELETE FROM event_rosters WHERE event_key=?",(key,))
                    after_n=before_n
                events.publish(c,key,meta["games"],meta["rejected"],meta["source_sha256"])
            meta["countries_identified"]=after_n
            meta["countries_total"]=len(before["players"])
            print(key,"federations",before_n,"->",after_n,"/",len(before["players"]),flush=True)
            if after_n>before_n or not old_roster:
                with connect() as c:
                    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    c.execute("PRAGMA journal_mode=DELETE")
                    c.execute("VACUUM")
                tmp=dest.with_suffix(".tmp")
                with db_path().open("rb") as src,gzip.open(tmp,"wb",compresslevel=6) as out:shutil.copyfileobj(src,out)
                if tmp.stat().st_size>90_000_000:tmp.unlink();raise ValueError("Snapshot exceeds git limit")
                tmp.replace(dest)
                meta["sha256"]=hashlib.sha256(dest.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(meta,indent=2)+"\n")
    finally:
        if old is None:os.environ.pop("CHESSBUILDER_DATA_DIR",None)
        else:os.environ["CHESSBUILDER_DATA_DIR"]=old

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--kind",choices=["world","candidates","cup","olympiad"])
    parser.add_argument("--year",type=int)
    parser.add_argument("--output",type=Path,default=ROOT)
    parser.add_argument("--refresh-cup-rosters",action="store_true")
    args=parser.parse_args()
    failures={}
    priority={'olympiad':0,'cup':1,'candidates':2,'world':3}
    for key,e in sorted(events.CATALOG.items(),key=lambda item:(priority[item[1]['kind']],-item[1]['year'],item[0])):
        if args.kind and args.kind!=e["kind"]:continue
        if args.year and args.year!=e["year"]:continue
        if args.refresh_cup_rosters and e["kind"]!="cup":continue
        try:
            if args.refresh_cup_rosters:refresh_cup_roster(key,args.output)
            else:build(key,args.output)
        except Exception as exc:failures[key]=str(exc);print(key,"FAILED",exc,flush=True)
    print(json.dumps(failures,ensure_ascii=False))
    if failures:raise SystemExit(1)
