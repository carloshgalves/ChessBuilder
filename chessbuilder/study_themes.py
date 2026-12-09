"""Theme labels and evidence from positions, recorded moves and engine lines."""
import re

import chess

from chessbuilder.tactics import balance, legal_line, scan, value
from chessbuilder.endgame_motifs import ENDGAME_LABELS,TABLEBASE_THEMES
from chessbuilder.positional_themes import ANALYSIS_THEMES,POSITIONAL_LABELS

GROUPS = {
    "recommended": {"mix": "Combinação saudável"},
    "strategy": {
        "hanging_pawns": "Peões colgantes", "isolated_queen_pawn": "Peão da dama isolado",
        "bishop_pair": "Par de bispos", "passed_pawn": "Peão passado", "open_file": "Torre em coluna aberta",
        "doubled_pawns": "Peões dobrados", "outpost": "Posto avançado de cavalo",
        "rook_on_seventh": "Torre na sétima", "opposite_bishops": "Bispos de cores opostas",
        **POSITIONAL_LABELS,
    },
    "endgame_technique": ENDGAME_LABELS,
    "material": {
        "pawns": "Finais de peões", "minor": "Finais de peças menores", "bishops": "Finais de bispos",
        "knights": "Finais de cavalos", "pure_rooks": "Finais de torres", "pure_queens": "Finais de damas",
        "queen_rook": "Finais de dama e torre", "bishop_knight_vs_knights": "Bispo e cavalo contra dois cavalos",
    },
    "tactics": {
        "advanced_pawn": "Peão avançado", "attack_f2_f7": "Ataque a f2 ou f7",
        "remove_defender": "Remoção do defensor", "discovered_attack": "Ataque descoberto",
        "double_check": "Xeque duplo", "exposed_king": "Rei exposto", "fork": "Garfo",
        "hanging_piece": "Peça pendurada", "kingside_attack": "Ataque na ala do rei",
        "queenside_attack": "Ataque na ala da dama", "pin": "Cravada", "sacrifice": "Sacrifício",
        "skewer": "Espeto", "trapped_piece": "Peça presa", "material": "Ganho de material",
    },
    "advanced": {
        "attraction": "Atração", "clearance": "Liberação de linha ou casa", "collinear": "Lance colinear",
        "discovered_check": "Xeque descoberto", "defensive_move": "Movimento defensivo",
        "deflection": "Desvio", "interference": "Interferência", "zwischenzug": "Lance intermediário",
        "quiet_move": "Lance de preparação", "xray": "Ataque em raio X",
        "overload": "Sobrecarga",
    },
    "mate": {
        "mate": "Mate", "mate1": "Mate em 1", "mate2": "Mate em 2", "mate3": "Mate em 3",
        "mate4": "Mate em 4", "mate5": "Mate em 5 ou mais",
    },
    "mate_patterns": {
        "back_rank_mate": "Mate do corredor", "smothered_mate": "Mate sufocado (Philidor)",
        "arabian_mate": "Mate árabe", "anastasia_mate": "Mate de Anastasia", "hook_mate": "Mate gancho",
        "boden_mate": "Mate de Boden", "two_bishops_mate": "Mate de dois bispos",
        "epaulette_mate": "Mate epaulette", "cozio_mate": "Mate de Cozio", "gueridon_mate": "Mate guéridon",
        "opera_mate": "Mate da ópera", "morphy_mate": "Mate de Morphy", "pillsbury_mate": "Mate de Pillsbury",
        "blind_swine_mate": "Mate do porco cego", "corner_mate": "Mate de canto",
        "dovetail_mate": "Mate da andorinha", "crossbow_mate": "Mate da besta", "vukovic_mate": "Mate de Vukovic",
        "queen_rook_mate": "Mate de torre e dama", "triangle_mate": "Mate do triângulo",
    },
    "special": {"castling": "Roque", "en_passant": "En passant", "promotion": "Promoção", "underpromotion": "Subpromoção"},
    "objective": {"equality": "Igualdade", "advantage": "Vantagem", "punishment": "Punindo um erro"},
    "distance": {"one_move": "Um lance", "short": "Dois lances", "long": "Três lances", "very_long": "Quatro lances ou mais"},
}
LABELS = {topic: label for group in GROUPS.values() for topic, label in group.items()}
PHASES = ("opening", "middlegame", "endgame")
TACTICAL_GROUPS = ("tactics", "advanced", "mate", "mate_patterns", "special", "objective", "distance")
ALIASES = {
    "defense": "defensive_move", "intermezzo": "zwischenzug",
    "removal_of_the_guard": "remove_defender", "capturing_defender": "remove_defender",
    "attacking_f2_f7": "attack_f2_f7", "pawn_endgame": "pawns", "rook_endgame": "pure_rooks",
    "bishop_endgame": "bishops", "knight_endgame": "knights", "queen_endgame": "pure_queens",
    "queen_rook_endgame": "queen_rook",
    "x_ray_attack": "xray", "double_bishop_mate": "two_bishops_mate",
    "strategy:bishop_pair": "bishop_pair", "strategy:passed_pawns": "passed_pawn",
}


def canonical_theme(theme):
    key = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", theme).lower()
    if key.startswith("mate_in") and key[7:].isdigit():
        return "mate" + str(min(int(key[7:]), 5))
    return ALIASES.get(key, key)


def exercise_themes(themes, source):
    keys = {canonical_theme(theme) for theme in themes} - set(PHASES)
    if source in ("endgame", "endgame_recognition") and "bishops" in keys:
        keys.remove("bishops")
        keys.add("opposite_bishops")
    if keys & (GROUPS["mate"].keys() | GROUPS["mate_patterns"].keys()):
        keys.add("mate")
    return keys


def theme_groups():
    from chessbuilder.endgames import CATALOG
    from chessbuilder.opening_catalog import FAMILIES
    from chessbuilder.strategy import LABELS as STRATEGIC_LABELS

    return {
        **GROUPS,
        "strategy": {**GROUPS["strategy"], **{
            "strategy:" + key: label for key, label in STRATEGIC_LABELS.items()
            if "strategy:" + key not in ALIASES
        }},
        "opening": {key: entry[0] for key, entry in FAMILIES.items()},
        "endgame_technique": {**ENDGAME_LABELS, **{key: title for key, title, *_ in CATALOG if key not in LABELS}},
    }
ENGINE_ONLY = {
    "mate2", "mate3", "mate4", "mate5", "equality", "advantage", "punishment", "one_move", "short", "long",
    "very_long", "defensive_move", "quiet_move", "zugzwang",
} | ANALYSIS_THEMES | TABLEBASE_THEMES
DISTANCES = ("one_move","short","long","very_long")
PV_MOTIFS = {
    "fork", "pin", "skewer", "discovered_attack", "deflection", "attraction", "interference", "overload",
    "remove_defender", "zwischenzug", "sacrifice", "material",
}


def extra_structures(board, side):
    own = board.occupied_co[side]
    pawns = board.pawns & own
    others = board.pawns & board.occupied_co[not side]
    pieces = board.rooks & own
    if any((pawns & file).bit_count() >= 2 for file in chess.BB_FILES):
        yield "doubled_pawns"
    if any(not board.pawns & chess.BB_FILES[chess.square_file(sq)] for sq in chess.scan_forward(pieces)):
        yield "open_file"
    if pieces & chess.BB_RANKS[6 if side else 1]:
        yield "rook_on_seventh"
    knights = board.knights & own & (chess.BB_RANK_4 | chess.BB_RANK_5 | (chess.BB_RANK_6 if side else chess.BB_RANK_3))
    for sq in chess.scan_forward(knights):
        if board.attackers_mask(side, sq) & pawns and not board.attackers_mask(not side, sq) & others:
            yield "outpost"
            break
    bishops = board.bishops
    if bishops.bit_count() == 2 and bishops & own and bishops & ~own and bishops & chess.BB_LIGHT_SQUARES and bishops & chess.BB_DARK_SQUARES:
        yield "opposite_bishops"


def mate_patterns(board):
    """Identify patterns only on an actual checkmate position."""
    victim = board.turn
    king = board.king(victim)
    x, y = chess.square_file(king), chess.square_rank(king)
    attackers = board.checkers_mask()
    own, enemies = board.occupied_co[victim], board.occupied_co[not victim]
    ring = chess.BB_KING_ATTACKS[king]
    allies = ring & own
    edge = x in (0, 7) or y in (0, 7)
    corner = x in (0, 7) and y in (0, 7)
    checks = set(chess.scan_forward(attackers))
    if len(checks) != 1:
        return []
    square = checks.pop()
    bit = chess.BB_SQUARES[square]
    rooks, bishops, knights, queens = (mask & enemies for mask in (board.rooks, board.bishops, board.knights, board.queens))
    diagonal = chess.square_file(square) != x and chess.square_rank(square) != y
    supports = board.attackers_mask(not victim, square) & ~bit
    controlled = lambda pieces: sum(chess.BB_SQUARES[sq] for sq in chess.scan_forward(ring) if board.attackers_mask(not victim,sq) & pieces)
    result=[]
    if bit & (rooks | queens) and y == (0 if victim else 7) and chess.square_rank(square) == y:
        inward = ring & chess.BB_RANKS[1 if victim else 6]
        if inward and inward & own == inward:
            result.append("back_rank_mate")
    if bit & knights and allies == ring:
        result.append("smothered_mate")
    # Support must affect the checking piece or a flight square of the king.
    if bit & rooks:
        if corner and supports & knights and bit & ring:
            result.append("arabian_mate")
        if edge and not corner and allies and controlled(knights) and not bit & ring:
            perpendicular = chess.BB_RANKS[y] if x in (0, 7) else chess.BB_FILES[x]
            if bit & perpendicular:
                result.append("anastasia_mate")
        if supports & knights and bit & ring and allies & board.pawns:
            result.append("hook_mate")
        if supports & knights and controlled(knights) and not allies & board.pawns:
            result.append("vukovic_mate")
        if supports & bishops and edge and allies:
            result.append("opera_mate")
        if controlled(bishops) and not supports & bishops and edge:
            result.append("pillsbury_mate")
        if rooks.bit_count()>=2 and y==(0 if victim else 7)-(-1 if victim else 1) and supports & rooks and bit & ring:
            result.append("blind_swine_mate")
        if supports & queens and bit & ring and controlled(queens):
            result.append("queen_rook_mate")
    if bit & bishops:
        others = bishops & ~bit
        if allies.bit_count()>=2 and controlled(others):
            result.append("boden_mate" if (allies & chess.BB_KING_ATTACKS[king] & chess.BB_RANKS[y]).bit_count() else "two_bishops_mate")
        if edge and controlled(rooks) and allies:
            result.append("morphy_mate")
        if bit & ring and controlled(queens) and allies:
            result.append("crossbow_mate")
    if bit & knights and corner and controlled(rooks | queens):
        result.append("corner_mate")
    if bit & queens and bit & ring and allies.bit_count()==2:
        a,b=list(chess.scan_forward(allies))
        dx,dy=chess.square_file(square)-x,chess.square_rank(square)-y
        offsets={(chess.square_file(s)-x,chess.square_rank(s)-y) for s in (a,b)}
        if chess.square_file(a)+chess.square_file(b)==2*x and chess.square_rank(a)+chess.square_rank(b)==2*y:
            result.append("epaulette_mate")
        elif diagonal and offsets=={(-dx,0),(0,-dy)}:
            result.append("gueridon_mate")
        elif not diagonal and offsets=={(-dx-dy,-dy+dx),(-dx+dy,-dy-dx)}:
            result.append("dovetail_mate")
        elif diagonal:
            result.append("cozio_mate")
    if bit & queens and bit & ring:
        parallel = chess.BB_RANKS[chess.square_rank(square)] if chess.square_rank(square)!=y else chess.BB_FILES[chess.square_file(square)]
        if any(chess.square_distance(r,square)==2 and chess.square_distance(r,king)==1
               for r in chess.scan_forward(rooks & parallel)):
            result.append("triangle_mate")
    return result


def recorded_motifs(before, move, after, wanted):
    side = before.turn
    origin, target = move.from_square, move.to_square
    found={}
    def put(topic, *squares):
        if topic in wanted:
            found[topic]=list(squares) or [origin,target]
    if before.is_castling(move):put("castling")
    if before.is_en_passant(move):put("en_passant")
    if move.promotion:
        put("promotion")
        if move.promotion!=chess.QUEEN:put("underpromotion")
    piece = before.piece_type_at(origin)
    if piece==chess.PAWN and chess.square_rank(target) in ((5,6,7) if side else (0,1,2)):
        from chessbuilder.thematic_games import ahead_mask
        if not after.pawns & after.occupied_co[not side] & ahead_mask(target,side):
            put("advanced_pawn")
    victim = before.piece_at(target)
    if victim and victim.piece_type!=chess.PAWN and not before.attackers_mask(not side,target):
        put("hanging_piece")
    weak_pawn=chess.F7 if side else chess.F2
    if before.piece_at(weak_pawn)==chess.Piece(chess.PAWN,not side) and (
        target==weak_pawn or (weak_pawn in after.attacks(target) and weak_pawn not in before.attacks(origin))
    ):
        put("attack_f2_f7",origin,weak_pawn)
    king=after.king(not side)
    if after.is_check():
        if after.checkers_mask().bit_count()>1:put("double_check",origin,king)
        if (after.pawns & after.occupied_co[not side] & chess.BB_KING_ATTACKS[king]).bit_count()<=1:
            put("exposed_king",origin,king)
        if chess.square_rank(king)==(7 if side else 0):
            if chess.square_file(king)>=6:put("kingside_attack",origin,king)
            if chess.square_file(king)<=2:put("queenside_attack",origin,king)
        if ({"mate","mate1"} | GROUPS["mate_patterns"].keys()) & wanted and after.is_checkmate():
            put("mate",origin,king);put("mate1",origin,king)
            for motif in mate_patterns(after):put(motif,origin,king)
    if {"discovered_attack","clearance","xray","collinear"} & wanted:
        for sq in chess.scan_forward((after.bishops|after.rooks|after.queens)&after.occupied_co[side]):
            if sq==target:
                if chess.ray(origin,target) and (prior:=before.attacks_mask(origin) & before.occupied_co[not side] & chess.ray(origin,target)):
                    if not victim:put("collinear",origin,target,chess.msb(prior))
                continue
            diagonal=chess.square_file(sq)!=chess.square_file(origin) and chess.square_rank(sq)!=chess.square_rank(origin)
            p=after.piece_at(sq)
            if (diagonal and p.piece_type==chess.ROOK) or (not diagonal and p.piece_type==chess.BISHOP):
                continue
            targets=after.attacks_mask(sq)&after.occupied_co[not side]&chess.ray(sq,origin)
            for enemy in chess.scan_forward(targets):
                if chess.between(sq,enemy)&chess.BB_SQUARES[origin]:
                    put("discovered_attack",sq,origin,enemy);put("clearance",origin,sq,enemy)
        if "xray" in wanted and piece in (chess.BISHOP,chess.ROOK,chess.QUEEN):
            for blocker in chess.scan_forward(after.attacks_mask(target)&after.occupied_co[not side]):
                seen=after.attackers_mask(side,blocker)&chess.BB_SQUARES[target]
                revealed=after.attacks_mask(target)&after.occupied
                behind=chess.ray(target,blocker)&after.occupied_co[not side]&~revealed
                if seen and any(chess.between(target,sq)&chess.BB_SQUARES[blocker] for sq in chess.scan_forward(behind)):
                    put("xray",origin,blocker)
                    break
    if "trapped_piece" in wanted and victim and value(victim)>=3 and not before.is_check():
        enemy=before.copy(stack=False);enemy.turn=not side;enemy.ep_square=None
        if enemy.is_valid() and not enemy.is_check():
            escapes=[]
            for reply in enemy.generate_legal_moves(from_mask=chess.BB_SQUARES[target]):
                enemy.push(reply)
                escapes.append(not enemy.attackers_mask(side,reply.to_square))
                enemy.pop()
            if not any(escapes):put("trapped_piece")
    return found


def engine_motifs(board, payload, previous, wanted):
    best=payload["best"]
    side="white" if board.turn else "black"
    if payload.get("perspective")!=side or not best.get("pv") or (best.get("depth") or 0)<12:
        return {}
    try:first=chess.Move.from_uci(best["pv"][0])
    except ValueError:return {}
    if not board.is_legal(first):
        return {}
    found={}
    def put(topic):
        if topic in wanted:found[topic]=[first.from_square,first.to_square]
    score=best.get("cp")
    played=payload.get("played",{}).get("cp")
    last=(previous or {}).get("played",{}).get("cp")
    if score is not None:
        if -100<=score<=200 and played is not None and played<-200:
            put("equality");put("defensive_move")
        if 200<=score<600:put("advantage")
        if score>=600 and last is not None and last<=-600:
            missed=(previous or {}).get("best",{}).get("cp")
            if missed is not None and missed>-200:put("punishment")
    mate=best.get("mate")
    if mate and mate>0:
        put("mate");put("mate"+str(min(mate,5)))
        put(DISTANCES[min(mate,4)-1])
        if GROUPS["mate_patterns"].keys() & wanted or "quiet_move" in wanted:
            steps=legal_line(board,best["pv"][:2*mate-1])
            if steps and steps[-1][2].is_checkmate():
                for pattern in mate_patterns(steps[-1][2]):put(pattern)
                if mate>1 and not board.is_capture(first) and not board.gives_check(first):put("quiet_move")
    elif score is not None and score>=200 and set(DISTANCES) & wanted:
        alternate=[s["cp"] for s in payload.get("alternatives",[]) if s.get("cp") is not None
                   and s.get("pv") and s["pv"][0]!=first.uci()]
        if alternate and score-max(alternate)>=100:
            steps=legal_line(board,best["pv"][:12])
            starting_balance=balance(board,board.turn)
            for index in range(0,len(steps)-1,2):
                if min(balance(steps[i][2],board.turn) for i in (index,index+1))>=starting_balance+2:
                    put(DISTANCES[min(index//2,3)])
                    break
    if "zugzwang" in wanted and not board.is_check() and (score or 0)<-120 and not (board.queens|board.rooks):
        # Requires an explicit comparison with the null move evaluation.
        null_score=payload.get("null_move",{}).get("cp")
        if null_score is not None and score is not None and null_score-score>=180:put("zugzwang")
    if PV_MOTIFS & wanted:
        evidence=scan(board,best["pv"][:8],board.turn)
        for topic,event in evidence.get("confirmed",{}).items():
            if topic in PV_MOTIFS & wanted and event["at"]==1:
                put(topic)
        for topic in ("attraction","deflection","interference","overload","zwischenzug"):
            event=evidence.get("candidates",{}).get(topic)
            if event and event["at"]==1 and (mate and mate>0 or score is not None and score>=200):
                put(topic)
    return found
