"""Native, original starter opening lines and a legal visual editor."""
import io
import chess
import chess.pgn
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from chessbuilder.db import connect
from chessbuilder.repertoire import graph, row

router=APIRouter(prefix="/api/opening-catalog")
# Representative lines, not a claim of exhaustive theory or engine recommendations.
CARO_LINES=[
 ("Clássica — 4...Bf5","1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Bf5 5. Ng3 Bg6 6. h4 h6 7. Nf3 Nd7 8. h5 Bh7"),
 ("Variante Karpov — 4...Nd7","1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nd7 5. Ng5 Ngf6 6. Bd3 e6 7. N1f3 Bd6"),
 ("Variante 4...Nf6 — Tartakower","1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nf6 5. Nxf6+ exf6 6. c3 Bd6 7. Bd3 O-O"),
 ("Avanço — 3...Bf5","1. e4 c6 2. d4 d5 3. e5 Bf5 4. Nf3 e6 5. Be2 c5 6. O-O Nc6"),
 ("Avanço — 3...c5","1. e4 c6 2. d4 d5 3. e5 c5 4. dxc5 Nc6 5. Nf3 Bg4"),
 ("Troca","1. e4 c6 2. d4 d5 3. exd5 cxd5 4. Bd3 Nc6 5. c3 Nf6 6. Bf4"),
 ("Ataque Panov","1. e4 c6 2. d4 d5 3. exd5 cxd5 4. c4 Nf6 5. Nc3 e6 6. Nf3 Bb4"),
 ("Dois Cavalos","1. e4 c6 2. Nc3 d5 3. Nf3 Bg4 4. h3 Bxf3 5. Qxf3 e6"),
 ("Fantasia","1. e4 c6 2. d4 d5 3. f3 dxe4 4. fxe4 e5 5. Nf3"),
 ("3.Nd2 — linha clássica","1. e4 c6 2. d4 d5 3. Nd2 dxe4 4. Nxe4 Bf5 5. Ng3 Bg6"),
 ("Ataque de dois peões","1. e4 c6 2. c4 d5 3. exd5 cxd5 4. d4 Nf6"),
]
def game_for(name, line):
    g=chess.pgn.read_game(io.StringIO('[Event "'+name+'"]\n[Result "*"]\n\n'+line+' *'))
    if g is None or g.errors:raise RuntimeError("Linha de catálogo inválida: "+name)
    return g

def export_game(g):
    return g.accept(chess.pgn.StringExporter(headers=True,variations=True,comments=True))

def catalog_pgn():
    return "\n\n".join(export_game(game_for(name,line)) for name,line in CARO_LINES)

@router.get("")
def catalog():
    return [{"key":"caro-kann","name":"Defesa Caro-Kann","color":"black","lines":len(CARO_LINES)}]

@router.get("/caro-kann")
def caro():
    return {"key":"caro-kann","name":"Defesa Caro-Kann","color":"black",
            "lines":[{"name":name,"path":[m.uci() for m in game_for(name,line).mainline_moves()]} for name,line in CARO_LINES],
            **graph(catalog_pgn())}

class Path(BaseModel):
    path:list[str]=Field(default_factory=list,max_length=200)

def play(tokens):
    b=chess.Board();sans=[]
    for token in tokens:
        try:m=b.parse_uci(token)
        except ValueError:raise HTTPException(422,"Lance ilegal: "+token)
        if not m or m not in b.legal_moves:raise HTTPException(422,"Lance ilegal: "+token)
        sans.append(b.san(m));b.push(m)
    return b,sans

@router.post("/position")
def position(body:Path):
    b,sans=play(body.path)
    return {"fen":b.fen(),"sans":sans,"legal_moves":[m.uci() for m in b.legal_moves],
            "key":" ".join(b.fen(en_passant="legal").split()[:4])}

class SaveLine(Path):
    name:str=Field(min_length=1,max_length=120)
    color:str=Field(default="black",pattern="^(white|black)$")
    repertoire_id:int|None=Field(default=None,ge=1)

@router.post("/save")
def save(body:SaveLine):
    if not body.path:raise HTTPException(422,"Jogue pelo menos um lance")
    play(body.path)
    g=chess.pgn.Game();g.headers["Event"]=body.name
    node=g
    for token in body.path:node=node.add_variation(chess.Move.from_uci(token))
    pgn=export_game(g)
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        if body.repertoire_id:
            r=row(c,body.repertoire_id)
            if r["color"]!=body.color:raise HTTPException(422,"Cor do repertório incompatível")
            existing=graph(r["pgn"])
            b=chess.Board()
            if not all_existing(existing,b,body.path):
                pgn=r["pgn"].rstrip()+"\n\n"+pgn
                graph(pgn)
                c.execute("UPDATE repertoires SET pgn=? WHERE id=?",(pgn,body.repertoire_id))
                c.execute("UPDATE training_items SET active=0 WHERE source='opening' AND json_extract(evidence,'$.repertoire_id')=?",(body.repertoire_id,))
            return {"id":body.repertoire_id}
        graph(pgn)
        rid=c.execute("INSERT INTO repertoires(name,color,pgn) VALUES(?,?,?)",(body.name,body.color,pgn)).lastrowid
        return {"id":rid}

def all_existing(g,b,path):
    for token in path:
        k=" ".join(b.fen(en_passant="legal").split()[:4])
        if token not in g["nodes"].get(k,{}).get("moves",{}):return False
        b.push_uci(token)
    return True
