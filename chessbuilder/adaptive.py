"""Tactical ratings and practice signals."""
import json
import math
import random
from collections import defaultdict
from datetime import date
from statistics import median
from typing import Literal
from chessbuilder.study_themes import exercise_themes

MIN_NOVEL=8
DifficultyMode=Literal["off","easy","normal","hard"]
OFFSETS={"easy":200,"normal":100,"hard":0}
TACTICAL_SOURCES=("personal","historical","lichess","book")


def exercise_difficulty(row):
    difficulty=row["difficulty"]
    if row["source"]=="lichess" and difficulty is not None and 400<=difficulty<=4000:
        return "lichess",difficulty
    if row["source"] in ("endgame","endgame_recognition") and difficulty in range(1,6):
        return "local",1000+200*(difficulty-1)
    plies=min((len(pv) for pv in json.loads(row["solution"]) if pv),default=0)
    if not plies:
        return "local",1400 if row["phase"]=="endgame" else 1200
    return "local",min(2400,1050+170*((plies+1)//2-1))


def glicko_step(player, opponent, score):
    """Single-result Glicko update with a floor on rating deviation."""
    rating, rd = player
    opponent_rating, opponent_rd = opponent
    q = math.log(10) / 400
    weight = 1 / math.sqrt(1 + 3 * (q * opponent_rd / math.pi) ** 2)
    expected = 1 / (1 + 10 ** (weight * (opponent_rating - rating) / 400))
    variance = 1 / (1 / rd**2 + (q * weight)**2 * expected * (1 - expected))
    updated = rating + q * weight * variance * (score - expected)
    return max(400, min(3500, updated)), max(75, math.sqrt(variance))


def attempt_score(row, difficulty):
    answers = json.loads(row["answers"])
    mistake = row["first_mistake"]
    if mistake is not None:
        prefix = answers[:mistake]
    elif row["status"] == "failed" and not row["expired"]:
        prefix = answers[:-1]  # Older attempts record the rejected move in answers.
    else:
        prefix = answers

    lines = json.loads(row["book_lines"] or row["solution"])
    lengths = [(len(line) + 1) // 2 for line in lines if line and line[:len(prefix)] == prefix]
    needed = min(lengths, default=max(1, (len(answers) + 1) // 2))
    progress = min(1, ((len(prefix) + 1) // 2) / needed)
    if row["status"] == "passed" and row["correct"] == 1:
        score = 1.0
    elif row["status"] == "passed" and mistake is not None:
        score = 0.25 + 0.4 * progress
    else:
        score = 0.65 * progress
    if row["hints"]:
        score *= 0.45 / (1 + 0.2 * (row["hints"] - 1))

    # Adjust only positive credit. Longer lines and stronger positions get more time.
    expected_ms = (20 + 25 * needed + max(0, difficulty - 1400) / 20) * 1000
    elapsed = row["elapsed_ms"]
    if elapsed is not None and elapsed > expected_ms:
        score *= max(0.8, expected_ms / elapsed)
    return score


def rating_history(c):
    """Replay first scored attempts so retries and repeated positions cannot inflate the rating."""
    players = {"lichess": (1500.0, 150.0), "local": (1250.0, 175.0)}
    samples = dict.fromkeys(players, 0)
    exercises = {}
    seen = set()
    rows = c.execute("""SELECT a.correct,a.status,a.hints,a.answers,a.elapsed_ms,t.fen,t.source,t.difficulty,t.solution,t.phase,
        (SELECT MIN(ply) FROM training_mistakes m WHERE m.attempt_id=a.id) AS first_mistake,
        coalesce(tc.expired,0) AS expired, json_extract(bs.payload,'$.lines') AS book_lines
        FROM training_attempts a JOIN training_items t ON t.id=a.item_id
        LEFT JOIN training_clocks tc ON tc.attempt_id=a.id
        LEFT JOIN training_book_solutions bs ON bs.attempt_id=a.id
        WHERE a.correct IS NOT NULL AND a.finished_at IS NOT NULL
          AND t.source IN (?,?,?,?)
          AND (t.source!='historical' OR t.kind='historical_tactics')
          AND NOT EXISTS(SELECT 1 FROM training_quarantine q WHERE q.item_id=t.id)
        ORDER BY a.finished_at,a.id""", TACTICAL_SOURCES)
    for row in rows:
        pool, difficulty = exercise_difficulty(row)
        position = position_key(row["fen"])
        if position in seen:
            continue
        seen.add(position)
        # Imported ratings are a stronger prior than the rating seeded from line length.
        item = (difficulty, 100 if pool == "lichess" else 175)
        player = players[pool]
        score = attempt_score(row, difficulty)
        players[pool] = glicko_step(player, item, score)
        exercises[pool, position] = round(glicko_step(item, player, 1 - score)[0])
        samples[pool] += 1
    return {pool: {"rating": round(value[0]), "samples": samples[pool]} for pool, value in players.items()}, exercises


def difficulty_profile(c):
    return rating_history(c)[0]


def adaptive_selection(c, rows, mode, count, excluded_ids, *, sample=False):
    profile, exercises = rating_history(c)
    target = {pool: max(400, p["rating"] - OFFSETS[mode]) for pool, p in profile.items()}
    excluded = set(excluded_ids)
    attempted_positions = {position for _, position in exercises}
    used_positions = {position_key(r[0]) for r in c.execute(
        "SELECT fen FROM training_items WHERE id IN (SELECT value FROM json_each(?))", (json.dumps(excluded_ids),)
    )}
    candidates = {}
    for row in rows:
        key = position_key(row["fen"])
        if row["id"] in excluded or key in used_positions:
            continue
        pool, seed = exercise_difficulty(row)
        rating = exercises.get((pool, key), seed)
        attempted = key in attempted_positions or bool(row["attempted"])
        fitness = (attempted, abs(rating - target[pool]), -row["id"])
        if key not in candidates or fitness < candidates[key][0]:
            candidates[key] = fitness, row, pool, rating
    if sample and candidates:
        # Give novel positions priority, then sample around the target on a bell curve.
        attempted, nearest, _ = min(entry[0] for entry in candidates.values())
        pool_candidates = [entry for entry in candidates.values() if entry[0][0] == attempted]
        weights = [math.exp(-(entry[0][1]**2 - nearest**2) / (2 * 120**2)) for entry in pool_candidates]
        ranked = random.choices(pool_candidates, weights=weights, k=1)
    else:
        ranked = sorted(candidates.values(), key=lambda candidate: candidate[0])
    return [(row, {"pool":pool, "puzzle":rating, "rating":profile[pool]["rating"],
                   "target":target[pool], "samples":profile[pool]["samples"]})
            for _, row, pool, rating in ranked[:count]]

def position_key(fen):
    return " ".join(fen.split()[:4])

def practice_profile(c,day):
    rows=c.execute("""SELECT a.id,a.finished_at,a.correct,a.hints,t.source,t.phase,t.themes,t.fen,t.difficulty
      FROM training_attempts a JOIN training_items t ON t.id=a.item_id
      WHERE a.finished_at IS NOT NULL AND substr(a.finished_at,1,10)<=?
      ORDER BY a.finished_at,a.id""",(day.isoformat(),)).fetchall()
    seen=set();groups=defaultdict(lambda:{"novel":0,"unassisted":0,"repeat":0,"repeat_correct":0,"ratings":[]})
    for r in rows:
        key=position_key(r["fen"]);novel=key not in seen;seen.add(key)
        success=r["correct"]==1 and r["hints"]==0
        for theme in exercise_themes(json.loads(r["themes"]),r["source"]):
            group=groups[(theme,r["phase"],r["source"])]
            if novel:
                group["novel"]+=1;group["unassisted"]+=int(success)
                # Only external puzzle ratings from independently attempted
                # positions are comparable here. Never infer a player rating.
                if r["source"]=="lichess" and r["difficulty"] is not None:group["ratings"].append(r["difficulty"])
            else:group["repeat"]+=1;group["repeat_correct"]+=int(success)
    result=[]
    for (theme,phase,source),g in sorted(groups.items()):
        n=g["novel"];k=g["unassisted"]
        rate=k/n if n else None
        sufficient=n>=MIN_NOVEL
        target=None
        if source=="lichess" and sufficient and len(g["ratings"])>=MIN_NOVEL:
            base=median(g["ratings"])
            # Modest adjustment relative to attempted puzzle difficulty.
            target=round(max(400,min(3000,base+100 if rate>=.8 else base-100 if rate<.5 else base)))
        result.append({"theme":theme,"phase":phase,"source":source,"novel":n,"unassisted":k,"rate":rate,
                       "repeat":g["repeat"],"repeat_correct":g["repeat_correct"],"sufficient":sufficient,"target_difficulty":target})
    return result

def practice_signal(row,profiles):
    themes=exercise_themes(json.loads(row["themes"]),row["source"])
    match=[x for x in profiles if x["theme"] in themes and x["phase"]==row["phase"] and x["source"]==row["source"] and x["sufficient"]]
    if not match:return 0,["Amostra de prática insuficiente"]
    weakest=min(match,key=lambda x:(x["rate"],x["theme"]))
    boost=4*(1-weakest["rate"])
    reason=[f"{weakest['theme']}: {weakest['unassisted']}/{weakest['novel']} inéditos sem dicas"]
    targets=[x["target_difficulty"] for x in match if x["target_difficulty"] is not None]
    if row["source"]=="lichess" and row["difficulty"] is not None and targets:
        target=min(targets);distance=abs(row["difficulty"]-target)
        boost+=max(-2,2-distance/200)
        reason.append(f"Dificuldade de exercício alvo: {target}")
    return boost,reason
