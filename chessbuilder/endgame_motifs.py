"""Conservative endgame structures and witnessed move sequences."""
import os

import chess

from chessbuilder.positional_themes import ahead, rank
from chessbuilder.tactics import balance

ENDGAME_LABELS = {
    "opposition":"Oposição direta", "distant_opposition":"Oposição distante", "square":"Regra do quadrado",
    "key_squares":"Casas-chave", "rook_behind_passer":"Torre atrás do peão passado", "rook_cutoff":"Corte do rei pela torre",
    "lucena":"Estrutura de Lucena", "philidor":"Estrutura de Philidor", "wrong_bishop":"Bispo errado e peão de torre",
    "pawn_race":"Corrida de peões", "queen_pawn_seventh":"Dama contra peão na sétima", "fortress":"Fortaleza com defesa de peões",
    "triangulation":"Triangulação", "stalemate":"Afogamento", "zugzwang":"Zugzwang",
}
ENDGAME_MOVES = {"triangulation","stalemate"}
TABLEBASE_THEMES = {"fortress","zugzwang"}


def endgame_position(board,side,wanted):
    if not wanted:return {}
    own=board.occupied_co[side];enemy=board.occupied_co[not side]
    pawns=board.pawns&own;temp=board.pawns&enemy
    king=board.king(side);other=board.king(not side)
    king_distance=chess.square_distance(king,other)
    file=chess.square_file(king)
    found={}
    def put(topic,*squares):
        if topic in wanted:found.setdefault(topic,list(squares))

    if board.pawns and not (board.knights|board.bishops|board.queens|board.rooks):
        if file==chess.square_file(other) or chess.square_rank(king)==chess.square_rank(other):
            if king_distance==2:put('opposition',king,other)
            if king_distance in (4,6):put('distant_opposition',king,other)
        if pawns.bit_count()==1 and not temp:
            pawn=chess.lsb(pawns);progress=rank(pawn,side);pf=chess.square_file(pawn)
            goal=chess.square(pf,7 if side else 0)
            moves=7-progress-(progress==1 and not board.piece_at(pawn+(8 if side else -8)))
            if chess.square_distance(other,goal)>moves-int(board.turn!=side):put('square',pawn,goal,other)
            if pf not in (0,7) and 1<=progress<=5:
                target_rank=progress+(1 if progress>=4 else 2)
                target_rank=target_rank if side else 7-target_rank
                keys=[chess.square(f,target_rank) for f in range(pf-1,pf+2)]
                if king in keys or any(sq in board.attacks(king) for sq in keys):put('key_squares',pawn,*keys)
        for pawn in chess.scan_forward(pawns):
            for their in chess.scan_forward(temp):
                if chess.square_file(pawn)!=chess.square_file(their) and min(rank(pawn,side),rank(their,not side))>=4 and not ahead(pawn,side)&temp and not ahead(their,not side)&pawns:
                    put('pawn_race',pawn,their)

    for pawn in chess.scan_forward(pawns):
        file=chess.square_file(pawn)
        promotion=chess.square(file,7 if side else 0)
        for rook in board.pieces(chess.ROOK,side):
            if chess.square_file(rook)==file and rank(rook,side)<rank(pawn,side) and not chess.between(rook,pawn)&board.occupied and not ahead(pawn,side)&temp:
                put('rook_behind_passer',rook,pawn)
        if (board.queens&enemy).bit_count()==1 and own.bit_count()==2 and enemy.bit_count()==2 and rank(pawn,side)==6:
            put('queen_pawn_seventh',pawn,chess.lsb(board.queens&enemy))
        if file in (0,7) and own.bit_count()==3 and (board.bishops&own).bit_count()==1 and enemy.bit_count()==1:
            bishop=chess.lsb(board.bishops&own)
            if bool(chess.BB_SQUARES[bishop]&chess.BB_LIGHT_SQUARES)!=bool(chess.BB_SQUARES[promotion]&chess.BB_LIGHT_SQUARES):
                if chess.square_distance(other,promotion)<=2:put('wrong_bishop',bishop,pawn,promotion,other)
        if own.bit_count()==3 and enemy.bit_count()==2 and (board.rooks&own).bit_count()==(board.rooks&enemy).bit_count()==1:
            defender=chess.lsb(board.rooks&enemy)
            rook=chess.lsb(board.rooks&own)
            if rank(pawn,side)==6 and file not in (0,7) and king==promotion and abs(chess.square_file(other)-file)>=2:
                put('lucena',pawn,king,rook,other)
            if rank(defender,side)==5 and rank(pawn,side) in (3,4) and rank(other,side)>=6 and abs(chess.square_file(other)-file)<=1:
                put('philidor',pawn,defender,other)
            if min(chess.square_file(king),chess.square_file(other))<chess.square_file(rook)<max(chess.square_file(king),chess.square_file(other)):
                if (board.attacks_mask(rook)&chess.BB_FILES[chess.square_file(rook)]).bit_count()>=5:
                    put('rook_cutoff',rook,other)

    if wanted&TABLEBASE_THEMES and os.environ.get('CHESSBUILDER_SYZYGY_DIR') and board.occupied.bit_count()<=7 and not board.is_check():
        from chessbuilder.endgames import exact_value

        if side==board.turn:
            actual=exact_value(board)
            if actual and actual['source']=='syzygy' and actual['effective'] is not None:
                if actual['effective']==0 and balance(board,side)<=-2 and pawns and any(
                    board.attacks_mask(king)&chess.BB_SQUARES[p] for p in chess.scan_forward(pawns)
                ):
                    put('fortress',king,*chess.scan_forward(pawns))
                if 'zugzwang' in wanted and board.ep_square is None and actual['effective']<1:
                    free=board.copy(stack=False);free.turn=not side
                    if free.is_valid() and not free.is_check():
                        other_value=exact_value(free)
                        if other_value and other_value['effective'] is not None and -other_value['effective']>actual['effective']:
                            put('zugzwang',king,other)
    return found


def endgame_move(after,wanted):
    move=after.peek()
    if 'stalemate' in wanted and after.is_stalemate():
        return {'stalemate':[move.to_square,after.king(after.turn)]}
    if 'triangulation' in wanted and len(after.move_stack)>=5 and after.piece_type_at(move.to_square)==chess.KING:
        earlier=after.copy(stack=5)
        own_moves=[]
        for i in range(5):
            ply=earlier.pop()
            if not i%2:
                if earlier.piece_type_at(ply.from_square)!=chess.KING:return {}
                own_moves.append(ply.from_square)
        if len(set(own_moves))==3 and earlier.board_fen()==after.board_fen() and earlier.turn!=after.turn:
            return {'triangulation':list(reversed(own_moves))}
    return {}
