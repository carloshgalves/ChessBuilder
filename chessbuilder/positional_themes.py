"""Search witnesses for positional motifs, from geometry and saved comparisons."""
from collections import defaultdict

import chess

from chessbuilder.tactics import balance, legal_line, value

POSITIONAL_LABELS = {
    "open_center":"Abertura do centro", "bayonet_attack":"Ataque à baioneta", "minority_attack":"Ataque da minoria",
    "diagonal_battery":"Bateria diagonal", "file_battery":"Bateria vertical", "alekhine_gun":"Canhão de Alekhine",
    "doubled_rooks":"Torres dobradas", "good_bishop":"Bispo bom", "bad_bishop":"Bispo mau",
    "opposite_bishops":"Bispos de cores opostas", "same_color_bishops":"Bispos de mesma cor",
    "piece_centralization":"Centralização de peça", "king_centralization":"Centralização do rei",
    "open_file":"Coluna aberta", "closed_file":"Coluna fechada", "half_open_file":"Coluna semiaberta",
    "file_control":"Controle de coluna", "diagonal_control":"Controle de diagonal", "rank_control":"Controle de fileira",
    "center_control":"Controle do centro", "queen_knight_coordination":"Coordenação de dama e cavalo",
    "piece_coordination":"Coordenação de peças", "positional_defense":"Defesa", "domination":"Dominação", "space":"Espaço",
    "pawn_phalanx":"Falange de peões", "pawn_greed":"Ganância de peão", "initiative":"Iniciativa",
    "restrict_activity":"Limitação da atividade das peças", "pawn_majority":"Maioria de peões", "king_march":"Marcha de rei",
    "improve_activity":"Melhoria da atividade das peças", "bishop_pair":"Par de bispos", "backward_pawn":"Peão atrasado",
    "blocked_pawn":"Peão bloqueado", "isolated_pawn":"Peão isolado", "passed_pawn":"Peão passado",
    "outside_passed_pawn":"Peão passado distante", "protected_passed_pawn":"Peão passado protegido",
    "penetration":"Penetração", "connected_pawns":"Peões conectados", "doubled_pawns":"Peões dobrados",
    "outpost":"Posto para o cavalo", "avoid_exchange":"Prevenção de troca", "prophylaxis":"Profilaxia",
    "rook_reposition":"Reposicionamento de torre", "king_luft":"Respiro", "opposite_castling":"Roques em alas opostas",
    "pawn_break":"Ruptura de peões", "positional_queen_sac":"Sacrifício posicional de dama",
    "positional_pawn_sac":"Sacrifício posicional de peão", "positional_piece_sac":"Sacrifício posicional de peça",
    "positional_exchange_sac":"Sacrifício posicional de qualidade", "positional_rook_sac":"Sacrifício posicional de torre",
    "king_safety":"Segurança do rei", "overprotection":"Sobreproteção", "connected_rooks":"Torres ligadas",
    "rook_on_seventh":"Torres na 7ª (2ª) fileira", "favorable_exchange":"Troca vantajosa",
}
MOVE_THEMES = {
    "open_center","bayonet_attack","minority_attack","piece_centralization","king_centralization",
    "king_march","penetration","rook_reposition","king_luft","opposite_castling","pawn_break",
}
ANALYSIS_THEMES = {
    "positional_defense","pawn_greed","initiative","restrict_activity","improve_activity",
    "avoid_exchange","prophylaxis","positional_queen_sac","positional_pawn_sac","positional_piece_sac",
    "positional_exchange_sac","positional_rook_sac","favorable_exchange",
}
BOARD_THEMES = POSITIONAL_LABELS.keys() - MOVE_THEMES - ANALYSIS_THEMES

CENTER = chess.SquareSet([chess.D4,chess.E4,chess.D5,chess.E5])
INNER = chess.SquareSet(chess.square(f,r) for f in range(2,6) for r in range(2,6))
WINGS = (chess.BB_FILE_A|chess.BB_FILE_B|chess.BB_FILE_C,chess.BB_FILE_F|chess.BB_FILE_G|chess.BB_FILE_H)
MINOR = (chess.KNIGHT,chess.BISHOP)


def rank(square, side):
    physical=chess.square_rank(square)
    return physical if side else 7-physical


def ahead(square, side):
    file=chess.square_file(square)
    files=sum(chess.BB_FILES[index] for index in range(max(0,file-1),min(8,file+2)))
    return files & ((chess.BB_ALL << (8*(chess.square_rank(square)+1))) if side else ((1 << (8*chess.square_rank(square)))-1))


def wing(square):
    file=chess.square_file(square)
    return 0 if file<3 else 1 if file>4 else None


def featured(board, side, wanted):
    """Return diagram squares that witness the positional configuration."""
    if not wanted:return {}
    found={}
    own=board.occupied_co[side];enemy=board.occupied_co[not side]
    pawns=board.pawns&own;theirs=board.pawns&enemy
    rooks=list(board.pieces(chess.ROOK,side));queen=list(board.pieces(chess.QUEEN,side))
    bishops=list(board.pieces(chess.BISHOP,side));knights=list(board.pieces(chess.KNIGHT,side))
    king=board.king(side)

    def put(key,*squares):
        if key in wanted:found.setdefault(key,list(squares))

    if len(bishops)>=2 and board.bishops & own & chess.BB_LIGHT_SQUARES and board.bishops & own & chess.BB_DARK_SQUARES:
        put("bishop_pair",*bishops)
    if len(bishops)==1 and (board.bishops&enemy).bit_count()==1:
        other=chess.lsb(board.bishops&enemy)
        same=bool(chess.BB_SQUARES[bishops[0]]&chess.BB_LIGHT_SQUARES)==bool(chess.BB_SQUARES[other]&chess.BB_LIGHT_SQUARES)
        put("same_color_bishops" if same else "opposite_bishops",bishops[0],other)

    for b in bishops:
        color=chess.BB_LIGHT_SQUARES if chess.BB_SQUARES[b]&chess.BB_LIGHT_SQUARES else chess.BB_DARK_SQUARES
        same=(pawns&color).bit_count();other=(pawns&~color).bit_count()
        activity=(board.attacks_mask(b)&~own).bit_count()
        if same>=other+2 and activity<=4:put("bad_bishop",b,*chess.scan_forward(pawns&color))
        if other>=same+2 and activity>=5:put("good_bishop",b,*chess.scan_forward(pawns&~color))

    for p in chess.scan_forward(pawns):
        file=chess.square_file(p);column=chess.BB_FILES[file]
        neighbors=0
        for f in (file-1,file+1):
            if 0<=f<8:neighbors|=chess.BB_FILES[f]
        adjacent=pawns&neighbors
        if not adjacent:put("isolated_pawn",p)
        elif adjacent&chess.BB_RANKS[chess.square_rank(p)]:
            put("pawn_phalanx",p,chess.lsb(adjacent&chess.BB_RANKS[chess.square_rank(p)]))
        linked=[s for s in chess.scan_forward(adjacent) if abs(chess.square_rank(s)-chess.square_rank(p))<=1]
        if linked:put("connected_pawns",p,*linked)
        if (pawns&column).bit_count()>1:put("doubled_pawns",*chess.scan_forward(pawns&column))
        forward=p+(8 if side else -8)
        if 0<=forward<64:
            if chess.BB_SQUARES[forward]&enemy:put("blocked_pawn",p,forward)
            if adjacent and all(rank(s,side)>rank(p,side) for s in chess.scan_forward(adjacent)) and board.attackers_mask(not side,forward)&theirs:
                put("backward_pawn",p,forward)
        if not theirs&ahead(p,side):
            put("passed_pawn",p)
            if protectors:=board.attackers_mask(side,p)&pawns:
                put("protected_passed_pawn",p,*chess.scan_forward(protectors))
            if wing(p) is not None and theirs and all(abs(chess.square_file(s)-file)>=3 for s in chess.scan_forward(theirs)):
                put("outside_passed_pawn",p)

    for mask in WINGS:
        if (pawns&mask).bit_count()>=2 and (pawns&mask).bit_count()>(theirs&mask).bit_count():
            put("pawn_majority",*chess.scan_forward(pawns&mask))

    for r in rooks:
        file=chess.BB_FILES[chess.square_file(r)]
        if not (pawns|theirs)&file:put("open_file",r)
        elif not pawns&file:put("half_open_file",r)
        elif theirs&file:put("closed_file",r)
        if rank(r,side)==6:put("rook_on_seventh",r)
        if (board.attacks_mask(r)&file&~own).bit_count()>=4 and not pawns&file:put("file_control",r)
        if (board.attacks_mask(r)&chess.BB_RANKS[chess.square_rank(r)]&~own).bit_count()>=5:put("rank_control",r)
        for other in rooks:
            if other==r:continue
            if chess.square_file(r)==chess.square_file(other) and not chess.between(r,other)&board.occupied:
                put("doubled_rooks",r,other)
            if board.attacks_mask(r)&chess.BB_SQUARES[other]:put("connected_rooks",r,other)

    by_file=defaultdict(list)
    for square in rooks+queen:by_file[chess.square_file(square)].append(square)
    for heavy in by_file.values():
        ordered=sorted(heavy,key=lambda s:rank(s,side))
        linked=[(a,b) for a,b in zip(ordered,ordered[1:]) if not chess.between(a,b)&board.occupied]
        for a,b in linked:put("file_battery",a,b)
        if len(ordered)==3 and len(linked)==2 and ordered[0] in queen and all(s in rooks for s in ordered[1:]):
            put("alekhine_gun",*ordered)

    for b in bishops:
        for q in queen:
            if abs(chess.square_file(b)-chess.square_file(q))==abs(chess.square_rank(b)-chess.square_rank(q)) and not chess.between(b,q)&board.occupied:
                put("diagonal_battery",b,q)
        if (board.attacks_mask(b)&~own).bit_count()>=7:put("diagonal_control",b)

    for n in knights:
        if rank(n,side)>=3 and chess.square_file(n) not in (0,7) and board.attackers_mask(side,n)&pawns and not theirs&ahead(n,side)&~chess.BB_FILES[chess.square_file(n)]:
            put("outpost",n)
        for q in queen:
            common=board.attacks_mask(q)&board.attacks_mask(n)&enemy
            if common:put("queen_knight_coordination",q,n,chess.lsb(common))

    if wanted&{"center_control","space"}:
        central=list(CENTER)
        controlled=[sq for sq in central if board.attackers_mask(side,sq)]
        if len(controlled)>=3 and len(controlled)>sum(bool(board.attackers_mask(not side,sq)) for sq in central):
            put("center_control",*controlled)
        territory=[sq for sq in range(64) if rank(sq,side)>=3 and not chess.BB_SQUARES[sq]&pawns
                   and board.attackers_mask(side,sq)&pawns and not board.attackers_mask(not side,sq)&theirs]
        if len(territory)>=8:put("space",*territory)

    if wanted&{"overprotection","piece_coordination","domination"}:
        for target in chess.scan_forward((own|enemy)&~board.kings):
            guards=board.attackers_mask(side,target)
            if chess.BB_SQUARES[target]&own:
                if rank(target,side)>=3 and guards.bit_count()>=3:put("overprotection",target,*chess.scan_forward(guards))
            else:
                types={board.piece_type_at(s) for s in chess.scan_forward(guards&~board.pawns)}
                if len(types)>=2:put("piece_coordination",target,*chess.scan_forward(guards))
                if guards and board.piece_type_at(target) in MINOR:
                    safe=[sq for sq in board.attacks(target) if not chess.BB_SQUARES[sq]&enemy and not board.attackers_mask(side,sq)]
                    if len(safe)<=1:put("domination",target,*chess.scan_forward(guards))

    shield=chess.BB_KING_ATTACKS[king]&pawns
    if shield.bit_count()>=3 and chess.square_file(king) in (0,1,2,6,7):
        put("king_safety",king,*chess.scan_forward(shield))
    return found


def played_position(before,move,after,wanted,castled=None):
    if not wanted:return {}
    found={};side=before.turn;origin,target=move.from_square,move.to_square
    piece=before.piece_type_at(origin);opponent=not side
    def put(key,*squares):
        if key in wanted:found[key]=list(squares or (origin,target))
    if piece in MINOR+(chess.QUEEN,chess.ROOK) and target in INNER and origin not in INNER:
        put("piece_centralization")
    if piece==chess.KING and not before.is_castling(move):
        center=tuple(CENTER)
        if min(chess.square_distance(target,s) for s in center)<min(chess.square_distance(origin,s) for s in center):
            put("king_centralization")
        prior=after.move_stack[-5::2]
        if len(prior)==3 and all(a.to_square==b.from_square for a,b in zip(prior,prior[1:])) and rank(target,side)>rank(prior[0].from_square,side)+1:
            put("king_march",prior[0].from_square,target)
    if piece in (chess.ROOK,chess.QUEEN) and rank(target,side)>=6>rank(origin,side):put("penetration")
    if piece==chess.ROOK and chess.square_file(origin)!=chess.square_file(target):
        if (after.attacks_mask(target)&~after.occupied_co[side]).bit_count()>(before.attacks_mask(origin)&~before.occupied_co[side]).bit_count():
            put("rook_reposition")
    if castled and opponent in castled and before.is_castling(move):
        if castled[opponent]!=before.is_kingside_castling(move):put("opposite_castling",target,after.king(opponent))
    if piece!=chess.PAWN:return found
    theirs=before.pawns&before.occupied_co[opponent]
    contact=after.attacks_mask(target)&theirs&~before.attacks_mask(origin)
    if contact or before.is_capture(move):put("pawn_break",origin,target,*chess.scan_forward(contact))
    if target in CENTER and (before.pawns&int(CENTER)).bit_count()>(after.pawns&int(CENTER)).bit_count():put("open_center")
    flank=wing(target)
    if flank is not None:
        mask=WINGS[flank]
        mine=(before.pawns&before.occupied_co[side]&mask).bit_count()
        their_count=(theirs&mask).bit_count()
        if contact and 0<mine<their_count:put("minority_attack",target,*chess.scan_forward(contact))
        if wing(before.king(opponent))==flank and rank(target,side)>=4 and (before.pawns&int(CENTER)).bit_count()>=2:
            put("bayonet_attack",target,before.king(opponent))
    king=before.king(side)
    if chess.square_distance(king,origin)==1 and not after.attackers_mask(opponent,origin) and not chess.BB_SQUARES[origin]&after.occupied:
        put("king_luft",king,origin)
    return found


def analysed_position(board,payload,wanted):
    """Require saved legal lines and measurable contrast for inferred plans."""
    from chessbuilder.strategy import features

    if not wanted:return {}
    best,played=payload['best'],payload['played']
    if payload.get('perspective')!=('white' if board.turn else 'black') or min(best.get('depth') or 0,played.get('depth') or 0)<12:
        return {}
    if best.get('cp') is None or played.get('cp') is None:return {}
    reference=legal_line(board,best['pv'][:7],keep_history=False)
    other=legal_line(board,played['pv'][:7],keep_history=False)
    comparison=played
    if best['pv'][:1]==played['pv'][:1]:
        comparison=next((candidate for candidate in payload.get('alternatives',())
                         if candidate.get('cp') is not None and candidate.get('pv',[])[:1]!=best['pv'][:1]),played)
        other=legal_line(board,comparison['pv'][:7],keep_history=False)
    if not reference or not other:return {}
    move=reference[0][1];side=board.turn
    result={}
    def put(key,m=move):
        if key in wanted:result[key]=([m.from_square,m.to_square],m.uci())

    if played['pv'][:1]!=best['pv'][:1] and best['cp']-played['cp']>=80:
        victim=other[0][4]
        if victim and victim.piece_type==chess.PAWN and 'pawn_greed' in wanted:
            greedy=other[0][1]
            result['pawn_greed']=([greedy.from_square,greedy.to_square],move.uci())
    n=min(len(reference),len(other))
    if n>=3 and best['cp']-comparison['cp']>=45:
        good,poor=reference[n-1][2],other[n-1][2]
        a,b=features(good,side),features(poor,side)
        initial=features(board,side)
        if a['activity']>=b['activity']+3 and a['activity']>initial['activity']:put('improve_activity')
        if a['prophylaxis']>=b['prophylaxis']+5:
            put('restrict_activity')
            if not board.is_capture(move) and not board.gives_check(move):put('prophylaxis')
        if a['king_safety']>=b['king_safety']+2 or board.is_check():put('positional_defense')
        if any(s[2].is_check() for s in reference[::2]) and a['activity']>=b['activity']+3:put('initiative')
        def trades(steps):return sum(value(s[4]) for s in steps[:min(n,5)] if s[4])
        if trades(other)>=trades(reference)+4 and not board.is_capture(move):put('avoid_exchange')
        if board.is_capture(move) and trades(reference)>=6 and balance(good,side)>=balance(board,side)-1:put('favorable_exchange')

    if len(reference)>=5 and best['cp']>=35:
        # The material deficit must survive multiple replies in a favourable non-mating line.
        start=balance(board,side)
        if all(balance(reference[i][2],side)<start for i in (1,3,4)):
            victim=next((s[4] for s in reference[:4] if s[4] and s[4].color==side),None)
            if victim:
                if victim.piece_type==chess.ROOK:
                    recaptured_minor=any(s[4] and s[4].color!=side and s[4].piece_type in MINOR for s in reference[:5])
                    put('positional_exchange_sac' if recaptured_minor else 'positional_rook_sac')
                else:
                    put({chess.QUEEN:'positional_queen_sac',chess.PAWN:'positional_pawn_sac',
                         chess.BISHOP:'positional_piece_sac',chess.KNIGHT:'positional_piece_sac'}[victim.piece_type])
    return result
