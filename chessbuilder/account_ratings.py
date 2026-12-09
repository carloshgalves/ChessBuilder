"""Current ratings published by the platforms linked to rating goals."""
import time
from urllib.parse import quote

from chessbuilder.db import connect

CHESSCOM_MODES = ("bullet", "blitz", "rapid")
LICHESS_MODES = (*CHESSCOM_MODES, "classical", "puzzles")

# With one account on a platform, an existing goal can be linked automatically.
# A goal with multiple possible accounts requires an explicit account choice.
GOAL_ACCOUNT = """COALESCE(g.account_id, (
    SELECT CASE WHEN COUNT(*)=1 THEN MIN(a.id) END FROM accounts a WHERE a.source=g.system
))"""


def automatic_rating(system, category):
    return category in {"chess.com": CHESSCOM_MODES, "lichess": LICHESS_MODES}.get(system, ())


def sync_account_ratings(account, source, username, client, request):
    with connect() as c:
        categories = {r[0] for r in c.execute(
            f"SELECT g.category FROM training_goals g WHERE g.system=? AND {GOAL_ACCOUNT}=?",
            (source, account),
        ) if automatic_rating(source, r[0])}
    if not categories:
        return

    observed = int(time.time())
    name = quote(username, safe="")
    if source == "chess.com":
        payload = request(client, f"https://api.chess.com/pub/player/{name}/stats").json()
        values = {category: (payload.get(f"chess_{category}") or {}).get("last") for category in categories}
    else:
        response = client.get(f"https://lichess.org/api/user/{name}", follow_redirects=False)
        response.raise_for_status()
        perfs = response.json().get("perfs", {})
        values = {category: perfs.get("puzzle" if category == "puzzles" else category) for category in categories}
    with connect() as c:
        for category, value in values.items():
            if not isinstance(value, dict):
                continue
            rating, moment = value.get("rating"), value.get("date", observed)
            if type(rating) is not int or not 1 <= rating <= 4000 or type(moment) is not int:
                continue
            c.execute("""INSERT INTO account_ratings(account_id,category,rating,observed_at) VALUES(?,?,?,?)
                ON CONFLICT(account_id,category) DO UPDATE SET rating=excluded.rating,observed_at=excluded.observed_at
                WHERE excluded.observed_at>=account_ratings.observed_at AND (
                    excluded.rating!=account_ratings.rating OR excluded.observed_at!=account_ratings.observed_at
                )""", (account, category, rating, moment))
            c.execute(f"""UPDATE training_goals AS g SET account_id=?,baseline=COALESCE(g.baseline,g.current, (
                SELECT rating FROM account_ratings WHERE account_id=? AND category=?
            )) WHERE (g.baseline IS NULL OR g.account_id IS NULL)
                AND g.system=? AND g.category=? AND {GOAL_ACCOUNT}=?""",
                (account, account, category, source, category, account))
