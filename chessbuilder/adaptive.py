"""Conservative practice signals; no inferred human Elo or causal transfer."""
import json
from collections import defaultdict
from datetime import date
from statistics import median
from typing import Literal
from chessbuilder.study_themes import exercise_themes

MIN_NOVEL=8
DifficultyMode=Literal["off","easy","normal","hard"]
OFFSETS={"easy":200,"normal":100,"hard":0}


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


def difficulty_profile(c):
    """Rebuild the estimate from completed first attempts in chronological order."""
    pools={"lichess":{"rating":1500.0,"samples":0},"local":{"rating":1250.0,"samples":0}}
    seen=set()
    rows=c.execute("""SELECT a.correct,a.hints,t.fen,t.source,t.difficulty,t.solution,t.phase
        FROM training_attempts a JOIN training_items t ON t.id=a.item_id
        WHERE a.correct IS NOT NULL AND a.finished_at IS NOT NULL
        ORDER BY a.finished_at,a.id""")
    for r in rows:
        pool,difficulty=exercise_difficulty(r)
        key=pool,position_key(r["fen"])
        if key in seen:continue
        seen.add(key)
        profile=pools[pool]
        expected=1/(1+10**((difficulty-profile["rating"])/400))
        outcome=int(r["correct"]==1 and r["hints"]==0)
        step=64 if profile["samples"]<12 else 32
        profile["rating"]=min(3500,max(400,profile["rating"]+step*(outcome-expected)))
        profile["samples"]+=1
    return {pool:{"rating":round(p["rating"]),"samples":p["samples"]} for pool,p in pools.items()}


def adaptive_selection(c,rows,mode,count,excluded_ids):
    profile=difficulty_profile(c)
    target={pool:max(400,p["rating"]-OFFSETS[mode]) for pool,p in profile.items()}
    excluded=set(excluded_ids)
    used_positions={position_key(r[0]) for r in c.execute(
        "SELECT fen FROM training_items WHERE id IN (SELECT value FROM json_each(?))",(json.dumps(excluded_ids),)
    )}
    ranked=[]
    for row in rows:
        key=position_key(row["fen"])
        if row["id"] in excluded or key in used_positions:continue
        pool,difficulty=exercise_difficulty(row)
        ranked.append((row,pool,difficulty,key))
    ranked.sort(key=lambda item:(item[0]["attempted"],abs(item[2]-target[item[1]]),-item[0]["id"]))
    selected=[]
    for row,pool,difficulty,key in ranked:
        if key in used_positions:continue
        used_positions.add(key)
        selected.append((row,{"pool":pool,"puzzle":difficulty,"target":target[pool],"samples":profile[pool]["samples"]}))
        if len(selected)==count:break
    return selected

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
