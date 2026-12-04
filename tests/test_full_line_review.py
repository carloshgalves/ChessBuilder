import json
from chessbuilder.db import migrate, connect
from chessbuilder.repertoire import create, prepare, Prepare, Repertoire
from chessbuilder.repetition import due
from chessbuilder.training import start_attempt, answer, Answer


def test_review_replaces_legacy_recall_with_full_line_and_allows_retry(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path))
    migrate()
    rid = create(Repertoire(name='Teste', color='white', pgn='1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 *'))['id']
    old = prepare(rid, Prepare(mode='recall'))['item_ids']
    reviews = due(source='opening', limit=100)
    assert len(reviews) == 1 and reviews[0]['id'] not in old
    item = reviews[0]['id']
    with connect() as c:
        solution = json.loads(c.execute('SELECT solution FROM training_items WHERE id=?', (item,)).fetchone()[0])[0]
    assert len(solution) == 11
    attempt = start_attempt(item)
    wrong = answer(attempt['id'], Answer(uci='d2d4', expected_ply=0, retry=True))
    assert wrong['status'] == 'active' and wrong['fen'] == attempt['fen']
    for ply in range(0, len(solution), 2):
        attempt = answer(attempt['id'], Answer(uci=solution[ply], expected_ply=ply, retry=True))
    assert attempt['status'] == 'passed' and attempt['correct'] == 0
    assert all(x['id'] not in old for x in due(source='opening', limit=100))


def test_black_repertoire_starts_after_opponent_move(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path))
    migrate()
    rid = create(Repertoire(name='Pretas', color='black', pgn='1. e4 c6 2. d4 d5 3. Nc3 dxe4 *'))['id']
    ids = prepare(rid, Prepare(mode='line'))['item_ids']
    assert len(ids) == 1
    with connect() as c:
        row = c.execute('SELECT fen,solution FROM training_items WHERE id=?', (ids[0],)).fetchone()
    assert row['fen'].split()[1] == 'b'
    assert len(json.loads(row['solution'])[0]) == 5
