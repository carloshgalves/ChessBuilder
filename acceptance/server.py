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


# The interactive fixture provides one fictional account and a repeatable archive.
# All other requests fall through to a synthetic 404.
def fixture_response(request):
    if os.environ.get("H4_FIXTURES") == "1" and request.url.host == "api.chess.com":
        base = "/pub/player/aluno-h4"
        archive = base + "/games/2025/01"
        if request.url.path == base + "/games/archives":
            return httpx.Response(200, json={"archives": ["https://api.chess.com" + archive]})
        if request.url.path == base + "/stats":
            return httpx.Response(200, json={"chess_rapid": {"last": {"rating": 1550}}})
        if request.url.path == archive:
            pgn = (
                '[White "Aluno-h4"]\n[Black "Rival H4"]\n[Result "1-0"]\n[TimeControl "600+5"]\n\n'
                '1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 '
                '7. Bb3 d6 8. c3 O-O 9. h3 Nb8 10. d4 Nbd7 11. c4 c6 1-0'
            )
            return httpx.Response(200, json={"games": [{
                "pgn": pgn, "url": "https://www.chess.com/game/live/10001",
                "end_time": 1737331200, "time_class": "rapid",
            }]})
    return httpx.Response(404)


class OfflineClient(httpx.Client):
    def __init__(self, **kwargs):
        super().__init__(transport=httpx.MockTransport(fixture_response), **kwargs)


httpx.Client = OfflineClient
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


class AcceptanceServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            # Browser drivers use stdout to discover the listening port.
            print(sockets[0].getsockname()[1], flush=True)


with socket.socket() as sock:
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", int(os.environ.get("H2_PORT", "0"))))
    AcceptanceServer(uvicorn.Config(app, access_log=False, loop="asyncio")).run(
        sockets=[sock]
    )
