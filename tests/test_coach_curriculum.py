from datetime import date, timedelta

import chess
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from chessbuilder.db import connect, migrate
from chessbuilder.coach_curriculum import router
from chessbuilder.training import insert_item


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('CHESSBUILDER_DATA_DIR', str(tmp_path))
    migrate()
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_preferences_persist_and_reject_bad_availability(client):
    prefs = client.get('/api/coach/preferences').json()
    prefs.update(mode='custom', weekdays=[10, 20, 0, 30, 0, 45, 60], speed='both')
    assert client.put('/api/coach/preferences', json=prefs).status_code == 200
    migrate()
    assert client.get('/api/coach/preferences').json() == prefs
    for change in ({'weekdays': [20]}, {'daily_minutes': 181}, {'daily_minutes': 3},
                   {'timezone': 'Invalid/Zone'}, {'speed': 'bullet'}):
        assert client.put('/api/coach/preferences', json={**prefs, **change}).status_code == 422


def test_calendar_honors_dates_rest_and_preview_has_no_sessions(client):
    prefs = client.get('/api/coach/preferences').json()
    prefs.update(mode='custom', weekdays=[10, 20, 0, 30, 0, 45, 60])
    client.put('/api/coach/preferences', json=prefs)
    result = client.get('/api/coach/curriculum?weeks=4').json()
    assert len(result['days']) == 28
    assert result['weekly_minutes'] == 165
    for day in result['days']:
        assert day['minutes'] == prefs['weekdays'][date.fromisoformat(day['day']).weekday()]
        assert day['rest'] == (day['minutes'] == 0)
    with connect() as c:
        assert c.execute('SELECT COUNT(*) FROM coach_sessions').fetchone()[0] == 0
    tomorrow = (date.fromisoformat(result['today']) + timedelta(days=1)).isoformat()
    assert client.post('/api/coach/curriculum/start', json={'day': tomorrow}).status_code == 422


def test_today_starts_real_budgeted_session_and_rest_does_not(client):
    with connect() as c:
        insert_item(c, 'lichess', None, None, None, chess.Board(), 'calculation', ['fork'], [['e2e4']], {}, 1500, 'curriculum')
    result = client.get('/api/coach/curriculum?weeks=1').json()
    response = client.post('/api/coach/curriculum/start', json={'day': result['today']})
    assert response.status_code == 200, response.text
    session = response.json()
    assert session['items']
    assert session['plan']['allocated'] <= result['days'][0]['minutes']
    prefs = result['preferences']
    prefs['daily_minutes'] = 0
    client.put('/api/coach/preferences', json=prefs)
    assert client.post('/api/coach/curriculum/start', json={'day': result['today']}).status_code == 422


def test_both_speeds_ignore_bullet_and_classical_and_limit_recent_games(client):
    from chessbuilder.importer import parse, store
    for number, control in enumerate(['900+0', '300+0', '60+0', '3600+0']):
        game, raw = next(parse(f'[White "Alice"]\n[Black "Bob {number}"]\n[Date "2024.06.01"]\n[TimeControl "{control}"]\n[Result "*"]\n\n1. e4 *'))
        store(game, raw, username='Alice')
    prefs = client.get('/api/coach/preferences').json()
    prefs['speed'] = 'both'
    client.put('/api/coach/preferences', json=prefs)
    result = client.get('/api/coach/curriculum').json()
    assert result['coverage']['personal_games'] == 2
    assert result['coverage']['analysed_games'] == 0
    assert result['priorities'] == []
    assert len(result['checkpoints']) == 3
    prefs['speed'] = 'blitz'
    client.put('/api/coach/preferences', json=prefs)
    assert client.get('/api/coach/curriculum').json()['coverage']['personal_games'] == 1
