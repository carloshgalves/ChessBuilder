"""Finite training lines for book positions."""
from chessbuilder.tactics import balance, legal_line

MAX_ENGINE_PLIES = 13
QUIET_LINE_PLIES = 5


def playable_lines(lines):
    """Deduplicate variations while preserving the author's stated endpoints."""
    return [list(line) for line in dict.fromkeys(tuple(line) for line in lines if line)]


def engine_exercise_lines(board, variations):
    lines, endings = [], {}
    initial = balance(board, board.turn)
    for pv in variations:
        steps = legal_line(board, pv[:MAX_ENGINE_PLIES])
        if not steps:
            continue
        stop = min(len(steps), QUIET_LINE_PLIES)
        reason = "variation"
        balances = [balance(step[2], board.turn) for step in steps]
        final = steps[-1][2]
        if final.is_checkmate():
            stop, reason = len(steps), "mate"
        else:
            for i, step in enumerate(steps):
                outcome = step[2].outcome(claim_draw=False)
                if outcome and outcome.winner is None:
                    stop, reason = i + 1, "draw"
                    break
                # Allow the opponent's reply before crediting a material gain.
                after_reply = min(balances[i:i + 3])
                if i % 2 == 0 and i + 1 == len(steps) and any(
                    step[2].is_capture(move) for move in step[2].legal_moves
                ):
                    continue
                if after_reply > initial and after_reply >= 0:
                    stop = i + 1
                    reason = "equality" if after_reply == 0 else "material"
                    break
        line = pv[:stop]
        lines.append(line)
        endings[" ".join(line)] = reason
    return playable_lines(lines), endings


BOOK_ENDINGS = {
    "author": "Fim da variante indicada pelo livro.",
    "material": "Ganho de material alcançado na variante do Stockfish.",
    "equality": "Igualdade material alcançada na variante do Stockfish.",
    "draw": "Empate alcançado na variante do Stockfish.",
    "mate": "Xeque-mate alcançado.",
    "variation": "Fim da variante curta do Stockfish.",
}
