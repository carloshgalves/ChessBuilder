"""Persist book exercise batches and publish them as fixed review collections."""
import io
import json
import logging
import threading
from typing import Literal

import chess
import chess.pgn
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from chessbuilder import books, diagrams
from chessbuilder.db import connect
from chessbuilder.training import now

router = APIRouter(prefix="/api/books")
log = logging.getLogger(__name__)


class Batch(BaseModel):
    candidate_id: int | None = Field(default=None, ge=1)
    first_page: int | None = Field(default=None, ge=1)
    last_page: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=120)


def batch_data(row, *, internal=False):
    errors = json.loads(row["errors"])
    if not internal:
        errors = [{"page": issue["page"], "message": "Confirme o lado a jogar e revise o diagrama."} for issue in errors]
    return {**dict(row), "item_ids": json.loads(row["item_ids"]), "errors": errors}


@router.post("/{mid}/batches")
def create_batch(mid: int, body: Batch):
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        book = books.material(c, mid)
        name = body.name.strip()
        if not name:
            raise HTTPException(422, "Informe o nome da coleção")
        if body.candidate_id:
            candidate = books.candidate(c, body.candidate_id)
            if candidate["material_id"] != mid or body.first_page is not None or body.last_page is not None:
                raise HTTPException(422, "Selecione um diagrama deste material ou um intervalo")
            if not candidate["fen"]:
                raise HTTPException(422, "Reconheça ou preencha primeiro a posição deste diagrama")
            first = last = candidate["page"] or 0
        else:
            first = body.first_page
            last = body.last_page or first
            if book["format"] != "pdf" or first is None or not first <= last <= book["pages"]:
                raise HTTPException(422, "Informe um intervalo de páginas válido")
        existing = c.execute("""SELECT * FROM book_batches WHERE material_id=? AND candidate_id IS ?
                               AND first_page=? AND last_page=? AND name=? AND status='pending'""",
                             (mid, body.candidate_id, first, last, name)).fetchone()
        if existing:
            return batch_data(existing)
        bid = c.execute("""INSERT INTO book_batches(material_id,name,candidate_id,first_page,last_page,next_page,created_at)
                           VALUES(?,?,?,?,?,?,?)""", (mid, name, body.candidate_id, first, last, first, now())).lastrowid
        return batch_data(c.execute("SELECT * FROM book_batches WHERE id=?", (bid,)).fetchone())


@router.get("/{mid}/batches")
def list_batches(mid: int):
    with connect() as c:
        books.material(c, mid)
        return [batch_data(row) for row in c.execute(
            "SELECT * FROM book_batches WHERE material_id=? ORDER BY id DESC", (mid,))]


def prepare_page(job, stop):
    mid, page = job["material_id"], job["next_page"]
    ids, errors = [], []
    recognized = {}
    if job["candidate_id"] is None:
        try:
            calibrations = diagrams.calibrations(mid)
            calibration = calibrations[0]["calibration"] if calibrations else None
            result = diagrams.fill_page(mid, page, diagrams.AutoFill(calibration=calibration))
            recognized = {item["id"]: item for item in result["candidates"]}
        except (HTTPException, ValueError, OSError, RuntimeError) as exc:
            errors.append({"page": page, "message": str(getattr(exc, "detail", exc))})
    with connect() as c:
        if job["candidate_id"]:
            rows = [dict(books.candidate(c, job["candidate_id"]))]
        else:
            rows = [dict(r) for r in books.ordered_candidates(c, mid) if r["page"] == page]
    for row in rows:
        if stop.is_set():
            return None
        cid = row["id"]
        if row["status"] == "approved" and row["item_id"]:
            ids.append(row["item_id"])
            continue
        found = recognized.get(cid)
        if job["candidate_id"] and row["status"] == "draft" and row["page"] and row["fen"]:
            crop = diagrams.candidate_region(mid, cid)["region"]
            if crop:
                try:
                    found = diagrams.recognize(mid, diagrams.Recognize(
                        region=diagrams.Region(**crop), candidate_id=cid, turn="auto"))
                except HTTPException as exc:
                    errors.append({"page": page, "id": cid, "message": str(exc.detail)})
                    continue
        if row["status"] != "position" and row["page"] is not None:
            if not (found and not found["uncertain"] and found["legal_shape"] and row["fen"] == found["fen"]):
                errors.append({"page": page, "id": cid, "message": "Posição precisa de revisão antes de gerar exercício"})
                continue
            if not found["turn_detected"]:
                errors.append({"page": page, "id": cid, "message": "Confirme o lado a jogar antes de gerar o exercício"})
                continue
        try:
            result = books.review_candidate(cid, books.Review(
                fen=row["fen"], mode="auto",
                auto_side=row["page"] is None and row["status"] != "position" and not json.loads(row["author_lines"]),
                author_lines=[" ".join(line) for line in json.loads(row["author_lines"])],
                solution_page=row["solution_page"], approved=True, note=row["note"]), require_current=True)
            ids.append(result["item_id"])
        except HTTPException as exc:
            if exc.detail == "Motor ocupado":
                return None
            errors.append({"page": page, "id": cid, "message": str(exc.detail)})
    return ids, errors


def run_next_batch(stop):
    with connect() as c:
        row = c.execute("SELECT * FROM book_batches WHERE status='pending' ORDER BY id LIMIT 1").fetchone()
    if not row:
        return False
    job = batch_data(row, internal=True)
    result = prepare_page(job, stop)
    if result is None:
        return False
    ids, errors = result
    ids = list(dict.fromkeys([*job["item_ids"], *ids]))
    errors = job["errors"] + errors
    next_page = job["next_page"] + 1
    completed = next_page > job["last_page"]
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        current = c.execute("SELECT status,next_page FROM book_batches WHERE id=?", (job["id"],)).fetchone()
        if current["status"] != "pending" or current["next_page"] != job["next_page"]:
            return True
        collection = None
        if completed and ids:
            collection = c.execute("""INSERT INTO wood_collections(name,created_at,order_mode,item_ids)
                                    VALUES(?,?,'fixed',?)""", (job["name"], now(), json.dumps(ids))).lastrowid
        c.execute("""UPDATE book_batches SET next_page=?,item_ids=?,errors=?,status=?,collection_id=? WHERE id=?""",
                  (next_page, json.dumps(ids), json.dumps(errors), "done" if completed else "pending", collection, job["id"]))
    return True


class BookBatchWorker:
    def __init__(self):
        self.shutdown = threading.Event()
        self.thread = threading.Thread(target=self.run, name="book-batches", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.shutdown.set()
        self.thread.join(timeout=5)

    def run(self):
        while not self.shutdown.is_set():
            try:
                if run_next_batch(self.shutdown):
                    continue
            except Exception:
                log.exception("Falha no processamento do lote de livros")
            self.shutdown.wait(1)


@router.get("/{mid}/batches/{bid}/download", response_class=PlainTextResponse)
def download(mid: int, bid: int, format: Literal["fen", "pgn"] = "pgn"):
    with connect() as c:
        row = c.execute("SELECT * FROM book_batches WHERE material_id=? AND id=?", (mid, bid)).fetchone()
        if not row:
            raise HTTPException(404, "Lote não encontrado")
        if row["status"] != "done" or row["collection_id"] is None:
            raise HTTPException(409, "O lote ainda não tem exercícios exportáveis")
        rows = c.execute("""SELECT t.fen,t.solution,t.evidence FROM json_each(?) j
                           JOIN training_items t ON t.id=j.value ORDER BY j.key""", (row["item_ids"],)).fetchall()
    result = io.StringIO()
    for item in rows:
        if format == "fen":
            print(item["fen"], file=result)
        else:
            game = chess.pgn.Game()
            game.setup(chess.Board(item["fen"]))
            evidence = json.loads(item["evidence"])
            game.headers["Event"] = row["name"]
            if evidence.get("page"):
                game.comment = f'Página {evidence["page"]}'
            for variation in json.loads(item["solution"]):
                node = game
                for uci in variation:
                    node = node.add_variation(chess.Move.from_uci(uci))
            print(game, end="\n\n", file=result)
    return PlainTextResponse(result.getvalue(), headers={"Content-Disposition": f'attachment; filename="lote-{bid}.{format}"'})
