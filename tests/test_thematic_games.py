from pathlib import Path

import chess
import pytest

from chessbuilder.db import connect, migrate
from chessbuilder.importer import parse, store
from chessbuilder.thematic_games import find_games, index_batch


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR", str(tmp_path))
    migrate()


def add(white, black, moves, *, fen=None, title="White"):
    headers = f'[White "{white}"]\n[Black "{black}"]\n'
    if title:
        headers += f'[{title}Title "GM"]\n'
    if fen:
        headers += f'[SetUp "1"]\n[FEN "{fen}"]\n'
    parsed, raw = next(parse(headers + f'\n{moves} *'))
    assert store(parsed, raw)
    with connect() as c:
        return c.execute("SELECT MAX(id) FROM games").fetchone()[0]


def test_exact_opening_prefix_scope_and_filters(database):
    game = add("Master", "Opponent", "1. e4 c6 2. d4 d5 3. e5 Bf5")
    add("Different", "Order", "1. d4 d5 2. e4 c6 3. e5 Bf5")
    add("Different", "Branch", "1. e4 c6 2. d4 d5 3. e5 c5")
    ordinary = add("Club", "Visitor", "1. e4 c6 2. d4 d5 3. e5 Bf5 4. Nf3", title=None)
    line = "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5"
    assert find_games("opening", "line", path=line)["indexing"]
    assert index_batch() == 4
    result = find_games("opening", "line", path=line)
    assert result["players"] == ["Master"] and result["total"] == 1
    assert result["games"][0]["id"] == game and result["games"][0]["ply"] == 6
    assert result["games"][0]["next_uci"] is None
    filtered = find_games("opening", "line", path=line, scope="all", color="black", player="Visitor")
    assert filtered["players"] == ["Opponent", "Visitor"]
    assert [g["id"] for g in filtered["games"]] == [ordinary]


def test_tactical_hit_and_persistence(database):
    # A queen pair keeps enough material for the middle game.
    fen = "3qk3/8/4n3/8/8/8/Q5PP/R5K1 w - - 0 20"
    gid = add("GM", "Opponent", "20. Re1 Kf7", fen=fen)
    assert index_batch() == 1
    result = find_games("middlegame", "pin")
    game = result["games"][0]
    assert game["id"] == gid and game["fen"] == fen and game["next_san"] == "Re1"
    assert game["squares"] == ["a1", "e6", "e8"]
    assert find_games("endgame", "pin")["total"] == 0
    assert index_batch() == 0
    # Reopening the connection never runs a new classification.
    assert find_games("middlegame", "pin") == result
    imported = add("New GM", "New opponent", "20. Re1 Kf7", fen=fen)
    assert find_games("middlegame", "pin")["indexing"]
    assert index_batch() == 1
    assert {g["id"] for g in find_games("middlegame", "pin")["games"]} == {gid, imported}


def test_historical_examples_are_identified_from_moves(database):
    pgn = Path(__file__).with_name("fixtures").joinpath("model_games.pgn").read_text()
    for game, raw in parse(pgn):
        assert store(game, raw, source="historical")
    index_batch()
    result = find_games("middlegame", "hanging_pawns", color="black", player="Anatoly Karpov")
    merano = next(g for g in result["games"] if g["year"] == "1981")
    assert merano["example"]["next_san"] == "d4"
    endgame = find_games("endgame", "bishop_knight_vs_knights", color="white", player="Viktor Korchnoi")
    b = chess.Board(endgame["games"][0]["fen"])
    assert len(b.pieces(chess.KNIGHT, chess.WHITE)) == 2
    assert len(b.pieces(chess.KNIGHT, chess.BLACK)) == len(b.pieces(chess.BISHOP, chess.BLACK)) == 1


def test_index_worker_resumes_and_ignores_indexed_records(database, monkeypatch):
    from threading import Event
    import chessbuilder.thematic_games as thematic

    fen = "3qk3/8/4n3/8/8/8/Q5PP/R5K1 w - - 0 20"
    first = add("First GM", "Opponent", "20. Re1 Kf7", fen=fen)
    assert index_batch() == 1
    second = add("Second GM", "Opponent", "20. Re1 Kf7", fen=fen)
    processed = []
    committed = Event()
    real_batch = thematic.index_batch
    real_index = thematic.index_game

    def record(c, gid):
        processed.append(gid)
        real_index(c, gid)

    def batch():
        count = real_batch()
        if count:
            committed.set()
        return count

    monkeypatch.setattr(thematic, "index_game", record)
    monkeypatch.setattr(thematic, "index_batch", batch)
    worker = thematic.StudyIndexer()
    worker.start()
    try:
        assert committed.wait(5)
    finally:
        worker.stop()
    result = find_games("middlegame", "pin")
    assert processed == [second] and result["pending"] == 0
    assert {g["id"] for g in result["games"]} == {first, second}
