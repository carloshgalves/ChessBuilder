import json
import chess
from chessbuilder.db import migrate,connect
from chessbuilder.importer import parse,store
from chessbuilder.training import generate,Generate

def test_newer_unanalysed_games_do_not_starve_generation(tmp_path,monkeypatch):
    monkeypatch.setenv("CHESSBUILDER_DATA_DIR",str(tmp_path))
    migrate()
    for i,san in enumerate(["a3","h3","b3"]):
        g,p=next(parse('[White "Alice"]\n[Black "Bob"]\n[Result "*"]\n\n1. '+san+' *'))
        store(g,p,username="Alice")
    a={"perspective":"white","settings":{"level":"deep"},"best":{"cp":200,"mate":None,"depth":15,"pv":["e2e4","e7e5"]},"played":{"cp":-100,"mate":None,"depth":15,"pv":["a2a3","e7e5"]},"alternatives":[]}
    with connect() as c:
        c.execute("UPDATE games SET played_at='2020-01-01' WHERE id=1")
        c.execute("UPDATE games SET played_at='2025-01-01' WHERE id<>1")
        jid=c.execute("INSERT INTO jobs(game_id,settings,status,next_ply) VALUES(1,'{}','done',2)").lastrowid
        c.execute("INSERT INTO move_analysis VALUES(?,?,?)",(jid,1,json.dumps(a)))
    result=generate(Generate(limit=1))
    assert result["added"]==1
    assert result["games_scanned"]==1
    assert result["games_without_analysis"]==2
    assert result["next_offset"] is None
    assert generate(Generate(limit=1))["added"]==0
