"""Competence metrics and deterministic local training plans."""
import json
import math
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
import chess
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field
from typing import Literal
from chessbuilder.db import connect
from chessbuilder.review import select_job,get_analyses,filters,mean,metrics
from chessbuilder.tactics import phase
from chessbuilder.game_diagnosis import CRITICAL_LOSS,analysed_move,exposed_themes,game_findings,group_errors,opening_context,played_reply,theme_outcomes
from chessbuilder.performance_timeline import Interval,calendar_window,query_bounds,timeline
from chessbuilder.study_themes import exercise_themes
from chessbuilder.training import attempt_stats,eligible_sql,now,public_item

router=APIRouter(prefix="/api/coach")
VERSION="coach-v3"
from chessbuilder.adaptive import practice_profile,practice_signal,position_key
MIN_SAMPLE=8

def wilson(fail,n):
    if not n:return None
    p=fail/n;z=1.96;den=1+z*z/n
    mid=(p+z*z/(2*n))/den
    radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [round(max(0,mid-radius),4),round(min(1,mid+radius),4)]

def game_observations(c,games,*,errors=None,opponent_rows=None,only_analysed=False):
    rows=[]
    coverage={"personal_games":len(games),"analysed_games":0,"own_plies":0,"analysed_plies":0,"witnessed_plies":0}
    for g in games:
        analyses=get_analyses(c,select_job(c,g["id"]))
        if only_analysed and not analyses:continue
        if analyses:coverage["analysed_games"]+=1
        board=chess.Board(g["initial_fen"])
        moves=c.execute("SELECT ply,uci,san FROM moves WHERE game_id=? ORDER BY ply",(g["id"],)).fetchall()
        openings=opening_context(board,[move["uci"] for move in moves]) if analyses else {}
        for i,r in enumerate(moves):
            move=chess.Move.from_uci(r["uci"])
            color="white" if board.turn else "black"
            own=color==g["player_color"]
            if own:coverage["own_plies"]+=1
            payload=analyses.get(r["ply"])
            score=analysed_move(payload,r["uci"],color)
            if score and (own or opponent_rows is not None or errors is not None and score["win_loss"]>=CRITICAL_LOSS):
                current_phase=phase(board)
                findings=game_findings(board,move,payload,score["win_loss"],current_phase,r["ply"],openings)
                row={
                    "game_id":g["id"],"ply":r["ply"],"date":g["played_at"],"speed":g["speed"],"phase":current_phase,
                    "perspective":"own" if own else "opponent",
                    "move_number":board.fullmove_number,"san":r["san"],"color":color,
                    "opponent":g["black" if g["player_color"]=="white" else "white"],
                    "loss":score["win_loss"],"cp_loss":score["cp_loss"],"expected_loss":score["expected_score_loss"],"findings":findings,
                }
                if own:
                    rows.append(row)
                    coverage["analysed_plies"]+=1
                    coverage["witnessed_plies"]+=bool(findings)
                elif opponent_rows is not None:
                    opponent_rows.append(row)
                if errors is not None and (themes:=exposed_themes(findings)):
                    following=moves[i+1] if i+1<len(moves) else None
                    response,outcome=played_reply(board,move,score,following,analyses)
                    errors.append((row,"own" if own else "opponent",themes,response,outcome))
            board.push(move)
    return rows,coverage

def centipawn_summary(rows):
    losses=[r["cp_loss"] for r in rows if r.get("cp_loss") is not None]
    return {"mean_loss_cp":mean(losses),"cp_loss_samples":len(losses)}

def aggregate(rows,reference_day=None,*,include_positions=False):
    groups=defaultdict(list)
    if reference_day is None:
        dated=[date.fromisoformat(r["date"][:10]) for r in rows if r.get("date")]
        reference_day=max(dated) if dated else None
    for r in rows:
        for theme,correct in theme_outcomes(r["findings"]).items():
            groups[(theme,r["phase"],r["speed"] or "unknown")].append((r,not correct))
    result=[]
    for (theme,ph,speed),samples in groups.items():
        failures=[r for r,f in samples if f]
        n=len(samples);k=len(failures);interval=wilson(k,n)
        severity=sum(r["loss"] for r in failures)/k if k else 0
        expected=[r["expected_loss"] for r in failures if r["expected_loss"] is not None]
        games=len({r["game_id"] for r in failures})
        # Shrink small samples; opportunity-weighted loss is a priority index, not predicted rating gain.
        recent_weight=sum(2**(-max(0,(reference_day-date.fromisoformat(r["date"][:10])).days)/30) if reference_day and r.get("date") else 0.5 for r in failures)/k if k else 0
        priority=(k+1)/(n+4)*severity*math.log1p(games)*recent_weight
        summary={
            "theme":theme,"phase":ph,"speed":speed,"opportunities":n,"failures":k,"successes":n-k,
            "failure_rate":round(k/n,4),"interval":interval,"confidence":"limited" if n<MIN_SAMPLE else "observed",
            "mean_loss_pp":round(severity,2),**centipawn_summary(failures),
            "expected_score_loss":round(sum(expected)/len(expected),4) if expected else None,
            "expected_samples":len(expected),"distinct_error_games":games,"priority":round(priority,3),
            "recency_weight":round(recent_weight,3),
            "examples":[{"game_id":r["game_id"],"ply":r["ply"]} for r in sorted(failures,key=lambda r:-r["loss"])[:5]],
        }
        if include_positions:
            fields=("game_id","ply","move_number","san","color","opponent","cp_loss")
            summary["positions"]=[{**{key:r[key] for key in fields},"failed":failed,"perspective":r.get("perspective","own")} for r,failed in samples]
        result.append(summary)
    return sorted(result,key=lambda r:(-r["priority"],r["theme"],r["phase"],r["speed"]))

def phase_summary(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r["phase"],r["speed"] or "unknown")].append(r)
    return [{
        "phase":ph,"speed":sp,"analysed":len(v),"mean_loss_pp":round(sum(r["loss"] for r in v)/len(v),2),
        "critical":sum(r["loss"]>=10 for r in v),**centipawn_summary(v),
    } for (ph,sp),v in sorted(groups.items())]

def competitive_transfer(c,rows):
    """Descriptive before/after exposure cohorts, never a causal estimate."""
    practice=c.execute("""SELECT a.finished_at,t.themes,t.game_id,t.source,t.phase FROM training_attempts a
        JOIN training_items t ON t.id=a.item_id
        WHERE a.correct=1 AND a.hints=0 AND a.finished_at IS NOT NULL
        ORDER BY a.finished_at,a.id""").fetchall()
    first={};source_games=defaultdict(set)
    for p in practice:
        when=date.fromisoformat(p["finished_at"][:10])
        for theme in exercise_themes(json.loads(p["themes"]),p["source"]):
            key=(theme,p["phase"])
            if key not in first:first[key]=when
            if p["game_id"] is not None:source_games[theme].add(p["game_id"])
    cohorts=defaultdict(lambda:{"before":[],"after":[]})
    seen=set()
    for row in rows:
        if not row.get("date"):continue
        played=date.fromisoformat(row["date"][:10])
        by_theme=defaultdict(list)
        for f in row["findings"]:by_theme[f["theme"]].append(f)
        for theme,findings in by_theme.items():
            key=(theme,row["phase"])
            if key not in first or row["game_id"] in source_games[theme]:continue
            witness=(row["game_id"],row.get("ply"),theme)
            if witness in seen:continue
            seen.add(witness)
            delta=(played-first[key]).days
            if not delta or abs(delta)>30:continue
            bucket="before" if delta<0 else "after"
            cohorts[(theme,row["phase"],row["speed"] or "unknown")][bucket].append((row["game_id"],any(f["kind"] in ("allowed","missed") for f in findings)))
    result=[]
    for (theme,ph,speed),cohort in sorted(cohorts.items()):
        before,after=cohort["before"],cohort["after"]
        if not before or not after:continue
        rates=[];counts=[];failures=[]
        for samples in (before,after):
            per_game=defaultdict(list)
            for gid,failed in samples:per_game[gid].append(failed)
            rates.append(sum(sum(v)/len(v) for v in per_game.values())/len(per_game))
            counts.append(len(per_game));failures.append(sum(f for _,f in samples))
        # Independent units are games, not moves. Hoeffding's bounded-means
        # interval is conservative and avoids pretending correlated plies are trials.
        delta=rates[1]-rates[0]
        radius=math.sqrt(math.log(40)/2*(1/counts[0]+1/counts[1]))
        bounds=[max(-1,delta-radius),min(1,delta+radius)]
        sufficient=min(len(before),len(after),*counts)>=MIN_SAMPLE
        evidence="insufficient" if not sufficient else "improving" if bounds[1]<0 else "worsening" if bounds[0]>0 else "inconclusive"
        result.append({"theme":theme,"phase":ph,"speed":speed,"before_n":len(before),"after_n":len(after),
            "before_rate":failures[0]/len(before),"after_rate":failures[1]/len(after),
            "before_interval":wilson(failures[0],len(before)),"after_interval":wilson(failures[1],len(after)),
            "before_games":counts[0],"after_games":counts[1],"before_game_rate":rates[0],"after_game_rate":rates[1],
            "game_rate_change_interval":bounds,"evidence":evidence,
            "confidence":"observed" if sufficient else "limited","first_practice":first[(theme,ph)].isoformat()})
    return result

def read_games(c,speed,start,end,limit,offset=0):
    where,args=filters(speed=None if speed=="rapid_blitz" else speed,start=start,end=end)
    if speed=="rapid_blitz":where+=(" AND " if where else " WHERE ")+"g.speed IN ('rapid','blitz')"
    return c.execute("SELECT g.* FROM games g"+where+(" AND " if where else " WHERE ")+"g.player_color IS NOT NULL ORDER BY g.played_at DESC,g.id DESC LIMIT ? OFFSET ?",(*args,limit,offset)).fetchall()

def comparison(current,previous,last,previous_day,include_positions):
    competencies=aggregate(current,last,include_positions=include_positions)
    old=aggregate(previous,previous_day)
    old_by={(r["theme"],r["phase"],r["speed"]):r for r in old}
    changes=[]
    for r in competencies:
        p=old_by.get((r["theme"],r["phase"],r["speed"]))
        if p and min(p["opportunities"],r["opportunities"])>=MIN_SAMPLE:
            changes.append({
                "theme":r["theme"],"phase":r["phase"],"speed":r["speed"],
                "current_n":r["opportunities"],"previous_n":p["opportunities"],
                "current_rate":r["failure_rate"],"previous_rate":p["failure_rate"],
                "failure_rate_change":round(r["failure_rate"]-p["failure_rate"],4),
            })
    return {"competencies":competencies,"phases":phase_summary(current),"previous_phases":phase_summary(previous),
            "changes":changes,"strengths":[r for r in competencies if r["confidence"]=="observed" and r["interval"][1]<=0.35],
            "weaknesses":[r for r in competencies if r["confidence"]=="observed" and r["interval"][0]>=0.25]}

@router.get("/report")
def report(speed:str|None=None,days:int=Query(30,ge=1,le=3650),limit:int=Query(100,ge=1,le=1000),end:str|None=None,mode:str="period",include_positions:bool=False,include_practice:bool=True):
    try: last=date.fromisoformat(end) if end else datetime.now(timezone.utc).date()
    except ValueError:raise HTTPException(422,"Data inválida")
    if mode not in ("period","latest"):raise HTTPException(422,"Modo inválido")
    start=last-timedelta(days=days-1);previous_end=start-timedelta(days=1);previous_start=previous_end-timedelta(days=days-1)
    errors=[] if include_positions else None
    rivals=[] if include_positions else None
    previous_rivals=[] if include_positions else None
    with connect() as c:
        c.execute("BEGIN")
        if mode=="latest":
            selected=read_games(c,speed,None,last.isoformat(),limit)
            prior=read_games(c,speed,None,last.isoformat(),limit,offset=limit)
        else:
            selected=read_games(c,speed,start.isoformat(),last.isoformat(),limit)
            prior=read_games(c,speed,previous_start.isoformat(),previous_end.isoformat(),limit)
        current,coverage=game_observations(c,selected,errors=errors,opponent_rows=rivals)
        previous,previous_coverage=game_observations(c,prior,opponent_rows=previous_rivals)
        previous_day=previous_end if mode=="period" else None
        result={"version":VERSION,"period":{"mode":mode,"start":start.isoformat() if mode=="period" else None,
                "end":last.isoformat(),"limit":limit,"speed":speed},"coverage":coverage,"previous_coverage":previous_coverage,
                **comparison(current,previous,last,previous_day,include_positions),
                "error_groups":group_errors(errors) if errors is not None else [],"transfer":competitive_transfer(c,current+previous)}
        if rivals is not None:
            result["opponents"]=comparison(rivals,previous_rivals,last,previous_day,True)
        if include_practice:
            result.update(practice=attempt_stats(c),adaptive_practice=practice_profile(c,last))
        return result

@router.get("/timeline")
def game_timeline(interval:Interval="month",periods:int=Query(12,ge=2,le=60),end:date|None=None,tz:str="UTC",speed:str|None=None):
    window=calendar_window(interval,periods,end,tz)
    with connect() as c:
        c.execute("BEGIN")
        # Date padding covers games whose UTC day differs from the local day.
        games=c.execute("""SELECT id,initial_fen,white,black,player_color,speed,played_at FROM games g
            WHERE g.player_color IS NOT NULL AND g.played_at>=? AND g.played_at<?
            AND (? IS NULL OR g.speed=?)
            AND EXISTS(SELECT 1 FROM jobs j JOIN move_analysis a ON a.job_id=j.id WHERE j.game_id=g.id)
            ORDER BY g.played_at,g.id""",
            (*query_bounds(window),speed,speed)).fetchall()
        rivals=[]
        own,_=game_observations(c,games,opponent_rows=rivals,only_analysed=True)
    return timeline(window,(
        (row["date"],row["perspective"],theme,row["phase"],row["speed"] or "unknown",correct)
        for rows in (own,rivals) for row in rows for theme,correct in theme_outcomes(row["findings"]).items()
    ))

class PlanRequest(BaseModel):
    focus_theme:str|None=Field(default=None,max_length=80)
    level:Literal["beginner","intermediate","advanced","master"]="intermediate"
    practice_mode:Literal["deliberate","review","mixed"]="deliberate"
    minutes:int=Field(default=20,ge=5,le=180)
    speed:str|None=None
    goal:str=Field(default="general",pattern="^(general|tactics|defense|conversion|calculation)$")
    day:str|None=None
    mode:str=Field(default="period",pattern="^(period|latest)$")
    limit:int=Field(default=100,ge=1,le=1000)
    days:int=Field(default=30,ge=1,le=3650)

def select_plan(c,body,day):
    games=read_games(c,body.speed,None if body.mode=="latest" else (day-timedelta(days=body.days-1)).isoformat(),day.isoformat(),body.limit)
    current,coverage=game_observations(c,games)
    selected_ids={g["id"] for g in games}
    opening_advice=[]
    game_map={g["id"]:g for g in games}
    opening_groups=defaultdict(list)
    for row in current:
        if row["phase"]=="opening" and row["loss"]>=10:
            g=game_map[row["game_id"]];opening_groups[(g["opening"] or g["eco"] or "Abertura não identificada",g["player_color"])].append(row)
    for (name,color),errors in sorted(opening_groups.items(),key=lambda x:-sum(r["loss"] for r in x[1]))[:3]:
        ex=max(errors,key=lambda x:x["loss"]);gid=ex["game_id"];ply=ex["ply"]
        g=game_map[gid];fen=g["initial_fen"] if ply==1 else c.execute("SELECT fen_after FROM moves WHERE game_id=? AND ply=?",(gid,ply-1)).fetchone()[0]
        prefix=" ".join(fen.split()[:4]);masters=c.execute("""SELECT g.id,g.white,g.black,m.ply FROM moves m JOIN games g ON g.id=m.game_id WHERE g.source=\'historical\' AND m.fen_after>=? AND m.fen_after<? ORDER BY g.played_at DESC LIMIT 3""",(prefix+" ",prefix+"!")).fetchall()
        opening_advice.append({"opening":name,"color":color,"errors":len(errors),"games":len({r["game_id"] for r in errors}),"example":{"game_id":gid,"ply":ply},"masters":[dict(r) for r in masters]})
    priorities=aggregate(current,day)
    priority=defaultdict(float)
    for r in priorities:
        key=(r["theme"],r["phase"])
        priority[key]=max(priority[key],r["priority"])
    profiles=practice_profile(c,day)
    seen_practice={position_key(r[0]) for r in c.execute("""SELECT DISTINCT t.fen FROM training_attempts a JOIN training_items t ON t.id=a.item_id WHERE a.finished_at IS NOT NULL AND substr(a.finished_at,1,10)<=?""",(day.isoformat(),))}
    from chessbuilder.repetition import sync_reviews
    sync_reviews(c)
    candidates=c.execute("""SELECT t.*,g.speed AS game_speed,s.due_at AS scheduled_due,
        (SELECT COUNT(*) FROM training_attempts a WHERE a.item_id=t.id AND a.finished_at IS NOT NULL) AS attempted,
        (SELECT MAX(a.finished_at) FROM training_attempts a WHERE a.item_id=t.id AND a.finished_at IS NOT NULL) AS last_attempt,
        (SELECT a.correct FROM training_attempts a WHERE a.item_id=t.id AND a.finished_at IS NOT NULL ORDER BY a.finished_at DESC,a.id DESC LIMIT 1) AS last_correct
        FROM training_items t LEFT JOIN games g ON g.id=t.game_id LEFT JOIN review_schedule s ON s.item_id=t.id WHERE """+eligible_sql()+""" AND (? IS NULL OR t.source IN ('lichess','endgame','opening','historical','book') OR g.speed=? OR (?='rapid_blitz' AND g.speed IN ('rapid','blitz'))) ORDER BY t.id""",(body.speed,body.speed,body.speed)).fetchall()
    from chessbuilder.coach_matching import prepare_matches
    from chessbuilder.adaptive import exercise_difficulty
    matcher=prepare_matches(c,current)
    matches={}
    ranking=[]
    for r in candidates:
        if body.mode=="latest" and r["source"]=="personal" and r["game_id"] not in selected_ids:continue
        themes=sorted(exercise_themes(json.loads(r["themes"]),r["source"]));minutes=8 if r["source"]=="endgame" else 4 if r["kind"] in ("calculation","conversion") else 3
        if body.level in ("advanced","master") and r["kind"] in ("calculation","conversion"):
            minutes=min(body.minutes,6 if body.level=="advanced" else 10)
        last=date.fromisoformat(r["last_attempt"][:10]) if r["last_attempt"] else None
        due=bool(r["scheduled_due"] and r["scheduled_due"][:10]<=day.isoformat()) if r["scheduled_due"] else bool(last and (day-last).days>=(3 if r["last_correct"] else 1))
        if last and not due:continue
        # A duplicate position from a different source is not novel practice.
        if not last and position_key(r["fen"]) in seen_practice:continue
        goal_match=body.goal=="general" or body.goal=="tactics" and any(t!="unclassified" for t in themes) or body.goal==r["kind"]
        weakness=max([priority[(t,r["phase"])] for t in themes] or [0])
        if body.mode=="latest" and weakness<=0 and r["source"]!="personal" and body.practice_mode!="mixed" and not due:continue
        practice,reasons=practice_signal(r,profiles)
        if weakness>0:reasons.insert(0,"Prioridade competitiva observada na fase "+r["phase"])
        if due:reasons.insert(0,"Revisão programada")
        if not last and r["source"]=="lichess" and weakness>0:
            practice+=2;reasons.append("Posição externa para praticar o tema")
        match=matcher(r,themes)
        if match:
            matches[r["id"]]=match
            reasons.append(f"Posição semelhante à partida {match['game_id']}, meio-lance {match['ply']}")
        focused=body.focus_theme in themes if body.focus_theme else False
        sufficient=any(p["sufficient"] and p["source"]==r["source"] and p["phase"]==r["phase"] and p["theme"] in themes for p in profiles)
        prior=0
        if not sufficient:
            pool,difficulty=exercise_difficulty(r)
            target={"beginner":1000,"intermediate":1500,"advanced":2000,"master":2400}[body.level]
            prior=max(-6,2-abs(difficulty-target)/200)
            reasons.append("Dificuldade inicial pelo nível informado; ajustar após prática suficiente")
        if focused:reasons.append("Tema prioritário do ciclo")
        score=min(20,weakness)+(8 if due else 3)+(4 if goal_match else 0)+practice+prior+(6*match["score"] if match else 0)+(8 if focused else 0)
        if body.practice_mode=="review" and due:score+=15
        if body.practice_mode=="mixed" and not last:score+=8
        ranking.append((r,minutes,score,due,themes,reasons))
    selected=[];remaining=body.minutes;used=defaultdict(int);seen_positions=set()
    while ranking:
        affordable=[x for x in ranking if x[1]<=remaining and " ".join(x[0]["fen"].split()[:4]) not in seen_positions]
        if not affordable:break
        # Prioritize at least one due review when one fits; afterwards rank
        # by evidence and diversity rather than spending the entire plan on repetitions.
        due_first=[x for x in affordable if x[3]] if not selected and body.practice_mode!="mixed" else []
        if body.practice_mode=="mixed":
            affordable=[x for x in affordable if not x[0]["last_attempt"]] or affordable
        best=max(due_first or affordable,key=lambda x:(x[2]-2*max([used[t] for t in x[4]] or [0]),-x[0]["id"]))
        ranking.remove(best);r,m,score,due,themes,reasons=best
        seen_positions.add(" ".join(r["fen"].split()[:4]))
        selected.append({"item_id":r["id"],"minutes":m,"reason":"review_due" if due else "new_practice","themes":themes,"priority":round(score,2),"reasons":reasons,"phase":r["phase"],"source":r["source"],"difficulty":r["difficulty"],"match":matches.get(r["id"])})
        for t in themes:used[t]+=1
        remaining-=m
    return {"version":VERSION,"scope":{"mode":body.mode,"limit":body.limit,"speed":body.speed,"game_ids":sorted(selected_ids)},"coverage":coverage,"opening_advice":opening_advice,"goal":body.goal,"focus_theme":body.focus_theme,"level":body.level,"practice_mode":body.practice_mode,"minutes":body.minutes,"allocated":body.minutes-remaining,"unallocated":remaining,"items":selected,"roadmap":[{"theme":r["theme"],"phase":r["phase"],"speed":r["speed"],"priority":r["priority"],"opportunities":r["opportunities"],"examples":r["examples"]} for r in priorities[:5]]}

def session_state(c,sid):
    s=c.execute("SELECT * FROM coach_sessions WHERE id=?",(sid,)).fetchone()
    if not s:raise HTTPException(404,"Sessão não encontrada")
    rows=c.execute("""SELECT si.*,a.status,a.correct,a.hints,t.active,t.source,t.kind FROM coach_session_items si JOIN training_items t ON t.id=si.item_id LEFT JOIN training_attempts a ON a.id=si.attempt_id WHERE si.session_id=? ORDER BY si.ordinal""",(sid,)).fetchall()
    retired=sum(not r["active"] and r["attempt_id"] is None for r in rows)
    return {"id":sid,"day":s["day"],"completed_at":s["completed_at"],"plan":json.loads(s["plan"]),"items":[dict(r) for r in rows],"completed_items":sum(r["status"] in ("passed","failed","abandoned") for r in rows),"retired_items":retired}

@router.post("/sessions")
def create_session(body:PlanRequest):
    try:day=date.fromisoformat(body.day) if body.day else datetime.now(timezone.utc).date()
    except ValueError:raise HTTPException(422,"Data inválida")
    stored_goal=body.goal if body.mode=="period" and body.limit==100 and body.days==30 else f"{body.goal}:{body.mode}:{body.limit}:{body.days}"
    if body.focus_theme or body.level!="intermediate" or body.practice_mode!="deliberate":
        stored_goal+=":"+json.dumps([body.focus_theme,body.level,body.practice_mode],separators=(",",":"))
    if body.mode=="latest":
        from chessbuilder.training import generate,Generate
        with connect() as gc:ids=[g["id"] for g in read_games(gc,body.speed,None,day.isoformat(),body.limit)]
        generate(Generate(game_ids=ids,limit=body.limit))
        # A distinct recent window must not silently reuse an older plan.
        import hashlib
        stored_goal+=":"+hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:12]
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT id FROM coach_sessions WHERE day=? AND minutes=? AND speed IS ? AND goal=?",(day.isoformat(),body.minutes,body.speed,stored_goal)).fetchone()
        if row:
            existing=session_state(c,row["id"])
            # An empty or wholly unstarted obsolete plan can be rebuilt.
            if existing["completed_at"] or any(x["attempt_id"] for x in existing["items"]):return existing
            sid=row["id"]
            c.execute("DELETE FROM coach_session_items WHERE session_id=?",(sid,))
            plan=select_plan(c,body,day)
            c.execute("UPDATE coach_sessions SET plan=? WHERE id=?",(json.dumps(plan),sid))
        else:
            plan=select_plan(c,body,day)
            sid=c.execute("INSERT INTO coach_sessions(day,minutes,speed,goal,plan,created_at) VALUES(?,?,?,?,?,?)",(day.isoformat(),body.minutes,body.speed,stored_goal,json.dumps(plan),now())).lastrowid
        for i,x in enumerate(plan["items"]):c.execute("INSERT INTO coach_session_items(session_id,item_id,ordinal,minutes) VALUES(?,?,?,?)",(sid,x["item_id"],i,x["minutes"]))
        return session_state(c,sid)

@router.get("/sessions/{sid}")
def get_session(sid:int):
    with connect() as c:return session_state(c,sid)

@router.post("/sessions/{sid}/items/{item_id}/start")
def start_session_item(sid:int,item_id:int):
    from chessbuilder.training import state
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        r=c.execute("SELECT si.*,s.completed_at FROM coach_session_items si JOIN coach_sessions s ON s.id=si.session_id WHERE si.session_id=? AND si.item_id=?",(sid,item_id)).fetchone()
        if not r:raise HTTPException(404,"Item de sessão não encontrado")
        t=c.execute("SELECT * FROM training_items WHERE id=?",(item_id,)).fetchone()
        if r["attempt_id"]:
            a=c.execute("SELECT * FROM training_attempts WHERE id=?",(r["attempt_id"],)).fetchone()
            return state(a,t,conn=c)
        if r["completed_at"] or not t["active"]:raise HTTPException(409,"Exercício indisponível")
        aid=c.execute("INSERT INTO training_attempts(item_id,started_at) VALUES(?,?)",(item_id,now())).lastrowid
        c.execute("UPDATE coach_session_items SET attempt_id=? WHERE session_id=? AND item_id=?",(aid,sid,item_id))
        a=c.execute("SELECT * FROM training_attempts WHERE id=?",(aid,)).fetchone()
        return state(a,t,conn=c)

@router.post("/sessions/{sid}/complete")
def complete_session(sid:int):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        result=session_state(c,sid)
        if not result["completed_items"] or result["completed_items"]+result["retired_items"]!=len(result["items"]):raise HTTPException(409,"Conclua os exercícios da sessão")
        c.execute("UPDATE coach_sessions SET completed_at=COALESCE(completed_at,?) WHERE id=?",(now(),sid))
        return session_state(c,sid)

@router.get("/adherence")
def adherence():
    with connect() as c:
        total,finished=c.execute("SELECT COUNT(*),COUNT(completed_at) FROM coach_sessions").fetchone()
        rows=c.execute("SELECT day,COUNT(*) AS planned,COUNT(completed_at) AS finished FROM coach_sessions GROUP BY day ORDER BY day DESC LIMIT 30").fetchall()
        planned,attempted,retired=c.execute("""SELECT COUNT(*),SUM(CASE WHEN a.finished_at IS NOT NULL THEN 1 ELSE 0 END),SUM(CASE WHEN t.active=0 AND si.attempt_id IS NULL THEN 1 ELSE 0 END) FROM coach_session_items si JOIN training_items t ON t.id=si.item_id LEFT JOIN training_attempts a ON a.id=si.attempt_id""").fetchone()
        return {"sessions":total,"completed":finished,"days":[dict(r) for r in rows],"planned_items":planned,"attempted_items":attempted or 0,"retired_items":retired or 0}
