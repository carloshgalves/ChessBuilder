"""Explainable retrieval of exercises resembling witnessed competitive mistakes.

Similarity is a ranking heuristic, not proof that two positions require the same
solution. Themes and phase gate retrieval; relative material, pawn placement and
king placement distinguish positions within that gate. No embeddings or engine
calls are required. Color mirroring preserves the side-to-move perspective.
"""
from collections import defaultdict
from functools import lru_cache

import chess

from chessbuilder.game_diagnosis import CRITICAL_LOSS, exposed_themes
from chessbuilder.study_themes import exercise_themes


def _features(fen):
    try:
        board = chess.Board(fen)
    except ValueError:
        return None
    if not board.turn:
        board = board.mirror()
    material = tuple(len(board.pieces(piece, side))
                     for side in (chess.WHITE, chess.BLACK)
                     for piece in range(chess.PAWN, chess.KING))
    pawns = frozenset((side, square) for side in (chess.WHITE, chess.BLACK)
                      for square in board.pieces(chess.PAWN, side))
    kings = tuple(board.king(side) for side in (chess.WHITE, chess.BLACK))
    return material, pawns, kings


def _similarity(a, b):
    material_a, pawns_a, kings_a = a
    material_b, pawns_b, kings_b = b
    material = 1 - sum(abs(x-y) for x, y in zip(material_a, material_b)) / max(1, sum(material_a)+sum(material_b))
    union = pawns_a | pawns_b
    pawns = len(pawns_a & pawns_b) / len(union) if union else 1
    kings = sum(1 - chess.square_distance(x, y)/7 if x is not None and y is not None
                else float(x == y) for x, y in zip(kings_a, kings_b)) / 2
    return material, pawns, kings


def prepare_matches(c, current):
    """Prepare once per plan; callable accepts a training row and canonical themes.

    At most five examples per theme/phase are retained, prioritizing loss and
    stable game/ply IDs. This bounds retrieval for large imported puzzle banks.
    Candidate feature extraction is cached across duplicate board positions.
    """
    groups = defaultdict(list)
    observed = set()
    for row in sorted(current, key=lambda r: (-r['loss'], -r['game_id'], r['ply'])):
        if row['loss'] < CRITICAL_LOSS or row.get('perspective', 'own') != 'own':
            continue
        findings = row['findings']
        # Contextual errors must still be accompanied by measured competitive
        # loss. Geometry findings without confidence are produced by evaluated
        # best/played-line comparisons, unlike candidate structural hypotheses.
        themes = exposed_themes(findings) | {
            f['theme'] for f in findings if f['kind'] == 'missed'
            and f.get('confidence') in (None, 'line_witness', 'persistent_contrast')
        }
        themes = exercise_themes(themes, 'personal') - {'unclassified'}
        themes = {theme for theme in themes if len(groups[theme, row['phase']]) < 5}
        key = row['game_id'], row['ply']
        if not themes or key in observed:
            continue
        observed.add(key)
        if row['ply'] == 1:
            stored = c.execute('SELECT initial_fen FROM games WHERE id=?', (row['game_id'],)).fetchone()
        else:
            stored = c.execute('SELECT fen_after FROM moves WHERE game_id=? AND ply=?',
                               (row['game_id'], row['ply']-1)).fetchone()
        feature = _features(stored[0]) if stored else None
        if feature is None:
            continue
        seed = {'game_id': row['game_id'], 'ply': row['ply'], 'features': feature, 'themes': themes}
        for theme in themes:
            groups[theme, row['phase']].append(seed)

    features = lru_cache(maxsize=4096)(_features)

    def match(row, themes):
        seeds = {}
        for theme in themes:
            for seed in groups.get((theme, row['phase']), ()):
                seeds[seed['game_id'], seed['ply']] = seed
        if not seeds:
            return None
        feature = features(' '.join(row['fen'].split()[:4]))
        if feature is None:
            return None
        best = None
        for seed in seeds.values():
            material, pawns, kings = _similarity(feature, seed['features'])
            shared = sorted(set(themes) & seed['themes'])
            score = round(.5 + .25*material + .15*pawns + .1*kings, 4)
            result = {'score': score, 'game_id': seed['game_id'], 'ply': seed['ply'], 'themes': shared,
                      'factors': ['Mesmo tema e fase',
                                  f'Material relativo: {material:.0%}',
                                  f'Estrutura de peões: {pawns:.0%}',
                                  f'Posição dos reis: {kings:.0%}']}
            if best is None or result['score'] > best['score']:
                best = result
        return best

    return match
