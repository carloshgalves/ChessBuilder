"""Resolve a seat from links without changing the game's original import."""

from collections import defaultdict


def seat_filter(account_id, color, alias="g"):
    if account_id is not None:
        sql = f"SELECT 1 FROM game_accounts ga WHERE ga.game_id={alias}.id AND ga.account_id=?"
        if color:
            return [f"EXISTS({sql} AND ga.player_color=?)"], [account_id, color]
        return [f"EXISTS({sql})"], [account_id]
    if color:
        links = f"SELECT 1 FROM game_accounts ga WHERE ga.game_id={alias}.id"
        return [f"""(EXISTS({links} AND ga.player_color=?) OR
                     (NOT EXISTS({links}) AND {alias}.player_color=?))"""], [color, color]
    return [], []


def perspectives(c, rows, account_id):
    games = [dict(row) for row in rows]
    links = defaultdict(list)
    for offset in range(0, len(games), 500):
        ids = [g["id"] for g in games[offset:offset+500]]
        sql = f"""SELECT game_id,account_id,player_color,a.source,a.username
                  FROM game_accounts ga JOIN accounts a ON a.id=ga.account_id
                  WHERE ga.game_id IN ({','.join('?' for _ in ids)})"""
        if account_id is not None:
            sql += " AND ga.account_id=?"
            ids.append(account_id)
        for row in c.execute(sql+" ORDER BY a.source,a.username", ids):
            links[row["game_id"]].append(dict(row))
    for game in games:
        seats = links[game["id"]]
        if len(seats) == 1:
            game.update(account_id=seats[0]["account_id"], player_color=seats[0]["player_color"])
        elif seats:
            game.update(account_id=None, player_color=None, perspectives=seats)
    return games
