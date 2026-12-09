from typing import Literal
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
 ("Dois Cavalos com 2.Cf3","1. e4 c6 2. Nf3 d5 3. Nc3 Bg4 4. h3 Bxf3 5. Qxf3 e6"),
]
EXTRA_FAMILIES=[["sicilian","Defesa Siciliana","black",[["Najdorf","e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6"],["Dragão","e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 g6"],["Clássica","e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 Nc6"],["Sveshnikov","e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 Nf6 Nc3 e5"],["Taimanov","e4 c5 Nf3 e6 d4 cxd4 Nxd4 Nc6"],["Kan","e4 c5 Nf3 e6 d4 cxd4 Nxd4 a6"],["Fechada","e4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7"],["Alapin","e4 c5 c3 Nf6 e5 Nd5"],["Rossolimo","e4 c5 Nf3 Nc6 Bb5"]]],["french","Defesa Francesa","black",[["Avanço","e4 e6 d4 d5 e5 c5 c3 Nc6"],["Winawer","e4 e6 d4 d5 Nc3 Bb4 e5 c5"],["Clássica","e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7"],["Tarrasch","e4 e6 d4 d5 Nd2 c5"],["Troca","e4 e6 d4 d5 exd5 exd5"]]],["ruy-lopez","Abertura Espanhola","white",[["Fechada","e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6"],["Berlim","e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4"],["Aberta","e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Nxe4"],["Troca","e4 e5 Nf3 Nc6 Bb5 a6 Bxc6 dxc6"],["Marshall","e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O c3 d5"]]],["italian","Abertura Italiana","white",[["Giuoco Piano","e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4"],["Pianissimo","e4 e5 Nf3 Nc6 Bc4 Bc5 d3 Nf6 c3 d6"],["Dois Cavalos","e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5"],["Evans","e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3"]]],["scotch","Abertura Escocesa","white",[["Clássica","e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5"],["Schmidt","e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6"],["Gambito Escocês","e4 e5 Nf3 Nc6 d4 exd4 Bc4"]]],["petroff","Defesa Petroff","black",[["Clássica","e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4"],["Steinitz","e4 e5 Nf3 Nf6 d4 Nxe4"]]],["qga","Gambito da Dama Aceito","black",[["Clássica","d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5"],["3.e4","d4 d5 c4 dxc4 e4 e5"]]],["qgd","Gambito da Dama Recusado","black",[["Ortodoxa","d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O"],["Troca","d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5"],["Tarrasch","d4 d5 c4 e6 Nc3 c5 cxd5 exd5"],["Lasker","d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 Ne4"]]],["slav","Defesa Eslava e Semieslava","black",[["Eslava","d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5"],["Troca","d4 d5 c4 c6 cxd5 cxd5"],["Semieslava Meran","d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Bd3 dxc4 Bxc4 b5"],["Semieslava Botvinnik","d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 Bg5 dxc4 e4 b5"]]],["kings-indian","Defesa Índia do Rei","black",[["Clássica","d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5"],["Sämisch","d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O"],["Fianqueto","d4 Nf6 c4 g6 Nf3 Bg7 g3 O-O Bg2 d6"],["Quatro Peões","d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f4 O-O"]]],["queens-indian","Defesa Índia da Dama","black",[["Fianqueto","d4 Nf6 c4 e6 Nf3 b6 g3 Bb7 Bg2 Be7"],["4.a3","d4 Nf6 c4 e6 Nf3 b6 a3 Bb7"]]],["nimzo-indian","Defesa Nimzo-Índia","black",[["Rubinstein","d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O"],["Clássica","d4 Nf6 c4 e6 Nc3 Bb4 Qc2 O-O"],["Sämisch","d4 Nf6 c4 e6 Nc3 Bb4 a3 Bxc3+ bxc3"]]],["grunfeld","Defesa Grünfeld","black",[["Troca","d4 Nf6 c4 g6 Nc3 d5 cxd5 Nxd5 e4 Nxc3 bxc3 Bg7"],["Russa","d4 Nf6 c4 g6 Nc3 d5 Nf3 Bg7 Qb3 dxc4 Qxc4 O-O"]]],["benoni","Defesa Benoni","black",[["Moderna","d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6"],["Gambito Benko","d4 Nf6 c4 c5 d5 b5 cxb5 a6"]]],["dutch","Defesa Holandesa","black",[["Leningrado","d4 f5 g3 Nf6 Bg2 g6 Nf3 Bg7 O-O O-O"],["Stonewall","d4 f5 g3 Nf6 Bg2 e6 Nf3 d5"],["Clássica","d4 f5 g3 Nf6 Bg2 e6 Nf3 Be7"]]],["english","Abertura Inglesa","white",[["Simétrica","c4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7"],["Siciliana invertida","c4 e5 Nc3 Nf6 g3 d5 cxd5 Nxd5"],["Quatro Cavalos","c4 e5 Nc3 Nf6 Nf3 Nc6"]]],["reti","Abertura Réti","white",[["Réti","Nf3 d5 c4 e6 g3 Nf6"],["Gambito Réti","Nf3 d5 c4 dxc4 e3"]]],["pirc-modern","Defesas Pirc e Moderna","black",[["Pirc clássica","e4 d6 d4 Nf6 Nc3 g6 Nf3 Bg7"],["Ataque Austríaco","e4 d6 d4 Nf6 Nc3 g6 f4 Bg7"],["Moderna","e4 g6 d4 Bg7 Nc3 d6"]]],["scandinavian","Defesa Escandinava","black",[["Dama em a5","e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6"],["Dama em d6","e4 d5 exd5 Qxd5 Nc3 Qd6"],["2...Nf6","e4 d5 exd5 Nf6 d4 Nxd5"]]],["alekhine","Defesa Alekhine","black",[["Moderna","e4 Nf6 e5 Nd5 d4 d6 Nf3"],["Quatro Peões","e4 Nf6 e5 Nd5 d4 d6 c4 Nb6 f4"],["Troca","e4 Nf6 e5 Nd5 d4 d6 c4 Nb6 exd6"]]]]
FAMILIES={"caro-kann":("Defesa Caro-Kann","black",CARO_LINES)}
FAMILIES.update({key:(name,color,lines) for key,name,color,lines in EXTRA_FAMILIES})
FAMILIES["four-knights"]=("Abertura dos Quatro Cavalos","white",[
    ("Espanhola","e4 e5 Nf3 Nc6 Nc3 Nf6 Bb5 Bb4 O-O O-O"),
    ("Escocesa","e4 e5 Nf3 Nc6 Nc3 Nf6 d4 exd4 Nxd4 Bb4"),
    ("Italiana","e4 e5 Nf3 Nc6 Nc3 Nf6 Bc4 Nxe4 Nxe4 d5"),
])

ALIASES={"ruy-lopez":["Ruy Lopez"],"petroff":["Petrov","Defesa Russa"]}
# The Marshall is defined by ...d5. The two preceding moves can also lead
# to other lines of the Spanish Opening.
VARIANT_PLIES={"ruy-lopez":{"Marshall":16}}

def game_for(name, line):
    g=chess.pgn.read_game(io.StringIO('[Event "'+name+'"]\n[Result "*"]\n\n'+line+' *'))
    if g is None or g.errors:raise RuntimeError("Linha de catálogo inválida: "+name)
    return g

def export_game(g):
    return g.accept(chess.pgn.StringExporter(headers=True,variations=True,comments=True))

def variation(key,game):
    name=game.headers["Event"]
    path=[]
    sans=[]
    board=game.board()
    for move in game.mainline_moves():
        path.append(move.uci())
        sans.append(board.san(move))
        board.push(move)
    result={"name":name,"path":path,"sans":sans}
    if plies:=VARIANT_PLIES.get(key,{}).get(name):
        result["variant_plies"]=plies
    return result

@router.get("")
def catalog():
    return [{"key":key,"name":name,"color":color,"lines":len(lines),"aliases":ALIASES.get(key,[]),
             "variations":[variation(key,game_for(title,san)) for title,san in lines]}
            for key,(name,color,lines) in FAMILIES.items()]

@router.get("/family/{key}")
def family(key:str):
    if key not in FAMILIES:raise HTTPException(404,"Abertura não encontrada")
    name,color,lines=FAMILIES[key]
    games=[game_for(title,san) for title,san in lines]
    return {"key":key,"name":name,"color":color,"lines":[variation(key,game) for game in games],
            **graph("\n\n".join(export_game(game) for game in games))}

@router.get("/caro-kann")
def caro():return family("caro-kann")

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

class CatalogPractice(Path):
    line:int|None=Field(default=None,ge=0)
    color:Literal["white","black"]|None=None

@router.post("/family/{key}/practice")
def practice(key:str,body:CatalogPractice):
    from chessbuilder.training import insert_item,digest
    if key not in FAMILIES:raise HTTPException(404,"Abertura não encontrada")
    name,default_color,lines_=FAMILIES[key];color=body.color or default_color
    if body.line is not None and body.line>=len(lines_):raise HTTPException(422,"Variante inválida")
    choices=list(enumerate(lines_)) if body.line is None else [(body.line,lines_[body.line])]
    games=[]
    for i,(title,san) in choices:
        game=game_for(title,san)
        moves=list(game.mainline_moves())
        if [m.uci() for m in moves[:len(body.path)]]==body.path:
            games.append((i,title,game.board(),moves))
    if not games:raise HTTPException(422,"Nenhuma linha de treino nesta sequência")
    ids=[]
    with connect() as c:
        for i,title,board,moves in games:
            while moves and board.turn!=(color=="white"):board.push(moves.pop(0))
            if len(moves)%2==0:moves=moves[:-1]
            if not moves:continue
            solution=[m.uci() for m in moves]
            item_key=digest(["catalog-practice-v1",key,i,color,solution])
            insert_item(c,"opening",None,None,None,board,"opening_line",[key], [solution],{"title":name+" — "+title,"mode":"line","catalog_key":key},None,item_key)
            c.execute("UPDATE training_items SET active=1 WHERE item_key=?",(item_key,))
            ids.append(c.execute("SELECT id FROM training_items WHERE item_key=?",(item_key,)).fetchone()[0])
    return {"item_ids":ids}
