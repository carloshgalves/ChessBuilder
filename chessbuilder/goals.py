"""Player-defined goals with current ratings from connected platforms."""
from datetime import date
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from chessbuilder.account_ratings import GOAL_ACCOUNT, automatic_rating
from chessbuilder.db import connect
from chessbuilder.training import now

router = APIRouter(prefix="/api/goals")

class Goal(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    system: str = Field(pattern=r"^(chess.com|lichess|fide|cbx|other)$")
    category: str = Field(pattern=r"^(rapid|blitz|bullet|classical|puzzles)$")
    target: int = Field(ge=1, le=4000)
    baseline: int | None = Field(default=None, ge=1, le=4000)
    current: int | None = Field(default=None, ge=1, le=4000)
    deadline: date | None = None
    tournament_id: int | None = None
    account_id: int | None = None

GOALS = f"""SELECT g.*, a.id AS linked_account_id, a.username AS account_username,
    r.rating AS synced_rating FROM training_goals g
    LEFT JOIN accounts a ON a.id={GOAL_ACCOUNT}
    LEFT JOIN account_ratings r ON r.account_id=a.id AND r.category=g.category"""

def present(row):
    g = dict(row)
    synced = g.pop("synced_rating")
    if not automatic_rating(g["system"], g["category"]):
        synced = None
        g["account_username"] = g["linked_account_id"] = None
    g["manual_current"] = g["current"]
    g["rating_source"] = "platform" if synced is not None else "manual"
    if synced is not None:
        g["current"] = synced
    baseline, current, target = g['baseline'], g['current'], g['target']
    g['progress'] = None if baseline is None or current is None or target <= baseline else max(0, min(1, (current-baseline)/(target-baseline)))
    g['achieved'] = current is not None and current >= target
    return g

@router.get('')
def list_goals(tournament_id: int | None = None):
    with connect() as c:
        rows = c.execute(GOALS+' WHERE (? IS NULL OR g.tournament_id=?) ORDER BY g.id DESC', (tournament_id, tournament_id)).fetchall()
        return [present(r) for r in rows]

def save_goal(body: Goal, goal_id: int | None = None):
    if not body.name.strip():
        raise HTTPException(422, 'Informe o nome da meta')
    with connect() as c:
        if body.tournament_id is not None and not c.execute('SELECT 1 FROM tournaments WHERE id=?', (body.tournament_id,)).fetchone():
            raise HTTPException(422, 'Torneio não encontrado')
        account = body.account_id
        baseline = body.baseline
        if automatic_rating(body.system, body.category):
            accounts = [r[0] for r in c.execute('SELECT id FROM accounts WHERE source=?', (body.system,))]
            if account is not None and account not in accounts:
                raise HTTPException(422, 'Conta incompatível com o sistema da meta')
            if account is None and len(accounts) == 1:
                account = accounts[0]
            if baseline is None and account is not None:
                rating = c.execute('SELECT rating FROM account_ratings WHERE account_id=? AND category=?', (account, body.category)).fetchone()
                if rating:
                    baseline = body.current or rating[0]
        elif account is not None:
            raise HTTPException(422, 'Esta modalidade usa rating manual')
        vals = (body.name.strip(), body.system, body.category, body.target, baseline, body.current,
                body.deadline.isoformat() if body.deadline else None, body.tournament_id, account)
        if goal_id is None:
            goal_id = c.execute('INSERT INTO training_goals(name,system,category,target,baseline,current,deadline,tournament_id,account_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)', (*vals, now())).lastrowid
        elif not c.execute('UPDATE training_goals SET name=?,system=?,category=?,target=?,baseline=?,current=?,deadline=?,tournament_id=?,account_id=? WHERE id=?', (*vals,goal_id)).rowcount:
            raise HTTPException(404, 'Meta não encontrada')
        return present(c.execute(GOALS+' WHERE g.id=?', (goal_id,)).fetchone())

@router.post('')
def create_goal(body: Goal):
    return save_goal(body)

@router.put('/{goal_id}')
def update_goal(goal_id: int, body: Goal):
    return save_goal(body, goal_id)

@router.delete('/{goal_id}')
def delete_goal(goal_id: int):
    with connect() as c:
        if not c.execute('DELETE FROM training_goals WHERE id=?', (goal_id,)).rowcount:
            raise HTTPException(404, 'Meta não encontrada')
    return {'deleted': True}
