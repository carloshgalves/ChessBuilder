"""Index playable turns from master games by material and pawn formation."""
import io
import json
import logging
import threading
import re
from functools import lru_cache

import chess
import chess.pgn
from fastapi import HTTPException

from chessbuilder.db import connect
from chessbuilder.importer import context_key
from chessbuilder.model_motifs import TACTICS, advance_with_motifs

STRATEGY = {"hanging_pawns", "isolated_queen_pawn", "bishop_pair", "passed_pawn"}
TOPICS = {
    "middlegame": STRATEGY | TACTICS.keys(),
    "endgame": {"pawns", "minor", "rooks", "queens", "bishop_knight_vs_knights", "passed_pawn"} | TACTICS.keys(),
}
BATCH_SIZE = 48
LOGGER = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def identities():
    from chessbuilder.champions import CHAMPIONS

    names = {slug: name for slug, name, _ in CHAMPIONS}
    names["Korchnoi"] = "Viktor Korchnoi"
    spellings = {
        "Fischer": ("r", "rj", "robert", "robert james"),
        "Karpov": ("ana",), "Kasparov": ("gary",),
        "Petrosian": ("tigran v",), "Spassky": ("boris v",),
        "Capablanca": ("jose raul", "jr"), "Smyslov": ("vassily", "vasili"),
        "Steinitz": ("william",), "Tal": ("mihail",),
    }
    aliases = {}
    for surname, name in names.items():
        last = surname.casefold()
        given = name.casefold().replace(last, "").strip()
        forms = {given, given[:1], given[:2]}
        forms.update(spellings.get(surname, ()))
        for first in forms:
            aliases[last + " " + first] = name
            aliases[first + " " + last] = name
    for first in ("v", "viktor", "victor"):
        aliases["kortschnoj " + first] = names["Korchnoi"]
        aliases["korchnoi " + first] = names["Korchnoi"]
    return names, aliases


def name_key(raw):
    return " ".join(re.sub(r"[,\.]", " ", raw.casefold()).split())


def qualified_players(game, memberships):
    from chessbuilder.champions import IDS, SOURCE
    from chessbuilder.events import CATALOG

    trusted = False
    own_collections = set()
    for edition, provenance in memberships:
        slug = edition.removeprefix("Champion:")
        if edition.startswith("Champion:") and slug in IDS and provenance == SOURCE + slug + ".zip":
            own_collections.add(slug)
            trusted = True
        elif edition in CATALOG and CATALOG[edition]["url"] == provenance:
            trusted = True

    # Parse actual header tags only, never GM-looking text in a comment.
    headers = chess.pgn.read_headers(io.StringIO(game["pgn"])) or {}
    names, aliases = identities()
    models = {}
    for side in ("white", "black"):
        raw = game[side].strip()
        if not raw or raw == "?":
            continue
        key = name_key(raw)
        canonical = aliases.get(key)
        for slug in own_collections:
            if key == slug.casefold():
                canonical = names[slug]
        if headers.get(side.title() + "Title", "").upper() == "GM" or (trusted and canonical):
            models[side == "white"] = canonical or raw
    return models


def position_phase(board):
    minor = (board.knights | board.bishops).bit_count()
    material = 3 * minor + 5 * board.rooks.bit_count() + 9 * board.queens.bit_count()
    if material <= 16 or (material == 18 and board.queens.bit_count() == 2):
        return "endgame"
    return "opening" if board.fullmove_number <= 12 and material >= 44 else "middlegame"


@lru_cache(maxsize=128)
def ahead_mask(square, side):
    file = chess.square_file(square)
    ranks = range(chess.square_rank(square) + 1, 8) if side else range(chess.square_rank(square))
    return sum(chess.BB_SQUARES[chess.square(f, r)]
               for r in ranks for f in range(max(0, file - 1), min(8, file + 2)))


def passed_pawns(board, side):
    enemy = board.pawns & board.occupied_co[not side]
    return [chess.square_name(sq) for sq in board.pieces(chess.PAWN, side)
            if not enemy & ahead_mask(sq, side)]


def theme_colors(board, phase):
    found = {}
    if phase == "endgame":
        minor = board.knights | board.bishops
        if board.queens:
            found["queens"] = board.turn
        elif board.rooks:
            found["rooks"] = board.turn
        elif minor:
            found["minor"] = board.turn
            if (board.bishops.bit_count() == 1 and board.knights.bit_count() == 3 and
                    (board.occupied_co[chess.WHITE] & minor).bit_count() == 2):
                found["bishop_knight_vs_knights"] = board.turn
        elif board.pawns:
            found["pawns"] = board.turn
    for owner in (not board.turn, board.turn):
        if phase == "middlegame":
            found.update(dict.fromkeys(strategic_structures(board, owner), owner))
        if passed_pawns(board, owner):
            found["passed_pawn"] = owner
    return found


def strategic_structures(board, side):
    own = board.occupied_co[side]
    opp = board.occupied_co[not side]
    found = []
    pawns = own & board.pawns
    d_pawn = pawns & chess.BB_FILE_D
    if d_pawn.bit_count() == 1:
        if not pawns & (chess.BB_FILE_C | chess.BB_FILE_E):
            found.append("isolated_queen_pawn")
        c_pawn = pawns & chess.BB_FILE_C
        if (c_pawn.bit_count() == 1 and c_pawn << 1 == d_pawn and
                d_pawn & (chess.BB_RANK_4 | chess.BB_RANK_5) and not pawns & (chess.BB_FILE_B | chess.BB_FILE_E)):
            found.append("hanging_pawns")
    bishops = own & board.bishops
    if bishops & chess.BB_LIGHT_SQUARES and bishops & chess.BB_DARK_SQUARES and (opp & board.bishops).bit_count() <= 1:
        found.append("bishop_pair")
    return found


def initialize(c):
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='study_pending'").fetchone():
        return
    c.execute("BEGIN IMMEDIATE")
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='study_pending'").fetchone():
        c.execute("""CREATE TABLE study_pending(
            game_id INTEGER PRIMARY KEY REFERENCES games(id) ON DELETE CASCADE)""")
        c.execute("""CREATE TABLE study_players(
            game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
            color TEXT NOT NULL, name TEXT NOT NULL, master INTEGER NOT NULL,
            PRIMARY KEY(game_id,color))""")
        c.execute("""CREATE TABLE study_hits(
            game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
            phase TEXT NOT NULL, topic TEXT NOT NULL, color TEXT NOT NULL, theme_color TEXT NOT NULL,
            ply INTEGER NOT NULL, end_ply INTEGER NOT NULL, squares TEXT NOT NULL,
            PRIMARY KEY(game_id,phase,topic,color))""")
        c.execute("CREATE INDEX study_by_theme ON study_hits(phase,topic,color,game_id)")
        c.execute("INSERT INTO study_pending SELECT id FROM games")
        for old in ("game", "player", "moves", "move_edit", "move_delete",
                    "corpus_add", "corpus_remove", "provenance"):
            c.execute(f"DROP TRIGGER IF EXISTS model_{old}")
        for name, event, key in (
            ("game", "INSERT ON games", "NEW.id"),
            ("player", "UPDATE OF white,black,initial_fen,pgn ON games", "NEW.id"),
            ("move_add", "INSERT ON moves", "NEW.game_id"),
            ("move_edit", "UPDATE OF uci,fen_after,position_id ON moves", "NEW.game_id"),
            ("move_delete", "DELETE ON moves", "OLD.game_id"),
            ("corpus_add", "INSERT ON historical_entries", "NEW.game_id"),
            ("corpus_remove", "DELETE ON historical_entries", "OLD.game_id"),
        ):
            c.execute(f"""CREATE TRIGGER study_{name} AFTER {event} BEGIN
                INSERT OR IGNORE INTO study_pending SELECT id FROM games WHERE id={key}; END""")
        c.execute("""CREATE TRIGGER study_provenance AFTER UPDATE OF edition,provenance ON historical_corpora BEGIN
            INSERT OR IGNORE INTO study_pending SELECT game_id FROM historical_entries WHERE corpus_id=NEW.id; END""")
    c.commit()


def color_name(side):
    return "white" if side else "black"


def index_game(c, gid):
    c.execute("DELETE FROM study_hits WHERE game_id=?", (gid,))
    c.execute("DELETE FROM study_players WHERE game_id=?", (gid,))
    game = c.execute("SELECT white,black,initial_fen,pgn FROM games WHERE id=?", (gid,)).fetchone()
    corpora = c.execute("""SELECT edition,provenance FROM historical_entries he
        JOIN historical_corpora hc ON hc.id=he.corpus_id WHERE game_id=?""", (gid,))
    models = qualified_players(game, corpora)
    aliases = identities()[1]
    for side in ("white", "black"):
        is_white = side == "white"
        raw = game[side]
        c.execute("INSERT INTO study_players VALUES (?,?,?,?)",
                  (gid, side, models.get(is_white, aliases.get(name_key(raw), raw)), int(is_white in models)))
    try:
        board = chess.Board(game["initial_fen"])
    except ValueError:
        return
    if not board.is_valid():
        return

    hits = {}
    for row in c.execute("SELECT ply,uci FROM moves WHERE game_id=? ORDER BY ply", (gid,)):
        try:
            move = chess.Move.from_uci(row["uci"])
        except ValueError:
            break
        if not move or not board.is_legal(move):
            break
        phase = position_phase(board)
        if phase == "opening" or board.is_insufficient_material() or board.halfmove_clock >= 150:
            board.push(move)
            continue
        side = color_name(board.turn)
        ply = row["ply"] - 1
        for topic, owner in theme_colors(board, phase).items():
            key = (phase, topic, side)
            hit = hits.get(key)
            owner_name = color_name(owner)
            if hit is None:
                squares = passed_pawns(board, owner) if topic == "passed_pawn" else []
                hits[key] = [owner_name, ply, ply, squares]
            elif hit[0] == owner_name and hit[2] == ply - 2:
                hit[2] = ply
        wanted = {topic for topic in TACTICS if (phase, topic, side) not in hits}
        for topic, squares in advance_with_motifs(board, move, wanted).items():
            hits[(phase, topic, side)] = [side, ply, ply, [chess.square_name(sq) for sq in squares]]
    c.executemany("INSERT INTO study_hits VALUES (?,?,?,?,?,?,?,?)", (
        (gid, phase, topic, side, owner, start, end, json.dumps(squares))
        for (phase, topic, side), (owner, start, end, squares) in hits.items()
    ))


def index_batch(batch_size=BATCH_SIZE):
    with connect() as c:
        initialize(c)
        if not c.execute("SELECT 1 FROM study_pending LIMIT 1").fetchone():
            return 0
        c.execute("BEGIN IMMEDIATE")
        ids = [r[0] for r in c.execute("SELECT game_id FROM study_pending ORDER BY game_id DESC LIMIT ?", (batch_size,))]
        for gid in ids:
            index_game(c, gid)
            c.execute("DELETE FROM study_pending WHERE game_id=?", (gid,))
        return len(ids)


class StudyIndexer:
    def __init__(self):
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.run, name="study-index", daemon=True)

    def start(self):
        with connect() as c:
            initialize(c)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=5)

    def run(self):
        while not self.stop_event.is_set():
            try:
                delay = 0.03 if index_batch() else 2
            except Exception:
                LOGGER.exception("Falha ao indexar partidas para estudo")
                delay = 5
            self.stop_event.wait(delay)


def line_key(path):
    moves = path.split()
    if not moves or len(moves) > 512:
        raise HTTPException(422, "Selecione uma sequência de abertura")
    board = chess.Board()
    try:
        for move in moves:
            if not board.push_uci(move):
                raise ValueError("Lance nulo")
    except ValueError:
        raise HTTPException(422, "Sequência de abertura inválida") from None
    return board, len(moves)


def find_games(phase, topic, *, scope="masters", color="", player="", path="", limit=20, offset=0, exercise=False):
    from chessbuilder.model_plans import historical_example

    if scope not in ("masters", "all") or color not in ("", "white", "black"):
        raise HTTPException(422, "Acervo ou cor inválidos")
    args = []
    if phase == "opening" and topic == "line":
        board, ply = line_key(path)
        fen = " ".join(board.fen().split()[:4])
        reference = """SELECT m.game_id, p.color, p.name, p.master, p.color AS theme_color,
                        m.ply, m.ply AS end_ply, '[]' AS squares
            FROM moves m JOIN positions pos ON pos.id=m.position_id
            JOIN study_players p ON p.game_id=m.game_id
            WHERE m.fen_after>=? AND m.fen_after<? AND m.ply=?
              AND pos.history_key=? AND m.uci=?"""
        # A position_id records the history before its move. Match the actual
        # prefix before the selected move and require its exact post-move FEN.
        last = board.pop().uci()
        args.extend((fen + " ", fen + "!", ply, context_key(board), last))
        preferred = color_name(not board.turn)
    elif topic in TOPICS.get(phase, ()) or (exercise and phase == "endgame" and topic == "any"):
        anchor = "CASE WHEN h.ply=0 THEN 2 ELSE h.ply END" if exercise else "h.ply"
        reference = f"""SELECT h.game_id,h.color,p.name,p.master,h.theme_color,{anchor} AS ply,h.end_ply,h.squares
            FROM study_hits h JOIN study_players p ON p.game_id=h.game_id AND p.color=h.color
            WHERE h.phase=?"""
        args.append(phase)
        if topic == "any":
            reference += " AND h.topic IN ('pawns','minor','rooks','queens')"
        else:
            reference += " AND h.topic=?"
            args.append(topic)
        if exercise:
            # The exercise API expects a position after a recorded move.
            reference += " AND (h.ply>0 OR h.end_ply>=2)"
        preferred = "white"
    else:
        raise HTTPException(422, "Tema ou fase inválidos")

    prefix = """WITH hits AS (""" + reference + """), choices AS (
        SELECT * FROM hits WHERE NOT EXISTS(SELECT 1 FROM study_pending WHERE game_id=hits.game_id)"""
    if scope == "masters":
        prefix += " AND master=1"
    if color:
        prefix += " AND color=?"
        args.append(color)
    prefix += ") "
    with connect() as c:
        c.execute("BEGIN")
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='study_pending'").fetchone():
            return {"games": [], "players": [], "total": 0, "indexing": True, "pending": None}
        pending = c.execute("SELECT COUNT(*) FROM study_pending").fetchone()[0]
        players = [r[0] for r in c.execute(prefix + "SELECT DISTINCT name FROM choices ORDER BY name COLLATE NOCASE", args)]
        where = " WHERE name=?" if player else ""
        if player:
            args.append(player)
        total = c.execute(prefix + "SELECT COUNT(DISTINCT game_id) FROM choices" + where, args).fetchone()[0]
        sql = prefix + """, ranked AS (
            SELECT *, ROW_NUMBER() OVER(PARTITION BY game_id ORDER BY ply,color<>?) AS n FROM choices""" + where + """)
            SELECT g.id,g.white,g.black,g.result,g.played_at,g.opening,g.eco,g.pgn,r.ply,r.end_ply,r.squares,
                   r.name AS model_player,r.color AS model_color,r.theme_color,r.master,
                   COALESCE(prev.fen_after,g.initial_fen) AS fen,nxt.uci AS next_uci,nxt.san AS next_san
            FROM ranked r JOIN games g ON g.id=r.game_id
            LEFT JOIN moves prev ON prev.game_id=r.game_id AND prev.ply=r.ply
            LEFT JOIN moves nxt ON nxt.game_id=r.game_id AND nxt.ply=r.ply+1
            WHERE r.n=1 ORDER BY g.played_at DESC,g.id DESC LIMIT ? OFFSET ?"""
        bound = (*args[:-1], preferred, args[-1]) if player else (*args, preferred)
        games = [dict(r) for r in c.execute(sql, (*bound, limit, offset))]
        for game in games:
            headers = chess.pgn.read_headers(io.StringIO(game.pop("pgn"))) or {}
            date = game["played_at"] or headers.get("Date", "")
            game["year"] = date[:4] if date[:4].isdigit() else None
            game["site"] = headers.get("Site") if headers.get("Site") not in ("?", "-") else None
            for side in ("white", "black"):
                raw = game[side]
                game[side] = identities()[1].get(name_key(raw), raw)
            game["squares"] = json.loads(game["squares"])
            game["playable"] = not chess.Board(game["fen"]).is_game_over(claim_draw=True)
            game["example"] = historical_example(c, game, topic)
            del game["end_ply"]
    return {"games": games, "players": players, "total": total, "indexing": bool(pending), "pending": pending}
