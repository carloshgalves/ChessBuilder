"""Bounded reconstruction of uncertain diagram labels; every repair remains a draft."""
import chess

def reconstruct_labels(matches,turn="auto"):
    """Find the cheapest legal hypothesis without overriding strong visual evidence.

    Costs are distances, not probabilities. Keep alternatives for human review.
    """
    if len(matches)!=64:return None
    options={}
    original={}
    for m in matches:
        sq=chess.parse_square(m["square"])
        original[sq]=m["guess"]
        candidates={x["piece"]:float(x["error"]) for x in m.get("all_alternatives",m.get("alternatives",[]))}
        best=float(m["error"])
        candidates.setdefault(m["guess"],best)
        # Strong matches are immutable unless the original symbol itself is impossible.
        allowed={k:v for k,v in candidates.items() if v<=best+.018 and
                 not (k.lower()=="p" and chess.square_rank(sq) in (0,7))}
        if m.get("piece") is not None and m["guess"] in allowed:
            allowed={m["guess"]:allowed[m["guess"]]}
        if not allowed:return None
        options[sq]=allowed

    def board_for(labels):
        board=chess.Board(None)
        for sq,p in labels.items():
            if p!=".":board.set_piece_at(sq,chess.Piece.from_symbol(p))
        return board

    def legal_sides(board):
        result=[]
        for side in ("w","b"):
            if turn!="auto" and side!=turn:continue
            board.turn=side=="w"
            if board.is_valid():result.append(side)
        return result

    def cost(labels):return sum(options[s][v] for s,v in labels.items())
    if all(original[s] in options[s] for s in original) and legal_sides(board_for(original)):
        # Still examine nearby king alternatives only when the existing board is invalid.
        return original
    kings=[]
    for label in ("K","k"):
        candidates=[(v-min(o.values()),sq) for sq,o in options.items() if (v:=o.get(label)) is not None]
        candidates.sort()
        kings.append(candidates[:8])
    best=None;best_cost=float("inf")
    for _,wk in kings[0]:
        for _,bk in kings[1]:
            if wk==bk or chess.square_distance(wk,bk)<=1:continue
            labels={wk:"K",bk:"k"};possible=True
            for sq,o in options.items():
                if sq in labels:continue
                available=[(v,k) for k,v in o.items() if k not in ("K","k")]
                if not available:possible=False;break
                labels[sq]=min(available)[1]
            if not possible:continue
            # Respect material limits by trying cheaper alternative labels.
            for upper in (True,False):
                pawn="P" if upper else "p"
                def own(k):return k!="." and k.isupper()==upper
                for predicate,limit in ((lambda k:k==pawn,8),(own,16)):
                    while sum(predicate(v) for v in labels.values())>limit:
                        replacements=[(v-options[sq][k],sq,alt) for sq,k in labels.items()
                                      if predicate(k) and k not in ("K","k")
                                      for alt,v in options[sq].items()
                                      if alt not in ("K","k") and not predicate(alt)]
                        if not replacements:possible=False;break
                        _,sq,alt=min(replacements);labels[sq]=alt
                    if not possible:break
                if not possible:break
            if not possible:continue
            base=cost(labels)
            if base>=best_cost:continue
            # If the minimal reconstruction fails a check/material constraint, try
            # changing one or two uncertain cells; limit search to closest alternatives.
            if legal_sides(board_for(labels)):
                best,best_cost=labels,base;continue
            changes=sorted((v-options[sq][k],sq,alt) for sq,k in labels.items()
                           if k not in ("K","k") for alt,v in options[sq].items()
                           if alt!=k and alt not in ("K","k"))[:12]
            for i,(delta,sq,alt) in enumerate(changes):
                trial={**labels,sq:alt}
                if base+delta<best_cost and legal_sides(board_for(trial)):
                    best,best_cost=trial,base+delta
                for delta2,sq2,alt2 in changes[i+1:]:
                    if sq==sq2 or base+delta+delta2>=best_cost:continue
                    trial2={**trial,sq2:alt2}
                    if legal_sides(board_for(trial2)):best,best_cost=trial2,base+delta+delta2
    return best
