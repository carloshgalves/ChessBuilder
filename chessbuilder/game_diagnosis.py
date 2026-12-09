"""Evidence for errors and the replies actually played in personal games."""
from collections import defaultdict
from functools import lru_cache

import chess

from chessbuilder.review import metrics
from chessbuilder.study_themes import GROUPS, TACTICAL_GROUPS, canonical_theme, exercise_themes, recorded_motifs
from chessbuilder.tactics import diagnose, legal_line
from chessbuilder.strategy import diagnose_strategy
from chessbuilder.thematic_games import opening_signatures, theme_colors

CRITICAL_LOSS = 5
RECORDED_THEMES = {theme for group in TACTICAL_GROUPS for theme in GROUPS[group]}


def analysed_move(payload, uci, color):
    if not payload or payload.get("perspective") != color or payload["played"].get("pv", [])[:1] != [uci]:
        return None
    return metrics(payload)


def opening_context(board, moves):
    if board.fen() != chess.STARTING_FEN:
        return {}
    return {
        family: min(len(path) for path in paths if moves[:len(path)] == path)
        for family, paths in opening_signatures().items()
        if any(moves[:len(path)] == path for path in paths)
    }


@lru_cache(maxsize=1)
def endgame_examples():
    from chessbuilder.endgames import CATALOG, catalog_board

    examples = defaultdict(set)
    for entry in CATALOG:
        for mirror in range(4):
            board = catalog_board(entry, mirror)
            examples[(board.board_fen(), board.turn)].update(exercise_themes([entry[0]], "endgame"))
    return examples


def game_findings(board, move, payload, loss, phase, ply, openings):
    if 2 < loss < CRITICAL_LOSS:
        return []
    findings = diagnose(board, move, payload, include_candidates=False)["findings"]
    findings.extend(diagnose_strategy(board, move, payload, include_context=False)["findings"])
    for f in findings:
        f["theme"] = canonical_theme(f["theme"])

    # The mate pattern and distance are evidence from the same witnessed line.
    for finding in list(findings):
        if finding["theme"] != "mate":
            continue
        at = finding["evidence"]["at"]
        steps = legal_line(board, payload[finding["side"]]["pv"][:at], keep_history=False)
        before, played, after, *_ = steps[at-1]
        topics = recorded_motifs(before, played, after, GROUPS["mate_patterns"].keys())
        for theme in [*topics, "mate"+str(min((at+1)//2,5))]:
            findings.append({**finding,"theme":theme})

    # Actual geometry can identify a motif on an evaluated move even if the
    # deeper tactical scan has no witness for it.
    def motifs(line):
        return [set(recorded_motifs(before, played, after, RECORDED_THEMES))
                for before, played, after, *_ in legal_line(board, line[:2], keep_history=False)]

    best, played = (motifs(payload[side]["pv"]) for side in ("best", "played"))
    if loss >= CRITICAL_LOSS and best and played:
        findings.extend({"theme":theme,"kind":"missed"} for theme in sorted(best[0] - played[0]))
        if len(played)>1 and len(best)>1:
            findings.extend({"theme":theme,"kind":"allowed"} for theme in sorted(played[1] - best[1]))
    elif loss <= 2 and played:
        findings.extend({"theme":theme,"kind":"exploited"} for theme in sorted(played[0]))

    contexts = GROUPS["strategy"].keys() & theme_colors(board,phase).keys()
    if phase == "opening":
        contexts.update(theme for theme, start in openings.items() if ply >= start)
    elif phase == "endgame":
        contexts.update(GROUPS["material"].keys() & theme_colors(board,phase).keys())
        contexts.update(endgame_examples().get((board.board_fen(),board.turn),()))
    kind = "missed" if loss >= CRITICAL_LOSS else "exploited"
    findings.extend({"theme":theme,"kind":kind,"context":True} for theme in sorted(contexts))
    return findings


def exposed_themes(findings):
    # Missing an opportunity belongs to execution statistics; granting one is
    # a separate observation about exposure. Positional losses use their context.
    return {f["theme"] for f in findings if f["kind"]=="allowed" or (
        f["kind"]=="missed" and (f.get("context") or f.get("confidence")=="persistent_contrast")
    )}


def theme_outcomes(findings):
    """Each theme contributes one outcome per move, even with overlapping evidence."""
    outcomes = {}
    for finding in findings:
        theme = finding["theme"]
        outcomes[theme] = outcomes.get(theme, True) and finding["kind"] not in ("missed", "allowed")
    return outcomes


def played_reply(board, move, error, following, analyses):
    """Measure the loss still present after the recorded reply in the error mover's POV."""
    if following is None:
        return None, "unknown"
    reply_color = "black" if board.turn else "white"
    reply = analyses.get(following["ply"])
    response = {"ply":following["ply"],"san":following["san"]}
    board.push(move)
    try:
        board.push_uci(following["uci"])
        try:
            if board.is_checkmate():
                return response, "punished"
        finally:
            board.pop()
    finally:
        board.pop()

    score = analysed_move(reply, following["uci"], reply_color)
    if not score or error["before"] + score["before"] - 100 < CRITICAL_LOSS:
        return response, "unknown"
    realized = error["before"] + score["after"] - 100
    return response, "punished" if realized >= CRITICAL_LOSS else "unpunished"


def group_errors(errors):
    groups = {}
    for row, role, themes, response, outcome in errors:
        for theme in sorted(themes):
            speed = row["speed"] or "unknown"
            group = groups.setdefault((role,theme,row["phase"],speed),{
                "role":role,"theme":theme,"phase":row["phase"],"speed":speed,
                "punished":0,"unpunished":0,"unknown":0,"positions":[],
            })
            group[outcome] += 1
            group["positions"].append({
                **{k:row[k] for k in ("game_id","ply","move_number","san","color","opponent","cp_loss")},
                "failed":True,"response":response,"outcome":outcome,
            })
    return sorted(groups.values(),key=lambda row:(-len(row["positions"]),row["theme"],row["phase"],row["speed"]))
