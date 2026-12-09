"""Recognize geometrical motifs witnessed in the recorded move."""
import chess

TACTICS = {
    "pin": "Cravada ao rei",
    "fork": "Garfo",
    "discovered_check": "Xeque descoberto",
}


def pins(board, victim):
    king = board.king(victim)
    if king is None:
        return {}
    lines = {}
    for attacker in board.attackers(not victim, king, occupied=board.occupied_co[not victim]):
        piece = board.piece_type_at(attacker)
        if piece not in (chess.QUEEN, chess.ROOK, chess.BISHOP):
            continue
        between = chess.between(attacker, king) & board.occupied_co[victim]
        if between.bit_count() == 1:
            lines[chess.msb(between)] = (attacker, king)
    return lines


def advance_with_motifs(board, move, wanted):
    """Play one recorded move and return the squares of newly created motifs."""
    side = board.turn
    piece = board.piece_type_at(move.from_square)
    previous_pins = pins(board, not side) if "pin" in wanted else {}
    board.push(move)

    found = {}
    if "pin" in wanted:
        for victim, (attacker, king) in pins(board, not side).items():
            if victim not in previous_pins:
                origin = move.from_square if attacker == move.to_square else attacker
                found["pin"] = [origin, victim, king]
                break
    if "fork" in wanted and piece in (chess.PAWN, chess.KNIGHT) and not move.promotion:
        targets = board.attacks_mask(move.to_square) & board.occupied_co[not side] & ~board.pawns
        if targets.bit_count() >= 2:
            found["fork"] = [move.from_square, *chess.scan_forward(targets)]
    if "discovered_check" in wanted:
        discovered = board.checkers_mask() & ~chess.BB_SQUARES[move.to_square]
        if discovered and not (piece == chess.KING and abs(move.to_square - move.from_square) == 2):
            found["discovered_check"] = [move.from_square, *chess.scan_forward(discovered), board.king(not side)]
    return found
