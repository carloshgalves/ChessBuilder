import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL);
INSERT OR IGNORE INTO profiles VALUES(1,'Meu perfil');
CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY, source TEXT NOT NULL, username TEXT NOT NULL COLLATE NOCASE, cursor TEXT, UNIQUE(source,username));
CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY, source TEXT NOT NULL, external_id TEXT NOT NULL, account_id INTEGER REFERENCES accounts(id), played_at TEXT, speed TEXT, white TEXT NOT NULL, black TEXT NOT NULL, white_rating INTEGER, black_rating INTEGER, result TEXT NOT NULL, player_color TEXT CHECK(player_color IN ('white','black')), opening TEXT, eco TEXT, termination TEXT, initial_fen TEXT NOT NULL, pgn TEXT NOT NULL, time_control TEXT, UNIQUE(source,external_id));
CREATE TABLE IF NOT EXISTS positions(id INTEGER PRIMARY KEY, fen TEXT NOT NULL, history_key TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS moves(game_id INTEGER REFERENCES games(id) ON DELETE CASCADE, ply INTEGER NOT NULL, position_id INTEGER REFERENCES positions(id), san TEXT NOT NULL, uci TEXT NOT NULL, fen_after TEXT NOT NULL, clock REAL, PRIMARY KEY(game_id,ply));
CREATE TABLE IF NOT EXISTS evaluations(cache_key TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, game_id INTEGER NOT NULL REFERENCES games(id), settings TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('queued','running','paused','done','failed','cancelled')), next_ply INTEGER NOT NULL DEFAULT 1, error TEXT, priority INTEGER NOT NULL DEFAULT 0, UNIQUE(game_id,settings));
CREATE TABLE IF NOT EXISTS move_analysis(job_id INTEGER REFERENCES jobs(id) ON DELETE CASCADE, ply INTEGER, payload TEXT NOT NULL, PRIMARY KEY(job_id,ply));
CREATE TABLE IF NOT EXISTS findings(id INTEGER PRIMARY KEY, game_id INTEGER REFERENCES games(id), ply INTEGER, theme TEXT, confidence REAL, evidence TEXT);
CREATE TABLE IF NOT EXISTS exercises(id INTEGER PRIMARY KEY, position_id INTEGER REFERENCES positions(id), source_game INTEGER REFERENCES games(id), solution TEXT NOT NULL, theme TEXT);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, exercise_id INTEGER REFERENCES exercises(id), played_at TEXT NOT NULL, answer TEXT, correct INTEGER, elapsed_ms INTEGER);
CREATE TABLE IF NOT EXISTS repertoires(id INTEGER PRIMARY KEY, name TEXT NOT NULL, color TEXT NOT NULL, pgn TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS games_date ON games(played_at);
CREATE INDEX IF NOT EXISTS games_account ON games(account_id);
"""
def db_path():
    root = Path(os.environ.get("CHESSBUILDER_DATA_DIR", Path.home()/".local/share/chessbuilder"))
    root.mkdir(parents=True, exist_ok=True)
    return root/"chessbuilder.sqlite3"

@contextmanager
def connect(path=None):
    conn = sqlite3.connect(path or db_path(), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()

def migrate(path=None):
    with connect(path) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > 16:
            raise RuntimeError("Database schema is newer than this application")
        if version == 0:
            conn.executescript("BEGIN IMMEDIATE;"+SCHEMA+"PRAGMA user_version=1; COMMIT;")
        if version < 2:
            conn.executescript("BEGIN IMMEDIATE;"+TRAINING_SCHEMA+"PRAGMA user_version=2; COMMIT;")
        if version < 3:
            conn.executescript("BEGIN IMMEDIATE;"+COACH_SCHEMA+"PRAGMA user_version=3; COMMIT;")
        if version < 4:
            conn.executescript("BEGIN IMMEDIATE;"+REPETITION_SCHEMA+"PRAGMA user_version=4; COMMIT;")
        if version < 5:
            conn.executescript("BEGIN IMMEDIATE;"+HISTORICAL_SCHEMA+"PRAGMA user_version=5; COMMIT;")
        if version < 6:
            conn.executescript("BEGIN IMMEDIATE;"+BOOK_SCHEMA+"PRAGMA user_version=6; COMMIT;")
        if version < 7:
            conn.executescript("BEGIN IMMEDIATE;"+BOT_SCHEMA+"PRAGMA user_version=7; COMMIT;")
        if version < 8:
            conn.executescript("BEGIN IMMEDIATE;"+TOURNAMENT_SCHEMA+"PRAGMA user_version=8; COMMIT;")
        if version < 9:
            conn.executescript("BEGIN IMMEDIATE;"+ASSISTANT_SCHEMA+"PRAGMA user_version=9; COMMIT;")
        if version < 10:
            conn.executescript("BEGIN IMMEDIATE;"+ACCOUNT_SCHEMA+"PRAGMA user_version=10; COMMIT;")

        if version < 11:
            conn.executescript("BEGIN IMMEDIATE;"+HISTORY_SETUP_SCHEMA+"PRAGMA user_version=11; COMMIT;")

        if version < 12:
            conn.executescript("BEGIN IMMEDIATE;"+BIBLIOGRAPHY_SCHEMA+"PRAGMA user_version=12; COMMIT;")
        if version < 13:
            conn.executescript("""BEGIN IMMEDIATE;
                CREATE TABLE training_goals(id INTEGER PRIMARY KEY, name TEXT NOT NULL, system TEXT NOT NULL,
                  category TEXT NOT NULL, target INTEGER NOT NULL, baseline INTEGER, current INTEGER,
                  deadline TEXT, tournament_id INTEGER REFERENCES tournaments(id), created_at TEXT NOT NULL);
                PRAGMA user_version=13; COMMIT;""")
        if version < 14:
            conn.executescript("""BEGIN IMMEDIATE;
                CREATE TABLE training_clocks(
                  attempt_id INTEGER PRIMARY KEY REFERENCES training_attempts(id) ON DELETE CASCADE,
                  minutes INTEGER NOT NULL, deadline TEXT NOT NULL, expired INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS book_batches(
                  id INTEGER PRIMARY KEY, material_id INTEGER NOT NULL REFERENCES book_materials(id),
                  name TEXT NOT NULL, candidate_id INTEGER REFERENCES book_candidates(id),
                  first_page INTEGER NOT NULL, last_page INTEGER NOT NULL, next_page INTEGER NOT NULL,
                  item_ids TEXT NOT NULL DEFAULT '[]', errors TEXT NOT NULL DEFAULT '[]',
                  status TEXT NOT NULL DEFAULT 'pending', collection_id INTEGER REFERENCES wood_collections(id),
                  created_at TEXT NOT NULL);
                PRAGMA user_version=14; COMMIT;""")
        if version < 15:
            conn.executescript("""BEGIN IMMEDIATE;
                ALTER TABLE training_goals ADD COLUMN account_id INTEGER REFERENCES accounts(id) ON DELETE SET NULL;
                CREATE TABLE account_ratings(
                  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                  category TEXT NOT NULL, rating INTEGER NOT NULL, observed_at INTEGER NOT NULL,
                  PRIMARY KEY(account_id,category));
                PRAGMA user_version=15; COMMIT;""")
        if version < 16:
            from chessbuilder.game_dates import game_date
            import io
            import chess.pgn
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("ALTER TABLE games ADD COLUMN date_uncertain INTEGER NOT NULL DEFAULT 0")
            # Prior importers supplied midnight when the source had no time.
            # Keep both the stored value and PGN intact, including real UTC midnight.
            for row in conn.execute("""SELECT id,played_at,pgn FROM games
                    WHERE source!='historical' AND substr(played_at,12,8)='00:00:00'"""):
                headers = chess.pgn.read_headers(io.StringIO(row["pgn"])) or {}
                if game_date(headers) != row["played_at"]:
                    conn.execute("UPDATE games SET date_uncertain=1 WHERE id=?", (row["id"],))
            conn.execute("PRAGMA user_version=16")
        conn.execute("CREATE TABLE IF NOT EXISTS coach_preferences(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS training_quarantine(item_id INTEGER PRIMARY KEY REFERENCES training_items(id),reason TEXT NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS training_mistakes(id INTEGER PRIMARY KEY,attempt_id INTEGER NOT NULL REFERENCES training_attempts(id),ply INTEGER NOT NULL,uci TEXT NOT NULL,san TEXT NOT NULL)")
        conn.execute("""CREATE TABLE IF NOT EXISTS training_book_solutions(
            attempt_id INTEGER PRIMARY KEY REFERENCES training_attempts(id) ON DELETE CASCADE,
            payload TEXT NOT NULL)""")
        conn.execute("CREATE TABLE IF NOT EXISTS dashboard_revision(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL)")
        conn.execute("INSERT OR IGNORE INTO dashboard_revision VALUES(1,0)")
        for table in ("games","moves","game_accounts","accounts","move_analysis","jobs","account_ratings","training_goals"):
            for operation in ("INSERT","UPDATE","DELETE"):
                changed = " WHEN OLD.rating IS NOT NEW.rating" if table == "account_ratings" and operation == "UPDATE" else ""
                conn.execute(f"CREATE TRIGGER IF NOT EXISTS dashboard_rev_{table}_{operation.lower()} AFTER {operation} ON {table}{changed} BEGIN UPDATE dashboard_revision SET revision=revision+1 WHERE id=1; END")
        conn.execute("CREATE INDEX IF NOT EXISTS moves_fen_lookup ON moves(fen_after,game_id,ply)")
        conn.execute("CREATE INDEX IF NOT EXISTS games_initial_fen_lookup ON games(initial_fen,id)")

HISTORY_SETUP_SCHEMA = """
CREATE TABLE IF NOT EXISTS historical_setup(
 collection TEXT PRIMARY KEY, status TEXT NOT NULL, processed INTEGER NOT NULL DEFAULT 0,
 rejected INTEGER NOT NULL DEFAULT 0, error TEXT);
CREATE INDEX IF NOT EXISTS historical_entries_game ON historical_entries(game_id);
"""

TRAINING_SCHEMA = """
CREATE TABLE IF NOT EXISTS training_items(
 id INTEGER PRIMARY KEY, item_key TEXT NOT NULL UNIQUE, source TEXT NOT NULL,
 game_id INTEGER REFERENCES games(id), ply INTEGER, job_id INTEGER REFERENCES jobs(id),
 initial_fen TEXT NOT NULL, history TEXT NOT NULL, fen TEXT NOT NULL,
 kind TEXT NOT NULL, themes TEXT NOT NULL, phase TEXT NOT NULL,
 solution TEXT NOT NULL, evidence TEXT NOT NULL, difficulty INTEGER, created_at TEXT NOT NULL,
 active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS training_attempts(
 id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES training_items(id),
 started_at TEXT NOT NULL, finished_at TEXT, answers TEXT NOT NULL DEFAULT '[]',
 hints INTEGER NOT NULL DEFAULT 0, correct INTEGER, elapsed_ms INTEGER,
 status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','passed','failed','abandoned')));
CREATE INDEX IF NOT EXISTS training_items_game ON training_items(game_id,ply);
CREATE INDEX IF NOT EXISTS training_attempts_item ON training_attempts(item_id,finished_at);
"""

COACH_SCHEMA = """
CREATE TABLE IF NOT EXISTS coach_sessions(
 id INTEGER PRIMARY KEY, day TEXT NOT NULL, minutes INTEGER NOT NULL,
 speed TEXT, goal TEXT NOT NULL, plan TEXT NOT NULL, created_at TEXT NOT NULL,
 completed_at TEXT, UNIQUE(day,minutes,speed,goal));
CREATE TABLE IF NOT EXISTS coach_session_items(
 session_id INTEGER NOT NULL REFERENCES coach_sessions(id) ON DELETE CASCADE,
 item_id INTEGER NOT NULL REFERENCES training_items(id),
 ordinal INTEGER NOT NULL, minutes INTEGER NOT NULL,
 attempt_id INTEGER UNIQUE REFERENCES training_attempts(id),
 PRIMARY KEY(session_id,item_id), UNIQUE(session_id,ordinal));
"""

REPETITION_SCHEMA = """
CREATE TABLE IF NOT EXISTS review_schedule(
 item_id INTEGER PRIMARY KEY REFERENCES training_items(id), version TEXT NOT NULL,
 due_at TEXT NOT NULL, interval_days REAL NOT NULL, difficulty REAL NOT NULL,
 repetitions INTEGER NOT NULL, last_attempt_id INTEGER NOT NULL REFERENCES training_attempts(id));
CREATE TABLE IF NOT EXISTS review_events(
 attempt_id INTEGER PRIMARY KEY REFERENCES training_attempts(id), item_id INTEGER NOT NULL REFERENCES training_items(id));
CREATE TABLE IF NOT EXISTS wood_collections(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL, order_mode TEXT NOT NULL,
 item_ids TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wood_cycles(
 id INTEGER PRIMARY KEY, collection_id INTEGER NOT NULL REFERENCES wood_collections(id),
 number INTEGER NOT NULL, target_minutes INTEGER NOT NULL, started_at TEXT NOT NULL, completed_at TEXT,
 UNIQUE(collection_id,number));
CREATE TABLE IF NOT EXISTS wood_cycle_items(
 cycle_id INTEGER NOT NULL REFERENCES wood_cycles(id), ordinal INTEGER NOT NULL,
 item_id INTEGER NOT NULL REFERENCES training_items(id), attempt_id INTEGER UNIQUE REFERENCES training_attempts(id),
 PRIMARY KEY(cycle_id,ordinal), UNIQUE(cycle_id,item_id));
CREATE INDEX IF NOT EXISTS review_due ON review_schedule(due_at);
"""

HISTORICAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS historical_corpora(id INTEGER PRIMARY KEY, edition TEXT NOT NULL, provenance TEXT NOT NULL, expected_games INTEGER, UNIQUE(edition,provenance));
CREATE TABLE IF NOT EXISTS historical_entries(corpus_id INTEGER NOT NULL REFERENCES historical_corpora(id), game_id INTEGER NOT NULL REFERENCES games(id), event TEXT, round TEXT, PRIMARY KEY(corpus_id,game_id));
"""

BOOK_SCHEMA = """
CREATE TABLE IF NOT EXISTS book_materials(id INTEGER PRIMARY KEY,title TEXT NOT NULL,provenance TEXT NOT NULL,format TEXT NOT NULL,digest TEXT NOT NULL UNIQUE,pages INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS book_candidates(id INTEGER PRIMARY KEY,material_id INTEGER NOT NULL REFERENCES book_materials(id),label TEXT NOT NULL,page INTEGER,solution_page INTEGER,fen TEXT,author_lines TEXT NOT NULL DEFAULT '[]',engine_lines TEXT NOT NULL DEFAULT '[]',note TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'draft',item_id INTEGER REFERENCES training_items(id),UNIQUE(material_id,label));
CREATE TABLE IF NOT EXISTS book_pages(material_id INTEGER NOT NULL REFERENCES book_materials(id),page INTEGER NOT NULL,text TEXT NOT NULL,PRIMARY KEY(material_id,page));
"""

BOT_SCHEMA = """
CREATE TABLE IF NOT EXISTS bot_games(id INTEGER PRIMARY KEY,settings TEXT NOT NULL,initial_fen TEXT NOT NULL,moves TEXT NOT NULL DEFAULT '[]',clocks TEXT NOT NULL,started_at TEXT NOT NULL,turn_started TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'running',result TEXT NOT NULL DEFAULT '*',reason TEXT,revision INTEGER NOT NULL DEFAULT 0,linked_game_id INTEGER REFERENCES games(id));
CREATE TABLE IF NOT EXISTS bot_calibration(id INTEGER PRIMARY KEY,created_at TEXT NOT NULL,config TEXT NOT NULL,result TEXT NOT NULL);
"""

TOURNAMENT_SCHEMA = """
CREATE TABLE IF NOT EXISTS tournaments(id INTEGER PRIMARY KEY,name TEXT NOT NULL,start_date TEXT NOT NULL,end_date TEXT NOT NULL,minutes INTEGER NOT NULL,increment INTEGER NOT NULL,rounds INTEGER NOT NULL,goal TEXT NOT NULL,player TEXT NOT NULL,initial_rating INTEGER,final_rating INTEGER,notes TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS tournament_rounds(tournament_id INTEGER NOT NULL REFERENCES tournaments(id),round INTEGER NOT NULL,opponent TEXT NOT NULL,color TEXT,result TEXT NOT NULL,opponent_rating INTEGER,notes TEXT NOT NULL,game_id INTEGER REFERENCES games(id),PRIMARY KEY(tournament_id,round));
CREATE TABLE IF NOT EXISTS tournament_simulations(tournament_id INTEGER NOT NULL REFERENCES tournaments(id),bot_game_id INTEGER NOT NULL UNIQUE REFERENCES bot_games(id),PRIMARY KEY(tournament_id,bot_game_id));
"""

ASSISTANT_SCHEMA = """
CREATE TABLE IF NOT EXISTS explanation_cache(cache_key TEXT PRIMARY KEY,payload TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS explanation_usage(day TEXT PRIMARY KEY,calls INTEGER NOT NULL);
"""

ACCOUNT_SCHEMA = """
CREATE TABLE IF NOT EXISTS game_accounts(
 game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
 account_id INTEGER NOT NULL REFERENCES accounts(id),
 player_color TEXT CHECK(player_color IN ('white','black')),
 PRIMARY KEY(game_id,account_id));
CREATE INDEX IF NOT EXISTS game_accounts_account ON game_accounts(account_id,game_id);
INSERT OR IGNORE INTO game_accounts(game_id,account_id,player_color)
 SELECT id,account_id,player_color FROM games WHERE account_id IS NOT NULL;
INSERT OR IGNORE INTO game_accounts(game_id,account_id,player_color)
 SELECT g.id,a.id,CASE WHEN a.username=g.white COLLATE NOCASE THEN 'white' ELSE 'black' END
 FROM games g JOIN accounts a ON a.source=g.source AND (a.username=g.white COLLATE NOCASE OR a.username=g.black COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS jobs_status_priority ON jobs(status,priority,game_id);
"""

BIBLIOGRAPHY_SCHEMA = """
CREATE TABLE IF NOT EXISTS book_fragments(
 id INTEGER PRIMARY KEY,
 material_id INTEGER NOT NULL REFERENCES book_materials(id),
 source_key TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('comment','exercise','solution')),
 page_start INTEGER, page_end INTEGER, printed_page TEXT,
 chapter TEXT NOT NULL DEFAULT '', exercise_label TEXT,
 source_method TEXT NOT NULL CHECK(source_method IN ('manual','digital','ocr','pgn')),
 raw_text TEXT NOT NULL, corrected_text TEXT,
 raw_metadata TEXT NOT NULL DEFAULT '{}',
 status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved')),
 fen TEXT, position_key TEXT, game_id INTEGER REFERENCES games(id),
 path_uci TEXT, relation TEXT CHECK(relation IN ('before','after','position')),
 focus_uci TEXT, nags TEXT NOT NULL DEFAULT '[]',
 exercise_id INTEGER REFERENCES book_fragments(id),
 author_lines TEXT NOT NULL DEFAULT '[]',
 revision INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 UNIQUE(material_id,source_key),
 CHECK(page_start IS NULL OR page_start>=1),
 CHECK(page_end IS NULL OR (page_start IS NOT NULL AND page_end>=page_start)),
 CHECK(kind!='solution' OR exercise_label IS NOT NULL),
 CHECK(kind!='exercise' OR exercise_label IS NOT NULL),
 CHECK(kind='solution' OR exercise_id IS NULL),
 CHECK(status!='approved' OR fen IS NOT NULL),
 CHECK(status!='approved' OR kind!='solution' OR exercise_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS book_fragments_material ON book_fragments(material_id,kind,status,id);
CREATE INDEX IF NOT EXISTS book_fragments_position ON book_fragments(position_key,status);
CREATE INDEX IF NOT EXISTS book_fragments_exercise ON book_fragments(material_id,chapter,exercise_label,kind);
CREATE INDEX IF NOT EXISTS book_fragments_game ON book_fragments(game_id,status);
CREATE INDEX IF NOT EXISTS book_fragments_solution ON book_fragments(exercise_id,status);
CREATE UNIQUE INDEX IF NOT EXISTS book_fragments_approved_exercise ON book_fragments(material_id,chapter,exercise_label) WHERE kind='exercise' AND status='approved';
"""
