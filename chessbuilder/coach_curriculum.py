"""Availability-aware curriculum; future dates are previews, sessions use fresh evidence."""
import json
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from chessbuilder.db import connect
from chessbuilder.coach import aggregate, create_session, game_observations, PlanRequest

router = APIRouter(prefix='/api/coach')


class Preferences(BaseModel):
    mode: Literal['daily', 'custom'] = 'daily'
    daily_minutes: int = Field(default=20, ge=0, le=180)
    weekdays: list[int] = Field(default_factory=lambda: [20] * 7, min_length=7, max_length=7)
    timezone: str = 'America/Sao_Paulo'
    level: Literal['beginner', 'intermediate', 'advanced', 'master'] = 'intermediate'
    speed: Literal['rapid', 'blitz', 'both'] = 'rapid'
    recent_games: int = Field(default=20, ge=5, le=200)

    @field_validator('daily_minutes', 'weekdays')
    @classmethod
    def valid_minutes(cls, value):
        for minutes in value if isinstance(value, list) else [value]:
            if minutes != 0 and not 5 <= minutes <= 180:
                raise ValueError('Use 0 para descanso ou entre 5 e 180 minutos.')
        return value

    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError('Fuso horário inválido.')
        return value


def load_preferences(c):
    row = c.execute('SELECT payload FROM coach_preferences WHERE id=1').fetchone()
    return Preferences.model_validate_json(row['payload']) if row else Preferences()


@router.get('/preferences')
def preferences():
    with connect() as c:
        return load_preferences(c).model_dump()


@router.put('/preferences')
def save_preferences(body: Preferences):
    with connect() as c:
        c.execute('INSERT INTO coach_preferences(id,payload) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload', (body.model_dump_json(),))
    return body.model_dump()


def local_today(prefs):
    return datetime.now(ZoneInfo(prefs.timezone)).date()


def evidence(c, prefs, today):
    speeds = ('rapid', 'blitz') if prefs.speed == 'both' else (prefs.speed, prefs.speed)
    games = c.execute('''SELECT g.* FROM games g WHERE player_color IS NOT NULL
        AND speed IN (?,?) AND substr(played_at,1,10)<=?
        ORDER BY played_at DESC,id DESC LIMIT ?''', (*speeds, today.isoformat(), prefs.recent_games)).fetchall()
    rows, coverage = game_observations(c, games)
    return aggregate(rows, today), coverage


LEVEL_INSTRUCTIONS = {
    'beginner': 'Procure ameaças, xeques e capturas; confira peças sem defesa antes de responder.',
    'intermediate': 'Compare dois lances candidatos e calcule a melhor defesa antes de mover.',
    'advanced': 'Calcule variantes sem mover as peças; compare avaliações e recursos defensivos.',
    'master': 'Registre candidatos, variantes críticas e avaliação final; procure refutações antes de consultar a solução.',
}
METHODS = {
    'deliberate': ('Prática deliberada', 'Resolva sem dicas. Depois compare seu raciocínio com a solução e identifique a decisão que falhou.'),
    'review': ('Retenção e revisão', 'Recupere a solução de memória antes de consultar ajuda. As revisões vencidas recebem prioridade; complete com posições novas.'),
    'mixed': ('Aplicação em posições variadas', 'Resolva sem conhecer previamente o motivo tático. Identifique o problema e escolha candidatos; use a primeira tentativa sem dicas como medida.'),
}
CHECKPOINTS = [
    {'horizon': '7 dias', 'instructions': 'Confira adesão e retenção em revisões após pelo menos 3 dias. Separe primeiras tentativas de repetições e acertos com dicas.'},
    {'horizon': '28 dias', 'instructions': 'Compare erros por oportunidade em partidas posteriores do mesmo tema, fase e ritmo. Sem partidas ou amostra suficiente, mantenha o diagnóstico em aberto.'},
    {'horizon': '90 dias', 'instructions': 'Reavalie prioridades e carga a partir de várias janelas de partidas. A passagem do tempo e o acerto em exercícios, isoladamente, não demonstram transferência.'},
]


def day_plan(prefs, day, priorities):
    minutes = prefs.daily_minutes if prefs.mode == 'daily' else prefs.weekdays[day.weekday()]
    method = ('deliberate', 'review', 'deliberate', 'mixed', 'deliberate', 'review', 'mixed')[day.weekday()]
    # The fourth week adds a retrieval check; exact cadence is a product heuristic.
    if (day.isocalendar().week - 1) % 4 == 3 and day.weekday() == 4:
        method = 'mixed'
    observed = [p for p in priorities if p['failures'] > 0]
    priority = observed[(day.toordinal() // 2) % min(3, len(observed))] if observed else None
    theme = priority['theme'] if priority and method != 'mixed' else None
    phase = priority['phase'] if priority and method != 'mixed' else None
    goal = 'general' if method != 'deliberate' else 'conversion' if phase == 'endgame' else 'calculation' if prefs.level in ('advanced', 'master') else 'tactics'
    focus, instructions = METHODS[method]
    return {
        'day': day.isoformat(), 'minutes': minutes, 'rest': minutes == 0,
        'focus': 'Descanso' if minutes == 0 else focus,
        'goal': goal, 'method': method, 'theme': theme, 'phase': phase,
        'speed': prefs.speed,
        'instructions': 'Dia livre; não acumule uma dívida de exercícios.' if minutes == 0 else instructions + ' ' + LEVEL_INSTRUCTIONS[prefs.level],
    }


@router.get('/curriculum')
def curriculum(weeks: int = Query(1, ge=1, le=4)):
    with connect() as c:
        prefs = load_preferences(c)
        today = local_today(prefs)
        priorities, coverage = evidence(c, prefs, today)
    return {
        'preferences': prefs.model_dump(), 'today': today.isoformat(),
        'weekly_minutes': prefs.daily_minutes * 7 if prefs.mode == 'daily' else sum(prefs.weekdays),
        'days': [day_plan(prefs, today + timedelta(days=i), priorities) for i in range(weeks * 7)],
        'priorities': priorities[:5], 'coverage': coverage, 'checkpoints': CHECKPOINTS,
    }


class StartDay(BaseModel):
    day: date


@router.post('/curriculum/start')
def start_day(body: StartDay):
    with connect() as c:
        prefs = load_preferences(c)
        today = local_today(prefs)
        if body.day != today:
            raise HTTPException(422, 'Inicie o treino na data de hoje; as outras datas são previsões adaptativas.')
        priorities, coverage = evidence(c, prefs, today)
        planned = day_plan(prefs, today, priorities)
    if planned['rest']:
        raise HTTPException(422, 'Hoje é dia de descanso. Altere sua disponibilidade para treinar.')
    # Cold start admits available exercises; diagnosed plans use the recent-game window.
    return create_session(PlanRequest(
        minutes=planned['minutes'], day=today.isoformat(),
        speed='rapid_blitz' if prefs.speed == 'both' else prefs.speed,
        mode='latest' if any(p['failures'] for p in priorities) else 'period',
        limit=prefs.recent_games, goal=planned['goal'], focus_theme=planned['theme'],
        level=prefs.level, practice_mode=planned['method'],
    ))
