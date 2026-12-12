from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from chessbuilder.db import connect, migrate

@asynccontextmanager
async def lifespan(app):
    migrate()
    from chessbuilder.daily_cleanup import purge_daily
    from chessbuilder.auto_sync import AutoSync
    purge_daily()
    auto_sync=AutoSync()
    from chessbuilder.engine import Worker
    from chessbuilder.history_setup import HistoricalSetup
    from chessbuilder.thematic_games import StudyIndexer
    from chessbuilder.book_batches import BookBatchWorker
    book_batches=BookBatchWorker()
    book_batches.start()
    study=StudyIndexer()
    study.start()
    worker=Worker()
    historical=HistoricalSetup()
    worker.start()
    historical.start()
    auto_sync.start()
    try:
        yield
    finally:
        auto_sync.stop()
        historical.stop()
        worker.stop()
        study.stop()
        book_batches.stop()

app = FastAPI(title="Chess Builder", lifespan=lifespan)

log = logging.getLogger(__name__)


def route_name(request: Request):
    return getattr(request.scope.get("route"), "path", "unknown")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    log.warning("%s %s returned %s: %r", request.method, route_name(request), exc.status_code, exc.detail,
                exc_info=exc.status_code >= 500)
    content = {"detail": "Não foi possível concluir a ação."}
    if exc.status_code == 422 and exc.detail in ("no_personal_games", "no_eligible_positions"):
        content["code"] = exc.detail
    return JSONResponse(content, status_code=exc.status_code, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    fields = [(error["loc"], error["type"]) for error in exc.errors()]
    log.warning("%s %s invalid fields: %s", request.method, route_name(request), fields)
    return JSONResponse({"detail": "Confira os dados informados."}, status_code=422)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    log.exception("%s %s failed", request.method, route_name(request))
    return JSONResponse({"detail": "Tente novamente em instantes."}, status_code=500)


@app.get("/api/health")
def health():
    with connect() as conn:
        return {"status":"ok","schema":conn.execute("PRAGMA user_version").fetchone()[0]}

@app.get("/api/profile")
def profile():
    with connect() as conn:
        return dict(conn.execute("SELECT * FROM profiles WHERE id=1").fetchone())

from chessbuilder.importer import router as import_router
app.include_router(import_router)

from chessbuilder.engine import router as engine_router
app.include_router(engine_router)

from chessbuilder.review import router as review_router
app.include_router(review_router)

from chessbuilder.dashboard import router as dashboard_router
app.include_router(dashboard_router)

from chessbuilder.training import router as training_router
app.include_router(training_router)

from chessbuilder.coach import router as coach_router
app.include_router(coach_router)

from chessbuilder.coach_curriculum import router as coach_curriculum_router
app.include_router(coach_curriculum_router)

from chessbuilder.endgames import router as endgame_router
app.include_router(endgame_router)

from chessbuilder.repertoire import router as repertoire_router
app.include_router(repertoire_router)

from chessbuilder.repetition import router as repetition_router
app.include_router(repetition_router)

from chessbuilder.historical import router as historical_router
app.include_router(historical_router)

from chessbuilder.books import router as book_router
app.include_router(book_router)

from chessbuilder.book_batches import router as book_batch_router
app.include_router(book_batch_router)

from chessbuilder.bots import router as bot_router
app.include_router(bot_router)

from chessbuilder.tournaments import router as tournament_router
app.include_router(tournament_router)

from chessbuilder.goals import router as goals_router
app.include_router(goals_router)

from chessbuilder.explanations import router as explanation_router
app.include_router(explanation_router)

from chessbuilder.time_management import router as time_router
app.include_router(time_router)

from chessbuilder.explore import router as explore_router
app.include_router(explore_router)

from chessbuilder.diagrams import router as diagram_router
app.include_router(diagram_router)

from chessbuilder.champions import router as champions_router
app.include_router(champions_router)

from chessbuilder.history_setup import router as history_setup_router
app.include_router(history_setup_router)

from chessbuilder.chess_results import router as chess_results_router
app.include_router(chess_results_router)

from chessbuilder.opening_catalog import router as opening_catalog_router
app.include_router(opening_catalog_router)

from chessbuilder.bibliography import router as bibliography_router
app.include_router(bibliography_router)

from chessbuilder.explorer import router as explorer_router
app.include_router(explorer_router)

from chessbuilder.my_profile import router as my_profile_router
app.include_router(my_profile_router)

from chessbuilder.auto_sync import router as auto_sync_router
app.include_router(auto_sync_router)

from chessbuilder.events import router as events_router
app.include_router(events_router)
