"""Retrieval must explain a relevant mistake, not just a visually close board."""
import sqlite3

import chess
import pytest

from chessbuilder.coach_matching import prepare_matches


@pytest.fixture
def database():
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.executescript('CREATE TABLE games(id INTEGER PRIMARY KEY, initial_fen TEXT); '
                    'CREATE TABLE moves(game_id INTEGER, ply INTEGER, fen_after TEXT);')
    yield c
    c.close()


def observation(game_id=1, ply=1, **updates):
    return dict(game_id=game_id, ply=ply, phase='middlegame', loss=20,
                findings=[{'theme': 'fork', 'kind': 'missed', 'confidence': 'line_witness'}],
                **updates)


def test_shared_theme_and_phase_are_required(database):
    database.execute('INSERT INTO games VALUES(1,?)', (chess.STARTING_FEN,))
    match = prepare_matches(database, [observation()])
    candidate = {'fen': chess.STARTING_FEN, 'phase': 'middlegame'}
    assert match(candidate, ['pin']) is None
    assert match({**candidate, 'phase': 'endgame'}, ['fork']) is None
    result = match(candidate, ['fork'])
    assert result['score'] == 1
    assert (result['game_id'], result['ply']) == (1, 1)
    assert result['themes'] == ['fork']
    assert result['factors']


def test_relative_position_matches_opposite_color(database):
    board = chess.Board('6k1/5ppp/8/2n5/3P4/2N5/5PPP/6K1 w - - 0 20')
    database.execute('INSERT INTO games VALUES(1,?)', (board.fen(),))
    match = prepare_matches(database, [observation()])
    mirrored = {'fen': board.mirror().fen(), 'phase': 'middlegame'}
    assert match(mirrored, ['fork'])['score'] == 1
    unrelated = {'fen': chess.STARTING_FEN, 'phase': 'middlegame'}
    assert match(unrelated, ['fork'])['score'] < 1


def test_retrieves_position_before_error_and_ignores_successes(database):
    before = chess.Board()
    before.push_san('e4')
    database.execute('INSERT INTO games VALUES(1,?)', (chess.STARTING_FEN,))
    database.execute('INSERT INTO moves VALUES(1,1,?)', (before.fen(),))
    rows = [observation(ply=2), {'game_id': 1, 'ply': 1, 'phase': 'middlegame', 'loss': 0,
                              'findings': [{'theme': 'pin', 'kind': 'exploited'}]}]
    match = prepare_matches(database, rows)
    result = match({'fen': before.fen(), 'phase': 'middlegame'}, ['fork'])
    assert result['score'] == 1 and result['ply'] == 2
    assert match({'fen': chess.STARTING_FEN, 'phase': 'middlegame'}, ['pin']) is None


def test_unwitnessed_hypotheses_and_missing_positions_do_not_match(database):
    database.execute('INSERT INTO games VALUES(1,?)', (chess.STARTING_FEN,))
    rows = [{'game_id': 1, 'ply': 1, 'phase': 'middlegame', 'loss': 20,
             'findings': [{'theme': 'fork', 'kind': 'candidate', 'confidence': 'structural'}]},
            observation(game_id=99)]
    assert prepare_matches(database, rows)({'fen': chess.STARTING_FEN, 'phase': 'middlegame'}, ['fork']) is None


def test_bad_fen_does_not_break_other_retrieval(database):
    database.execute('INSERT INTO games VALUES(1,?)', (chess.STARTING_FEN,))
    match = prepare_matches(database, [observation()])
    assert match({'fen': 'invalid', 'phase': 'middlegame'}, ['fork']) is None
    assert match({'fen': chess.STARTING_FEN, 'phase': 'middlegame'}, ['fork'])
