"""Select a recorded example while the same player's thematic position persists."""


import chess


def counterplay(fen, uci, topic):
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    if topic == "bishop_pair":
        return "Captura de bispo" if board.piece_type_at(move.to_square) == chess.BISHOP else None
    files = {2, 3} if topic == "hanging_pawns" else {3}
    targets = [sq for sq in board.pieces(chess.PAWN, not board.turn) if chess.square_file(sq) in files]
    if move.to_square in targets:
        return "Captura do peão"
    step = -8 if board.turn else 8
    if any(move.to_square == pawn + step for pawn in targets):
        return "Bloqueio do peão"
    board.push(move)
    if any(pawn in board.attacks(move.to_square) for pawn in targets):
        return "Pressão sobre o peão"
    return None


def historical_example(c, game, topic):
    if topic in ("line", "pin", "fork", "discovered_check", "passed_pawn"):
        return None
    # Search the model's next sixteen turns. The ply used by review and practice
    # is the position *before* the illustrative move, including at a custom FEN.
    rows = c.execute(
        """SELECT m.ply-1 AS ply, m.uci, m.san, p.fen_after AS fen
           FROM moves m LEFT JOIN moves p ON p.game_id=m.game_id AND p.ply=m.ply-1
           WHERE m.game_id=? AND m.ply BETWEEN ? AND ? AND (m.ply-?)%2=0 ORDER BY m.ply""",
        (game["id"], game["ply"] + 1, min(game["end_ply"], game["ply"] + 30) + 1, game["ply"] + 1),
    )
    for row in rows:
        fen = row["fen"] or game["fen"]
        uci, san = row["uci"], row["san"]
        if topic in ("hanging_pawns", "isolated_queen_pawn", "bishop_pair") and game.get("theme_color", game["model_color"]) != game["model_color"]:
            label = counterplay(fen, uci, topic)
            if not label:
                continue
        elif topic in ("hanging_pawns", "isolated_queen_pawn", "pawns"):
            files = {"hanging_pawns": "cd", "isolated_queen_pawn": "d", "pawns": "abcdefgh"}[topic]
            if uci[0] not in files or uci[0] != uci[2] or not san[0].islower():
                continue
            label = "Avanço de peão"
        elif topic == "queens":
            if not san.startswith("Q") or not san.endswith(("+", "#")):
                continue
            label = "Xeque de dama"
        elif topic == "bishop_pair":
            if not san.startswith("B"):
                continue
            label = "Lance de bispo"
        elif topic == "rooks":
            if not san.startswith("R") or uci[3] not in ("78" if game["model_color"] == "white" else "12"):
                continue
            label = "Torre na retaguarda adversária"
        else:
            if not san.startswith("K"):
                continue
            advance = int(uci[3]) - int(uci[1])
            direction = 1 if game["model_color"] == "white" else -1
            if advance * direction <= 0:
                continue
            label = "Avanço do rei"
        return {"label": label, "ply": row["ply"], "fen": fen, "next_uci": uci, "next_san": san}
    return None
