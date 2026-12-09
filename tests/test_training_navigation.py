import chess
import pytest
from fastapi import HTTPException
from chessbuilder import training
from chessbuilder.db import connect, migrate
from chessbuilder.importer import parse, store


@pytest.fixture
def exercise(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path))
    migrate()
    game, pgn = next(parse('[Event "Training Open"]\n[Date "1999.??.??"]\n[White "Alice"]\n[Black "Bob"]\n[Result "*"]\n\n1. e4 e5 2. Nf3 Nc6 *'))
    store(game, pgn)
    board = chess.Board()
    board.push_uci('e2e4')
    board.push_uci('e7e5')
    with connect() as c:
        training.insert_item(c, 'personal', 1, 3, None, board, 'calculation', [], [['g1f3', 'b8c6', 'f1b5']], {'mode': 'line'}, None)
    return training.start_attempt(1)


def test_timeline_contains_only_history_and_played_answers(exercise):
    a = exercise
    assert [m['san'] for m in a['history']] == ['e4', 'e5']
    assert len(a['positions']) == 3
    assert a['positions'][-1] == a['fen']
    assert 'solutions' not in a and 'solution_positions' not in a
    a = training.answer(a['id'], training.Answer(uci='g1f3', expected_ply=0))
    assert len(a['positions']) == 5
    assert a['positions'][-1] == a['fen']
    assert a['origin']['year'] == '1999'
    assert a['origin']['event'] == 'Training Open'
    # Reviewing positions must not change persisted progress.
    assert training.start_attempt(1)['answers'] == ['g1f3', 'b8c6']


def test_evaluation_requires_finished_attempt_and_valid_position(exercise, monkeypatch):
    with pytest.raises(HTTPException) as exc:
        training.evaluate_attempt(exercise['id'], training.AttemptEvaluation(step=0))
    assert exc.value.status_code == 409
    training.reveal(exercise['id'])
    seen = []
    def evaluate_board(board, level='quick', multipv=1):
        seen.append(board.fen())
        return {'fen': board.fen(), 'turn': 'white', 'candidates': [{'cp': 32, 'mate': None, 'pv': ['e2e4']}]}
    monkeypatch.setattr('chessbuilder.explore.evaluate_board', evaluate_board)
    training.evaluate_attempt(exercise['id'], training.AttemptEvaluation(step=1))
    board = chess.Board(); board.push_uci('e2e4')
    assert seen == [board.fen()]
    training.evaluate_attempt(exercise['id'], training.AttemptEvaluation(step=5, line=0))
    with pytest.raises(HTTPException) as exc:
        training.evaluate_attempt(exercise['id'], training.AttemptEvaluation(step=6, line=0))
    assert exc.value.status_code == 422


@pytest.mark.parametrize('source', ['opening', 'historical_study', 'endgame'])
def test_fen_only_game_exercises_recover_all_previous_moves(exercise, source):
    with connect() as c:
        board = chess.Board(exercise['fen'])
        training.insert_item(c, source, 1, 2, None, board, 'best_move', [], [['g1f3']], {'goal': 'win', 'theory': ''}, None, source)
    a = training.start_attempt(2)
    assert [m['san'] for m in a['history']] == ['e4', 'e5']
    assert a['positions'][0] == chess.STARTING_FEN
    assert a['positions'][-1] == a['fen']
    assert a['answers'] == []


def test_game_review_exposes_event_and_partial_date_year(exercise):
    from chessbuilder.review import detail
    game = detail(1)['game']
    assert game['year'] == '1999'
    assert game['event'] == 'Training Open'
    assert 'pgn' not in game
