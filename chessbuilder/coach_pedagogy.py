"""Rating-phase pedagogy: how the coach splits study time between domains.

The bands and base shares synthesize published coaching methods (see
docs/coach-pedagogy.md). No source prescribes these exact percentages; they
are a product heuristic, adjusted by where the player loses points in games.
"""
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from chessbuilder.coach import MIN_SAMPLE, wilson
from chessbuilder.game_diagnosis import CRITICAL_LOSS
from chessbuilder.study_themes import GROUPS, TACTICAL_GROUPS

DOMAINS = ('tactics', 'endgames', 'strategy', 'openings', 'models')
# Demanding calculation first, while fresh; model games last (Dvoretsky solves
# exercises under fresh, tournament-like conditions).
DAY_ORDER = {d: i for i, d in enumerate(DOMAINS)}
DIAGNOSED = ('tactics', 'endgames', 'strategy', 'openings')
TACTICAL_THEMES = {t for g in TACTICAL_GROUPS for t in GROUPS[g]}
FULL_EVIDENCE_GAMES = 20  # games after which evidence gets its full weight
MAX_EVIDENCE_WEIGHT = 0.5  # rating phase always keeps half of the decision
BLOCK_MINUTES = 10  # shortest block worth a domain switch

DOMAIN_LABELS = {
    'tactics': 'Tática e cálculo', 'endgames': 'Finais', 'strategy': 'Estratégia',
    'openings': 'Aberturas', 'models': 'Partidas modelo',
}
LINKS = {
    'tactics': None,  # coach session for the day
    'endgames': '?page=endgames',
    'strategy': '?page=models&phase=middlegame',
    'openings': '?page=repertoire',
    'models': '?page=models',
}

BANDS = [
    {
        'key': 'fundamentals', 'label': 'Fundamentos', 'max': 1200, 'level': 'beginner',
        'shares': {'tactics': .45, 'endgames': .20, 'strategy': .10, 'openings': .05, 'models': .20},
        'rationale': 'Abaixo de 1200 as partidas são decididas por peças perdidas e mates simples. '
                     'A tática domina; finais elementares ensinam o valor e a coordenação das peças '
                     '(Capablanca); aberturas restringem-se a princípios; partidas clássicas comentadas mostram o jogo inteiro.',
        'activities': {
            'tactics': 'Motivos básicos (garfo, cravada, peça sem defesa, mate em 1–2). Antes de cada lance, verifique xeques, capturas e ameaças do adversário.',
            'endgames': 'Mates elementares (dama, torre), rei e peão contra rei, oposição e regra do quadrado.',
            'strategy': 'Desenvolvimento, controle do centro, segurança do rei e peças ativas.',
            'openings': 'Princípios: desenvolver, rocar e não mover a mesma peça sem motivo. Uma abertura simples com cada cor.',
            'models': 'Partidas abertas comentadas (Morphy, Anderssen): veja como o desenvolvimento rápido gera ataque.',
        },
    },
    {
        'key': 'foundation', 'label': 'Construção', 'max': 1600, 'level': 'intermediate',
        'shares': {'tactics': .40, 'endgames': .20, 'strategy': .15, 'openings': .10, 'models': .15},
        'rationale': 'Faixa das séries de Yusupov para menos de 1500: cada capítulo mistura tática, estratégia, finais e aberturas, '
                     'mas a tática ainda decide a maioria das partidas. Começa o núcleo de finais teóricos.',
        'activities': {
            'tactics': 'Combinações de dois e três lances e padrões de mate. Escreva os lances candidatos antes de resolver.',
            'endgames': 'Núcleo teórico: Lucena, Philidor, oposição e peão passado; finais de torre básicos.',
            'strategy': 'Peças boas e ruins, colunas abertas, casas fracas e postos avançados.',
            'openings': 'Repertório pequeno e estável; entenda o plano típico de cada linha em vez de decorar lances.',
            'models': 'Partidas modelo das suas aberturas: siga o plano do meio-jogo que nasce delas.',
        },
    },
    {
        'key': 'consolidation', 'label': 'Consolidação', 'max': 2000, 'level': 'intermediate',
        'shares': {'tactics': .30, 'endgames': .20, 'strategy': .20, 'openings': .15, 'models': .15},
        'rationale': 'Entre 1600 e 2000 o cálculo passa a disputar espaço com a compreensão posicional (Yusupov, '
                     'nível até 1800/2100). Entram finais teóricos do núcleo de Dvoretsky e o estudo de estruturas de peões.',
        'activities': {
            'tactics': 'Cálculo de variantes sem mover as peças (Kotov): candidatos, árvore curta e avaliação final.',
            'endgames': 'Núcleo do Manual de Finais de Dvoretsky: finais de torre e de peões com técnica de conversão.',
            'strategy': 'Estruturas de peões (PDI, peões colgantes, cadeias) e pensamento profilático: o que o adversário quer?',
            'openings': 'Aprofunde o repertório onde perde pontos e ligue cada abertura às suas estruturas típicas.',
            'models': 'Clássicos posicionais (Capablanca, Rubinstein): cubra os lances e tente adivinhar o próximo.',
        },
    },
    {
        'key': 'refinement', 'label': 'Aperfeiçoamento', 'max': 2300, 'level': 'advanced',
        'shares': {'tactics': .25, 'endgames': .20, 'strategy': .20, 'openings': .20, 'models': .15},
        'rationale': 'Público da Escola de Futuros Campeões de Dvoretsky e Yusupov: análise crítica das próprias partidas, '
                     'posições de treino jogadas até o fim e preparação de aberturas por compreensão.',
        'activities': {
            'tactics': 'Posições de cálculo complexas em tempo de torneio, com variantes anotadas antes de ver a solução (Dvoretsky, Aagaard).',
            'endgames': 'Finais práticos e de técnica: jogue as posições contra o motor até o resultado.',
            'strategy': 'Profilaxia, troca da vantagem e escolha de plano em posições de treino.',
            'openings': 'Preparação séria: novidades, linhas críticas e coerência entre o repertório e o seu estilo.',
            'models': 'Partidas de mestres no seu repertório e anotação crítica das suas próprias partidas.',
        },
    },
    {
        'key': 'mastery', 'label': 'Maestria', 'max': None, 'level': 'master',
        'shares': {'tactics': .20, 'endgames': .15, 'strategy': .20, 'openings': .30, 'models': .15},
        'rationale': 'Acima de 2300 a preparação de aberturas ganha peso competitivo, enquanto cálculo, finais e estratégia '
                     'são mantidos com material de alto nível.',
        'activities': {
            'tactics': 'Exercícios de cálculo profundo e defesa; procure refutações antes de consultar a solução.',
            'endgames': 'Finais complexos e estudos; revise o núcleo teórico com espaçamento.',
            'strategy': 'Avaliação comparada de planos e decisões de transição em partidas de elite.',
            'openings': 'Linhas críticas do repertório, preparação para adversários e revisão espaçada de novidades.',
            'models': 'Partidas de elite recentes nas suas estruturas; compare suas decisões com as dos jogadores.',
        },
    },
]

METHOD_NOTES = {
    'tactics': 'Resolva sem mover as peças e registre candidatos e variantes antes de conferir.',
    'endgames': 'Jogue a posição até o fim contra o motor, como nas posições de treino de Dvoretsky.',
    'strategy': 'Antes de cada decisão, pergunte o que o adversário quer fazer (profilaxia).',
    'openings': 'Entenda o plano e a estrutura típica antes de memorizar a ordem de lances.',
    'models': 'Cubra os lances e tente adivinhar o próximo; compare seu raciocínio com o do mestre.',
}

SOURCES = [
    {'author': 'Mark Dvoretsky e Artur Yusupov', 'work': 'Training for the Tournament Player; School of Future Champions (Secrets of Chess Training, Opening Preparation, Endgame Technique, Positional Play)',
     'used_for': 'Análise crítica das próprias partidas, retrato de forças e fraquezas, posições de treino jogadas até o fim, estudo dos clássicos e aberturas por compreensão.'},
    {'author': 'Mark Dvoretsky', 'work': "Dvoretsky's Endgame Manual",
     'used_for': 'Núcleo de posições teóricas indispensáveis (texto em destaque) como base dos blocos de finais.'},
    {'author': 'Artur Yusupov', 'work': 'Build Up / Boost Your Chess; Chess Evolution (níveis até 1500, 1800 e 2100)',
     'used_for': 'Currículo misto por faixa de rating: tática, estratégia, finais, cálculo e aberturas em cada etapa.'},
    {'author': 'Mikhail Botvinnik', 'work': 'Escola Botvinnik',
     'used_for': 'Anotação das próprias partidas e crítica externa, base do bloco de partidas modelo.'},
    {'author': 'José Raúl Capablanca', 'work': 'Chess Fundamentals',
     'used_for': 'Finais elementares desde o início do estudo.'},
    {'author': 'Alexander Kotov', 'work': 'Think Like a Grandmaster',
     'used_for': 'Lances candidatos e árvore de variantes nos blocos de cálculo.'},
    {'author': 'Jacob Aagaard', 'work': 'Grandmaster Preparation',
     'used_for': 'Cálculo em tempo de torneio para faixas avançadas.'},
    {'author': 'Dan Heisman', 'work': 'Verificação de segurança (safety check)',
     'used_for': 'Rotina de xeques, capturas e ameaças antes de cada lance na faixa inicial.'},
    {'author': 'Charness, Tuffiash, Krampe, Reingold e Vasyukova (2005)', 'work': 'The role of deliberate practice in chess expertise',
     'used_for': 'Estudo sério individual como melhor preditor de rating: justifica blocos dirigidos em vez de só jogar.'},
    {'author': 'Axel Smith e Hans Tikkanen', 'work': 'The Woodpecker Method',
     'used_for': 'Repetição espaçada de posições táticas nos dias de revisão.'},
]

LEVEL_RATING = {'beginner': 1000, 'intermediate': 1500, 'advanced': 2100, 'master': 2400}


def band_for(rating):
    return next(b for b in BANDS if b['max'] is None or rating < b['max'])


def player_rating(games, manual=None, level='intermediate'):
    """Manual value wins; otherwise the median own rating of the recent games."""
    if manual:
        return {'value': manual, 'source': 'manual', 'samples': 0}
    own = [g['white_rating' if g['player_color'] == 'white' else 'black_rating'] for g in games]
    own = [r for r in own if r]
    if own:
        return {'value': round(median(own)), 'source': 'games', 'samples': len(own)}
    return {'value': LEVEL_RATING[level], 'source': 'level', 'samples': 0}


def domain_of(row):
    """Assign an analysed move to the study domain that would have prevented the error."""
    if row['phase'] == 'endgame':
        return 'endgames'
    tactical = [f['kind'] for f in row['findings'] if f['theme'] in TACTICAL_THEMES]
    # Exploited opportunities are the tactical denominator; without them the
    # domain would contain only failures.
    if any(k in ('missed', 'allowed') for k in tactical) or (tactical and row['loss'] < CRITICAL_LOSS):
        return 'tactics'
    return 'openings' if row['phase'] == 'opening' else 'strategy'


def domain_evidence(rows):
    stats = {d: {'moves': 0, 'errors': 0, 'lost_points': 0.0, 'games': set()} for d in DIAGNOSED}
    for row in rows:
        s = stats[domain_of(row)]
        s['moves'] += 1
        if row['loss'] >= CRITICAL_LOSS:
            s['errors'] += 1
            s['lost_points'] += row['loss']
            s['games'].add(row['game_id'])
    total = sum(s['lost_points'] for s in stats.values())
    return {d: {
        'moves': s['moves'], 'errors': s['errors'], 'error_games': len(s['games']),
        'lost_points': round(s['lost_points'], 1),
        'loss_share': round(s['lost_points'] / total, 4) if total else None,
        'error_rate': round(s['errors'] / s['moves'], 4) if s['moves'] else None,
        'interval': wilson(s['errors'], s['moves']),
    } for d, s in stats.items()}


def bounded_normalize(raw, bounds):
    """Scale to sum 1 while every share stays within its (low, high) bounds."""
    fixed = {}
    while True:
        free = [d for d in raw if d not in fixed]
        room = 1 - sum(fixed.values())
        total = sum(raw[d] for d in free)
        shares = {**fixed, **{d: raw[d] * room / total if total else room / len(free) for d in free}}
        violated = {d: min(max(shares[d], bounds[d][0]), bounds[d][1]) for d in free
                    if not bounds[d][0] <= shares[d] <= bounds[d][1]}
        if not violated or len(violated) == len(free):
            return shares
        fixed.update(violated)


def allocate(band, evidence, analysed_games):
    """Blend the band's shares with where points are lost; strengths keep a maintenance floor."""
    base = band['shares']
    diag_total = sum(base[d] for d in DIAGNOSED)
    errors = sum(e['errors'] for e in evidence.values())
    weight = MAX_EVIDENCE_WEIGHT * min(1, analysed_games / FULL_EVIDENCE_GAMES) if errors >= MIN_SAMPLE else 0
    raw = {'models': base['models']}
    for d in DIAGNOSED:
        observed = evidence[d]['loss_share'] or 0
        raw[d] = (1 - weight) * base[d] + weight * diag_total * observed
    shares = bounded_normalize(raw, {d: (base[d] / 2, 2 * base[d]) for d in DOMAINS})
    strengths, weaknesses = [], []
    if weight:
        for d in DIAGNOSED:
            ratio = (evidence[d]['loss_share'] or 0) / (base[d] / diag_total)
            if evidence[d]['errors'] >= 3 and ratio >= 1.25:
                weaknesses.append(d)
            elif evidence[d]['moves'] >= 3 * MIN_SAMPLE and ratio <= 0.75:
                strengths.append(d)
    return {'shares': {d: round(v, 4) for d, v in shares.items()}, 'base_shares': base,
            'evidence_weight': round(weight, 3), 'strengths': strengths, 'weaknesses': weaknesses}


def day_minutes(prefs, day):
    return prefs.daily_minutes if prefs.mode == 'daily' else prefs.weekdays[day.weekday()]


def split_day(minutes, desired):
    """Pick the domains most behind schedule and split the day in 5-minute units."""
    count = max(1, min(len(DOMAINS), minutes // BLOCK_MINUTES))
    chosen = sorted(DOMAINS, key=lambda d: (-desired[d], DAY_ORDER[d]))[:count]
    units = minutes // 5
    weights = {d: max(desired[d], 0.01) for d in chosen}
    total = sum(weights.values())
    exact = {d: units * weights[d] / total for d in chosen}
    floor = min(units, BLOCK_MINUTES // 5)  # count * floor <= units by construction
    given = {d: max(floor, int(exact[d])) for d in chosen}
    while sum(given.values()) > units:
        given[max((d for d in given if given[d] > floor), key=lambda d: (given[d] - exact[d], given[d]))] -= 1
    for d in sorted(chosen, key=lambda d: (int(exact[d]) - exact[d], DAY_ORDER[d])):
        if sum(given.values()) >= units:
            break
        given[d] += 1
    blocks = {d: given[d] * 5 for d in sorted(chosen, key=DAY_ORDER.get) if given[d]}
    blocks[max(blocks, key=lambda d: (blocks[d], -DAY_ORDER[d]))] += minutes - units * 5
    return blocks


CYCLE_EPOCH = date(2024, 1, 1)  # a Monday; cycles are 4-week blocks from here
CYCLE_DAYS = 28


def schedule(prefs, shares, start, days):
    """Allocate from the start of the current 4-week cycle so a day's preview is stable.

    Targets are planned time, not a record of completed work: skipping a day
    never creates a backlog. The 4-week horizon lets short, one-block days rotate
    through every domain in proportion to its share.
    """
    cycle = CYCLE_EPOCH + timedelta(days=CYCLE_DAYS * ((start - CYCLE_EPOCH).days // CYCLE_DAYS))
    carry = defaultdict(float)
    plan = {}
    day = cycle
    while day < start + timedelta(days=days):
        if (day - CYCLE_EPOCH).days % CYCLE_DAYS == 0:
            carry.clear()
        minutes = day_minutes(prefs, day)
        blocks = {}
        if minutes:
            desired = {d: carry[d] + shares[d] * minutes for d in DOMAINS}
            blocks = split_day(minutes, desired)
            for d in DOMAINS:
                carry[d] = desired[d] - blocks.get(d, 0)
        plan[day] = blocks
        day += timedelta(days=1)
    return plan


def block_details(domain, minutes, band, focus):
    return {
        'domain': domain, 'label': DOMAIN_LABELS[domain], 'minutes': minutes,
        'activity': band['activities'][domain], 'method': METHOD_NOTES[domain],
        'link': LINKS[domain], 'focus': focus.get(domain),
    }


def study_focus(priorities, rows, games):
    """Concrete evidence-backed topic per domain, when one exists."""
    focus = {}
    for p in priorities:
        if p['failures'] <= 0:
            continue
        if p['phase'] == 'endgame':
            focus.setdefault('endgames', {'theme': p['theme']})
        elif p['theme'] in TACTICAL_THEMES:
            focus.setdefault('tactics', {'theme': p['theme'], 'phase': p['phase']})
        else:
            focus.setdefault('strategy', {'theme': p['theme']})
    by_id = {g['id']: g for g in games}
    openings = defaultdict(lambda: [0, 0.0])
    for row in rows:
        if row['phase'] == 'opening' and row['loss'] >= CRITICAL_LOSS and row['game_id'] in by_id:
            g = by_id[row['game_id']]
            key = (g['opening'] or g['eco'] or 'Abertura não identificada', g['player_color'])
            openings[key][0] += 1
            openings[key][1] += row['loss']
    if openings:
        (name, color), (errors, _) = max(openings.items(), key=lambda x: (x[1][1], x[0]))
        focus['openings'] = {'opening': name, 'color': color, 'errors': errors}
    return focus
