"""Explicit local fair-play state. Event dates never activate the lock."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, StrictBool

from chessbuilder.db import connect


router = APIRouter(prefix="/api")


class Competition(BaseModel):
    active: StrictBool


@router.get("/competition")
def competition():
    with connect() as c:
        exists = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='competition_lock'").fetchone()
        active = exists and c.execute("SELECT 1 FROM competition_lock WHERE id=1").fetchone()
        return {"active": bool(active)}


@router.put("/competition")
def declare(body: Competition):
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS competition_lock(id INTEGER PRIMARY KEY CHECK(id=1))")
        if body.active:
            c.execute("INSERT OR IGNORE INTO competition_lock VALUES(1)")
        else:
            c.execute("DELETE FROM competition_lock WHERE id=1")
    return {"active": body.active}


def require_study_time(request: Request):
    # Profile, calendar, imports and queue management remain available.
    path = request.scope["route"].path
    if path.startswith(("/api/my-profile", "/api/import/", "/api/auto-sync")):
        return
    if path in ("/api/competition", "/api/health", "/api/accounts", "/api/profile",
                "/api/analysis/jobs", "/api/analysis/jobs/{job_id}/{action}", "/api/analysis/bulk",
                "/api/tournaments", "/api/tournaments/{tid}", "/api/tournaments/{tid}/rounds/{number}"):
        return
    if competition()["active"]:
        raise HTTPException(423, "Partida competitiva em curso. Retome o estudo após o encerramento.")
