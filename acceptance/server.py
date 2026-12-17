"""Serve the built frontend and the real API on one private ephemeral port."""

import os
from pathlib import Path
import socket
import sys

import uvicorn
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
data = Path(os.environ["H2_RUN"]).resolve() / "db"
data.mkdir(exist_ok=True)
os.environ.update(
    CHESSBUILDER_DATA_DIR=str(data),
    CHESSBUILDER_AUTO_HISTORY="0",
    CHESSBUILDER_AUTO_SYNC="0",
)


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise PermissionError("H2 offline")


sys.addaudithook(offline)
from chessbuilder.main import app
import httpx


# All upstream provider calls deterministically fail here. No real account can be reached.
class MissingAccount(httpx.Client):
    def __init__(self, **kwargs):
        super().__init__(
            transport=httpx.MockTransport(lambda req: httpx.Response(404)), **kwargs
        )


httpx.Client = MissingAccount
from chessbuilder import training
from datetime import datetime, timedelta


class PracticeClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return super().now(tz) + timedelta(days=int(os.environ["H2_DAYS"]))


training.datetime = PracticeClock
if os.environ["H2_HISTORY"] == "1":
    from chessbuilder import db, event_seed

    db.migrate()
    event_seed.install("Candidates1950")

app.mount("/", StaticFiles(directory=root / "frontend/dist", html=True))


@app.middleware("http")
async def private(request, call_next):
    if request.headers.get("x-h2") != os.environ["H2_TOKEN"]:
        return Response(status_code=403)
    return await call_next(request)


with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    print(sock.getsockname()[1], flush=True)
    uvicorn.Server(uvicorn.Config(app, access_log=False, loop="asyncio")).run(
        sockets=[sock]
    )
