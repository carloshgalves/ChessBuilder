from datetime import date, timedelta

import pytest

from chessbuilder import coach_pedagogy as p
from chessbuilder.coach_curriculum import Preferences


def row(phase, loss, game=1, findings=()):
    return {'phase': phase, 'loss': loss, 'game_id': game, 'findings': list(findings)}


def test_bands_cover_rating_scale_and_shares_sum_to_one():
    assert [p.band_for(r)['key'] for r in (400, 1199, 1200, 1599, 1600, 1999, 2000, 2299, 2300, 3200)] == [
        'fundamentals', 'fundamentals', 'foundation', 'foundation', 'consolidation', 'consolidation',
        'refinement', 'refinement', 'mastery', 'mastery']
    for band in p.BANDS:
        assert sum(band['shares'].values()) == pytest.approx(1)
        assert set(band['shares']) == set(band['activities']) == set(p.DOMAINS)
    # Tactics weight falls and opening weight rises with rating.
    tactics = [b['shares']['tactics'] for b in p.BANDS]
    openings = [b['shares']['openings'] for b in p.BANDS]
    assert tactics == sorted(tactics, reverse=True) and openings == sorted(openings)


def test_rating_prefers_manual_then_games_then_level():
    games = [{'player_color': 'white', 'white_rating': 1500, 'black_rating': 9},
             {'player_color': 'black', 'white_rating': 9, 'black_rating': 1700},
             {'player_color': 'white', 'white_rating': None, 'black_rating': 9}]
    assert p.player_rating(games, 2100) == {'value': 2100, 'source': 'manual', 'samples': 0}
    assert p.player_rating(games) == {'value': 1600, 'source': 'games', 'samples': 2}
    assert p.player_rating([], None, 'beginner')['source'] == 'level'


def test_errors_are_attributed_to_the_domain_that_prevents_them():
    fork = {'theme': 'fork', 'kind': 'missed'}
    assert p.domain_of(row('endgame', 20, findings=[fork])) == 'endgames'
    assert p.domain_of(row('opening', 20, findings=[fork])) == 'tactics'
    assert p.domain_of(row('opening', 20)) == 'openings'
    assert p.domain_of(row('middlegame', 20, findings=[{'theme': 'outpost', 'kind': 'missed', 'context': True}])) == 'strategy'
    # A converted tactic is a tactical success; a later positional loss is not.
    assert p.domain_of(row('middlegame', 1, findings=[{'theme': 'fork', 'kind': 'exploited'}])) == 'tactics'
    assert p.domain_of(row('middlegame', 20, findings=[{'theme': 'fork', 'kind': 'exploited'}])) == 'strategy'


def test_without_enough_evidence_rating_phase_decides():
    band = p.band_for(1500)
    evidence = p.domain_evidence([row('endgame', 30)] * 3)
    result = p.allocate(band, evidence, analysed_games=40)
    assert result['evidence_weight'] == 0
    assert result['shares'] == band['shares']
    assert result['weaknesses'] == result['strengths'] == []


def test_weakness_gets_more_time_and_strength_keeps_maintenance():
    band = p.band_for(1800)
    rows = [row('endgame', 30, game=i) for i in range(20)]
    rows += [row('middlegame', 1, game=i) for i in range(40)]  # many clean strategic moves
    rows += [row('opening', 1, game=i) for i in range(40)]
    evidence = p.domain_evidence(rows)
    assert evidence['endgames']['loss_share'] == 1
    half = p.allocate(band, evidence, analysed_games=10)
    full = p.allocate(band, evidence, analysed_games=40)
    base = band['shares']
    assert half['evidence_weight'] == 0.25 and full['evidence_weight'] == 0.5
    assert base['endgames'] < half['shares']['endgames'] < full['shares']['endgames']
    assert full['weaknesses'] == ['endgames']
    assert set(full['strengths']) == {'strategy', 'openings'}
    assert sum(full['shares'].values()) == pytest.approx(1, abs=1e-3)
    # Floor: never below half of the phase share, even with zero observed loss.
    # Strengths keep maintenance time (half of the phase share); a weakness is capped at double.
    for d in ('strategy', 'openings'):
        assert full['shares'][d] >= base[d] / 2
    assert full['shares']['endgames'] <= 2 * base['endgames']


@pytest.mark.parametrize('rating,minutes', [(900, 20), (1500, 45), (2100, 30), (2450, 180), (1800, 7)])
def test_schedule_fills_each_day_and_tracks_weekly_shares(rating, minutes):
    shares = p.band_for(rating)['shares']
    prefs = Preferences(daily_minutes=minutes)
    cycle = p.CYCLE_EPOCH + timedelta(days=p.CYCLE_DAYS * 38)
    plan = p.schedule(prefs, shares, cycle, 28)
    totals = dict.fromkeys(p.DOMAINS, 0)
    for blocks in plan.values():
        assert sum(blocks.values()) == minutes
        assert all(m >= min(p.BLOCK_MINUTES, minutes) for m in blocks.values())
        assert list(blocks) == sorted(blocks, key=p.DAY_ORDER.get)
        for d, m in blocks.items():
            totals[d] += m
    for d in p.DOMAINS:
        assert totals[d] / (28 * minutes) == pytest.approx(shares[d], abs=0.07)


def test_schedule_is_stable_from_any_day_and_rest_days_are_empty():
    shares = p.band_for(1500)['shares']
    prefs = Preferences(mode='custom', weekdays=[30, 0, 45, 20, 0, 60, 15])
    monday = p.CYCLE_EPOCH + timedelta(days=p.CYCLE_DAYS * 38)
    full = p.schedule(prefs, shares, monday, 56)
    later = p.schedule(prefs, shares, monday + timedelta(days=17), 30)
    for day, blocks in later.items():
        assert full[day] == blocks
    assert full[monday + timedelta(days=1)] == {} and full[monday + timedelta(days=4)] == {}


def test_focus_names_the_costliest_opening_and_evidence_themes():
    games = [{'id': 1, 'opening': 'Siciliana', 'eco': 'B20', 'player_color': 'black'},
             {'id': 2, 'opening': 'Italiana', 'eco': 'C50', 'player_color': 'white'}]
    rows = [row('opening', 30, 1), row('opening', 10, 2), row('opening', 12, 2)]
    priorities = [{'theme': 'fork', 'phase': 'middlegame', 'failures': 2},
                  {'theme': 'opposition', 'phase': 'endgame', 'failures': 1},
                  {'theme': 'outpost', 'phase': 'middlegame', 'failures': 1}]
    focus = p.study_focus(priorities, rows, games)
    assert focus['openings'] == {'opening': 'Siciliana', 'color': 'black', 'errors': 1}
    assert focus['tactics']['theme'] == 'fork'
    assert focus['endgames'] == {'theme': 'opposition'}
    assert focus['strategy'] == {'theme': 'outpost'}
