"""H1 v1. A comparison certifies only the named slice, never an entire criterion."""

from collections import defaultdict
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import chess.pgn
import httpx
import pytest

from chessbuilder import (
    db,
    importer,
    dashboard,
    review,
    tournaments,
    my_profile,
    events,
    event_seed,
)

ROOT = Path(__file__).resolve().parents[1]
P1 = (
    (ROOT / "docs/auditoria-h0.md")
    .read_text()
    .split('```pgn\n[Event "H0"]')[1]
    .split("```")[0]
)
P1 = '[Event "H0"]' + P1
P2 = P1.split("1. e4")[0].replace("Teste", "Rival").replace("12.01", "12.02").replace(
    "1-0", "0-1"
) + (
    "1. e4 c6 2. d4 d5 3. e5 Bf5 4. Nf3 e6 5. Be2 c5 6. Be3 cxd4 7. Nxd4 Ne7 "
    "8. O-O Nbc6 9. Bb5 a6 10. Bxc6+ Nxc6 11. Nxf5 exf5 12. Re1 Be7 0-1"
)


def rows(sql):
    with db.connect() as c:
        return [tuple(r) for r in c.execute(sql)]


def local(raw):
    return importer.import_pgn(importer.PGNRequest(pgn=raw, username="Aluno"))


@pytest.mark.parametrize("source", ["lichess", "chess.com"])
def test_missing_account(source, check):
    calls = []

    def missing(request):
        calls.append(request.url.path)
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(missing)) as client:
        with pytest.raises(httpx.HTTPStatusError) as exc:
            importer.sync(source, "h2missing", client)
    assert exc.value.response.status_code == 404
    db.migrate()
    check(
        "E1/A1", [], rows("select source, username, cursor from accounts"), calls=calls
    )


def test_civil_precision(check):
    assert local(P1)["added"] == 1
    stored = rows("select played_at from games")[0][0]
    check("E2/B1", "2026-12-01", stored, date_tag="2026.12.01")


@pytest.mark.parametrize("end", ["04", "05"])
def test_calendar(check, end):
    a = dict(name="Aberto H0", start_date="2027-02-01", end_date="2027-02-03")
    tid = tournaments.create(tournaments.Tournament(player="Aluno", **a))["id"]
    saved = my_profile.create_calendar(
        my_profile.CalendarEntry(
            **a, tournament_id=tid, notes="levar relógio", status="registered"
        )
    )
    other = my_profile.create_calendar(
        my_profile.CalendarEntry(**a, status="interested")
    )
    for day in range(4, int(end) + 1):
        a["end_date"] = f"2027-02-{day:02}"
        tournaments.update(tid, tournaments.Tournament(player="Aluno", **a))
    db.migrate()
    items = {r["id"]: r for r in my_profile.calendar()}
    linked = items[saved["id"]]
    check(
        "E2/C1" if end == "04" else "E2/C2",
        [a["end_date"], tid, "levar relógio", "2027-02-03"],
        [
            str(linked["end_date"]),
            linked["tournament_id"],
            linked["notes"],
            str(items[other["id"]]["end_date"]),
        ],
        origin=rows("select id,end_date from tournaments"),
    )


def test_phases(check):
    key = "Candidates1950"
    digest = hashlib.sha256(
        (ROOT / f"chessbuilder/event_seeds/{key}.sqlite3.gz").read_bytes()
    ).hexdigest()
    event_seed.install(key)
    scores = defaultdict(lambda: defaultdict(float))
    ids = defaultdict(list)
    for gid, raw in rows("select id,pgn from games where source='historical'"):
        h = chess.pgn.read_headers(io.StringIO(raw))
        site = h["Site"]
        ids[site].append(gid)
        for color, result in (("White", "1-0"), ("Black", "0-1")):
            for name in ("Bronstein", "Boleslavsky"):
                if h[color].startswith(name):
                    scores[site][name] += (
                        0.5 if h["Result"] == "1/2-1/2" else int(h["Result"] == result)
                    )
    assert sorted(map(len, ids.values())) == [14, 90]
    assert len(set.union(*map(set, ids.values()))) == 104
    assert sorted((v["Bronstein"], v["Boleslavsky"]) for v in scores.values()) == [
        (7.5, 6.5),
        (12, 12),
    ]
    players = events.detail(key)["players"]
    check(
        "E3/F1",
        [12, 12],
        [p.get("points") for p in players[:2]],
        top=players[:2],
        scores=scores,
        ids=ids,
        package=digest,
    )


@pytest.mark.parametrize(
    "color,losses,mean", [("black", [0, 25], 12.5), ("white", [0, 39, 56], 31.67)]
)
def test_sample(check, color, losses, mean):
    values = [{"cp": -n} for n in losses] + [{"mate": -1 if color == "black" else 1}]
    summary = review.summarize(
        [dict(perspective=color, best={"cp": 0}, played=v) for v in values]
    )[color]
    check(
        "E4/M3",
        [mean, len(values), len(losses)],
        [summary["acpl"], summary["analysed"], summary.get("acpl_n")],
        payload=summary,
        inputs=values,
        version=review.METRIC_VERSION,
    )


@pytest.mark.parametrize("source", ["chess.com", "lichess"])
@pytest.mark.parametrize("order", [("Rival", "Aluno"), ("Aluno", "Rival")])
def test_perspective(source, order, check):
    x = P2.replace("0-1", "1-0")
    accounts = {}
    for name in (*order, order[0].lower()):
        aid = importer.account_id(source, name)["id"]
        accounts[name.lower()] = aid
        importer.store(*next(importer.parse(x)), source, "X", aid, name)
        if name.lower() == "rival":
            raw = P2.replace('White "Rival"', 'White "C"').replace(
                'Black "Aluno"', 'Black "Rival"'
            )
            importer.store(*next(importer.parse(raw)), source, "Y", aid, name)
    assert len(rows("select id from games")) == 2
    assert len(rows("select * from game_accounts")) == 3
    assert dashboard.dashboard(account_id=accounts["aluno"])["outcomes"]["loss"] == 1
    assert dashboard.dashboard(account_id=accounts["rival"])["outcomes"]["win"] == 2
    d = dashboard.dashboard()
    check(
        "E1/A2",
        [1, 1, 0],
        [d["personal_games"], d["outcomes"]["win"], d["outcomes"]["loss"]],
        primary=rows("select external_id,player_color from games"),
        order=order,
    )


def test_pgn(check):
    batch = local(P1 + "\n" + P2)
    dup = local(P1)
    bad = local(P1.replace("e4 e5", "e4 e4"))
    check(
        "E1/A4",
        [2, 1, True, [(7,), (24,)]],
        [
            batch["added"],
            dup["skipped"],
            bool(bad["errors"]),
            rows("select count(*) from moves group by game_id order by game_id"),
        ],
    )


def test_utc(check):
    local(P1.replace("[Date ", '[UTCTime "00:00:00"]\n[UTCDate '))
    stamp = datetime.fromisoformat(rows("select played_at from games")[0][0])
    check(
        "E2/B2",
        ["11-30 21:00", "12-01 00:00"],
        [
            stamp.astimezone(ZoneInfo(z)).strftime("%m-%d %H:%M")
            for z in ("America/Sao_Paulo", "UTC")
        ],
    )


def test_history(check):
    local(P1)
    local(P2)
    d = dashboard.dashboard()
    check(
        "E4/M4",
        [2, 1, 1, 1600],
        [
            len(rows("select id from games")),
            d["total"],
            d["outcomes"]["win"],
            d["ratings"][0]["points"][0]["rating"],
        ],
    )


def test_stream_restart(check, monkeypatch):
    """X committed, stream broken four times, Y outside 48h overlap."""
    monkeypatch.setattr(importer.time, "sleep", lambda _: None)
    calls = []
    x = dict(id="X", pgn=P1, createdAt=1765000000000, speed="rapid", variant="standard")
    y = dict(x, id="Y", pgn=P2, createdAt=x["createdAt"] - 300000000)

    class Broken(httpx.SyncByteStream):
        def __iter__(self):
            yield (json.dumps(x) + "\n").encode()
            raise httpx.ReadError("interrupted")

    def handle(r):
        if "/games/user/" not in r.url.path:
            return httpx.Response(200, json={})
        calls.append(str(r.url))
        if len(calls) <= 4:
            return httpx.Response(200, stream=Broken())
        return httpx.Response(
            200,
            text="".join(
                json.dumps(g) + "\n"
                for g in [x, y]
                if g["createdAt"] >= int(r.url.params.get("since", 0))
            ),
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(httpx.ReadError):
            importer.sync("lichess", "Aluno", client)
        before = rows("select id,external_id from games")
        cursor = rows("select cursor from accounts")
        db.migrate()
        added = [importer.sync("lichess", "Aluno", client)["added"] for _ in range(2)]
    check(
        "E1/A3",
        [[(1, "X")], [(None,)], [1, 0], [(1, "X"), (2, "Y")]],
        [before, cursor, added, rows("select id,external_id from games order by id")],
        calls=calls,
    )


def test_homonyms(monkeypatch, check):
    from chessbuilder import chess_results as cr

    ids = ["123456", "654321"]

    def page(client, url):
        if "art=0" not in url:
            return cr.Page("<table></table>")
        people = "".join(
            f"<tr><td>{i}</td><td>Pessoa, Ana</td><td>{fid}</td><td>1700</td></tr>"
            for i, fid in enumerate(ids, 1)
        )
        return cr.Page(
            "<table><tr><th>No.</th><th>Name</th><th>FideID</th><th>RtgI</th></tr>"
            + people
            + "</table>"
        )

    monkeypatch.setattr(cr, "get_page", page)
    monkeypatch.setattr(cr.time, "sleep", lambda _: None)
    my_profile.identity("fide", my_profile.Identity(external_id=ids[0]))
    req = cr.ImportEvent(url="https://chess-results.com/tnr123.aspx", name="Ana Pessoa")
    event = cr.import_event(req)
    assert event["matches"] == [1, 2]
    cr.select_player(123, cr.Selection(snr=1))
    ids.reverse()
    db.migrate()
    saved = cr.import_event(req)
    check(
        "E2/C3",
        ["123456"],
        [p["fide_id"] for p in saved["players"] if p["snr"] == saved["selected"]],
        snr=saved["selected"],
    )


def test_offline_rating(check):
    from chessbuilder.chess_results import Page, parse_fide_ratings

    html = "<table><tr><td>Period</td><td>STD. RATING</td><td>STD GMS</td><td>RPD</td><td>RPD GMS</td><td>BLZ</td><td>BLZ GMS</td></tr><tr><td>2026-Nov</td><td>1700</td><td>3</td><td>1750</td><td>1</td><td>0</td><td>0</td></tr></table>"
    check(
        "E2/C4",
        dict(period="2026-Nov", standard=1700, rapid=1750, blitz=None),
        parse_fide_ratings(Page(html)),
    )


def test_package_again(check):
    key = "Candidates1950"
    local(P2)
    event_seed.install(key)
    query = "select id,external_id,pgn from games order by id"
    before = rows(query)
    db.migrate()
    event_seed.install(key)
    check(
        "E3/F2",
        [105, True, 1],
        [len(before), before == rows(query), dashboard.dashboard()["total"]],
    )


def test_unknown_result_and_order(check):
    item = dict(
        white="A",
        black="B",
        white_rating=None,
        black_rating=None,
        playable=True,
        result="*",
    )
    result = events.summarize(events.entry("Candidates1950"), [item])
    check(
        "E3/F3",
        [[], ["2", "10"]],
        [result["players"], sorted(["10", "2"], key=events.round_key)],
    )


def test_no_engine(check, monkeypatch, tmp_path):
    from chessbuilder import engine

    monkeypatch.setenv("CHESSBUILDER_STOCKFISH", str(tmp_path / "absent"))
    local(P1)
    detail = review.detail(1)
    check(
        "E4/M2",
        [None, 0, None, "Qxf7#", True],
        [
            engine.executable(),
            detail["coverage"]["saved"],
            detail["metrics"]["black"]["acpl"],
            detail["moves"][-1]["san"],
            "Qxf7#" in review.export(1).body.decode(),
        ],
    )


def test_explorer(check):
    from chessbuilder import explorer

    local(P1)
    local(P2)
    data = explorer.explore(chess.STARTING_FEN, limit=50, offset=0)
    check(
        "E5/R3",
        [2, {"e2e4": 2}],
        [data["total"], {r["uci"]: r["n"] for r in data["continuations"]}],
    )


def test_opportunities(check):
    from chessbuilder import coach

    observations = []
    for i in range(8):
        f = dict(
            theme="fork",
            kind="missed" if i < 2 else "exploited",
            confidence="line_witness",
        )
        observations.append(
            dict(
                game_id=i + 1,
                ply=3,
                phase="opening",
                speed="rapid",
                loss=20,
                expected_loss=None,
                findings=[f, f],
            )
        )
    row = coach.aggregate(observations)[0]
    check(
        "E6/T1",
        [8, 2, 0.25, [0.0715, 0.5907], "limited"],
        [
            row["opportunities"],
            row["failures"],
            row["failure_rate"],
            row["interval"],
            coach.aggregate(observations[:7])[0]["confidence"],
        ],
    )


def test_preview_empty(check):
    from chessbuilder import coach

    day = datetime.fromisoformat("2026-12-03T12:00:00-03:00").date()
    req = coach.PlanRequest(minutes=20, day=day.isoformat(), speed="rapid")
    with db.connect() as c:
        previews = [coach.select_plan(c, req, day)["items"] for _ in range(2)]
    check("E6/T2", [[[], []], []], [previews, rows("select id from coach_sessions")])


def test_due(check, monkeypatch):
    from chessbuilder import repetition, training

    with db.connect() as c:
        training.insert_item(
            c,
            "lichess",
            None,
            None,
            None,
            chess.Board(),
            "calculation",
            ["fork"],
            [["e2e4"]],
            {},
            1500,
            "schedule",
        )
        c.execute(
            """insert into training_attempts(item_id,started_at,finished_at,correct,hints,status)
          values(1,'2026-12-03T14:59:00+00:00','2026-12-03T15:00:00+00:00',0,0,'failed')"""
        )
    results = []
    for hour in ["20:59:59", "21:00:00", "21:00:00"]:
        monkeypatch.setattr(repetition, "now", lambda: "2026-12-03T" + hour + "+00:00")
        results.append([r["id"] for r in repetition.due(limit=10)])
    check(
        "E6/T4",
        [[[], [1], [1]], [(1,)]],
        [results, rows("select count(*) from review_events")],
    )


@pytest.mark.parametrize(
    "games,plies,expected",
    [(1, 100, "insufficient"), (8, 1, "improving"), (40, 1, "improving")],
)
def test_cohort(games, plies, expected, check):
    from chessbuilder import coach, training

    with db.connect() as c:
        training.insert_item(
            c,
            "lichess",
            None,
            None,
            None,
            chess.Board(),
            "calculation",
            ["fork"],
            [["e2e4"]],
            {},
            1500,
            "transfer",
        )
        c.execute(
            """insert into training_attempts(item_id,started_at,finished_at,correct,hints,status)
          values(1,'2026-10-01','2026-10-01',1,0,'passed')"""
        )
        sample = [
            dict(
                game_id=i + 1,
                date="2026-09-20" if i < games else "2026-10-10",
                phase="opening",
                speed="rapid",
                ply=p,
                findings=[
                    dict(theme="fork", kind="missed" if i < games else "exploited")
                ],
            )
            for i in range(2 * games)
            for p in range(1, plies + 1)
        ]
        result = coach.competitive_transfer(c, sample)[0]
    check(
        "E6/T5",
        [games, games, expected, {1: 0.921, 8: -0.321, 40: -0.696}[games]],
        [
            result["before_games"],
            result["after_games"],
            result["evidence"],
            round(result["game_rate_change_interval"][1], 3),
        ],
        report=result,
    )


def test_book_roundtrip(check):
    from chessbuilder import books

    fen = "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"
    mid = books.import_material(
        books.Import(title="H2", provenance="fixture", format="fen", content=fen)
    )["id"]
    cid = books.candidates(mid)[0]["id"]
    books.validate_position(cid, books.PositionReview(fen=fen))
    assert books.export_fen(cid) == fen
    assert not chess.pgn.read_game(io.StringIO(books.export_pgn(cid))).variations
    books.review(
        cid, books.Review(fen=fen, author_lines=["Qxf7#"], mode="author", approved=True)
    )
    db.migrate()
    raw = books.export_pgn(cid)
    game = chess.pgn.read_game(io.StringIO(raw))
    mid2 = books.import_material(
        books.Import(title="H2b", provenance="fixture", format="pgn", content=raw)
    )["id"]
    check(
        "E7/J10",
        [fen, "h5f7", True, fen],
        [
            game.board().fen(),
            game.next().move.uci(),
            game.end().board().is_checkmate(),
            books.candidates(mid2)[0]["fen"],
        ],
    )


def test_queen_simulated(check, monkeypatch):
    from chessbuilder import endgames, training

    monkeypatch.setattr(
        endgames,
        "exact_value",
        lambda b, remote=False: dict(
            effective=1 if b.turn else -1,
            wdl=2 if b.turn else -2,
            dtz=5,
            source="syzygy",
        ),
    )
    monkeypatch.setattr(
        endgames, "opponent_move", lambda b, remote=False: b.parse_san("Kg8")
    )
    item = endgames.prepare(endgames.Start(key="queen"))["item_id"]
    a = training.start_attempt(item)
    reply = endgames.play_answer(a["id"], training.Answer(uci="d2d7", expected_ply=0))
    db.migrate()
    check(
        "E7/J12",
        ["win", "win"],
        [v["move_feedback"]["outcome"] for v in [reply, training.start_attempt(item)]],
        simulated=True,
    )


def test_bot(check, monkeypatch):
    from chessbuilder import bots

    monkeypatch.setattr(
        bots, "timestamp", lambda: datetime.fromisoformat("2026-12-03T15:00:00+00:00")
    )
    g = bots.create(bots.Settings(minutes=10, increment=5))
    g = bots.move(g["id"], bots.Command(revision=g["revision"], uci="e2e4"))
    g = bots.advance(g["id"], bots.Command(revision=g["revision"]))
    b = chess.Board()
    for move in g["moves"]:
        b.push_uci(move["uci"])
    db.migrate()
    check(
        "E7/J20",
        [2, True, 605, False, b.fen()],
        [
            b.ply(),
            g["human_turn"],
            g["clocks"]["white"],
            g["strength_calibrated"],
            bots.detail(g["id"])["fen"],
        ],
        moves=g["moves"],
    )


@pytest.mark.parametrize("source", ["chess.com", "lichess"])
@pytest.mark.parametrize("code", [429, 503, "timeout"])
def test_backoff(check, monkeypatch, source, code):
    waits = []
    calls = []
    monkeypatch.setattr(importer.time, "sleep", waits.append)

    def handle(req):
        if "games/" not in req.url.path:
            return httpx.Response(200, json={})
        calls.append(req.url.path)
        if code == "timeout":
            raise httpx.ReadTimeout("fixture")
        return httpx.Response(code, headers={"Retry-After": "3"})

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(httpx.HTTPError):
            importer.sync(source, "H2retry", client)
    check(
        "E1/A1",
        [4, [1, 2, 4] if code == "timeout" else [3, 3, 3]],
        [len(calls), waits],
        calls=calls,
    )


def test_month_overlap(check):
    urls = [
        f"https://api.chess.com/pub/player/aluno/games/2024/0{i}" for i in range(1, 4)
    ]
    incomplete = True
    calls = []

    def handle(req):
        url = str(req.url)
        if url.endswith("archives"):
            return httpx.Response(200, json={"archives": urls})
        if url not in urls:
            return httpx.Response(200, json={})
        calls.append(url)
        games = [
            {"pgn": P2, "url": url + "/X", "time_class": "rapid", "rules": "chess"}
        ]
        if url == urls[1]:
            games.append(
                {"pgn": "" if incomplete else P1, "url": url + "/Y", "rules": "chess"}
            )
        return httpx.Response(200, json={"games": games})

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        result = importer.sync("chess.com", "Aluno", client)
        assert result["errors"] and result["added"] == 3
        original = rows("select id,external_id from games order by id")
        cursor = json.loads(rows("select cursor from accounts")[0][0])
        incomplete = False
        db.migrate()
        retry = [importer.sync("chess.com", "Aluno", client)["added"] for _ in range(2)]
    check(
        "E1/A3",
        [[urls[0], urls[2]], [1, 0], True, 4],
        [
            sorted(cursor),
            retry,
            rows("select id,external_id from games order by id")[:3] == original,
            len(calls),
        ],
        calls=calls,
    )


@pytest.mark.parametrize("n", [10, 11])
def test_cutoff(n, check):
    game = chess.pgn.read_game(io.StringIO(P2))
    node = game
    for _ in range(n):
        node = node.next()
    node.variations.clear()
    assert local(str(game))["added"] == 1
    check("E4/M4", int(n == 11), dashboard.dashboard()["total"])


def test_interrupted_job_with_gap(check, monkeypatch):
    from chessbuilder import engine
    from chessbuilder.integrity import reconcile_jobs

    local(P1)
    settings = engine.QueueRequest(game_id=1, level="deep", threads=1, hash_mb=64)
    engine.enqueue(settings)
    original = {}

    def fake(board, move):
        score = dict(cp=30, mate=None, pv=[move.uci()])
        return dict(
            engine=dict(name="H2"),
            perspective="white" if board.turn else "black",
            settings=engine.persisted_settings(
                engine.Settings(level="deep", threads=1, hash_mb=64)
            ),
            best=score,
            played=score,
            alternatives=[score],
        )

    board = chess.Board()
    with db.connect() as c:
        for ply, uci in c.execute("select ply,uci from moves order by ply"):
            m = board.parse_uci(uci)
            if ply in (1, 3, 4):
                original[ply] = json.dumps(fake(board, m))
                c.execute(
                    "insert into move_analysis values(1,?,?)", (ply, original[ply])
                )
            board.push(m)
        c.execute("update jobs set status='done',next_ply=5")
        reconcile_jobs(c)
    partial = review.detail(1)["coverage"]["saved"]
    engine.control(1, "resume")
    calls = []

    class Fake:
        options = {}

        def configure(self, *args):
            pass

        def quit(self):
            pass

    def play(e, b, m, s, i):
        calls.append(b.ply() + 1)
        return fake(b, m)

    monkeypatch.setattr(
        engine.chess.engine.SimpleEngine, "popen_uci", lambda *a, **kw: Fake()
    )
    monkeypatch.setattr(engine, "identity", lambda *a: dict(name="H2"))
    monkeypatch.setattr(engine, "analyse_move", play)
    worker = engine.Worker()
    worker.process(worker.claim(), "fixture")
    saved = dict(rows("select ply,payload from move_analysis"))
    check(
        "E4/M1",
        [3, [2, 5, 6, 7], 7, True],
        [
            partial,
            calls,
            review.detail(1)["coverage"]["saved"],
            original.items() <= saved.items(),
        ],
    )
