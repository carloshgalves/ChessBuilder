"""Validate personal exercise generation against a private copy of the current SQLite database."""
import argparse
import json
import os
import sqlite3
import tempfile
from pathlib import Path
from chessbuilder.db import db_path,connect,migrate
from chessbuilder.training import Generate,generate,reconstruct
from chessbuilder.tactics import legal_line

def audit(batch=100):
    source=db_path()
    if not source.is_file():raise SystemExit("Banco de dados local inexistente.")
    # SQLite backup API includes committed WAL data without copying private book PDFs.
    with tempfile.TemporaryDirectory(prefix="ktk-audit-") as tmp:
        target=Path(tmp)/"chessbuilder.sqlite3"
        with sqlite3.connect(source.as_uri()+"?mode=ro",uri=True) as src,sqlite3.connect(target) as dst:
            src.backup(dst)
        original=os.environ.get("CHESSBUILDER_DATA_DIR")
        os.environ["CHESSBUILDER_DATA_DIR"]=tmp
        try:
            migrate()
            def run():
                offset=0;counts={"added":0,"eligible":0,"unstable":0,"games_scanned":0}
                while True:
                    r=generate(Generate(limit=batch,offset=offset))
                    for key in counts:counts[key]+=r[key]
                    counts.update(games_with_analysis=r["games_with_analysis"],games_without_analysis=r["games_without_analysis"])
                    if r["next_offset"] is None:break
                    offset=r["next_offset"]
                return counts
            def inspect():
                invalid=0;keys=set();duplicates=0;total=0
                with connect() as c:
                    for row in c.execute("SELECT * FROM training_items WHERE source='personal' AND active=1"):
                        total+=1
                        key=row["item_key"]
                        if key in keys:duplicates+=1
                        keys.add(key)
                        try:
                            b=reconstruct(row["initial_fen"],json.loads(row["history"]))
                            solutions=json.loads(row["solution"])
                            if b.fen()!=row["fen"] or not solutions or any(not legal_line(b,pv) for pv in solutions):invalid+=1
                        except (ValueError,TypeError,KeyError):invalid+=1
                return {"active":total,"invalid":invalid,"duplicate_keys":duplicates}
            before=inspect();first=run();after=inspect();second=run();again=inspect()
            return {"database":"isolated SQLite copy","before":before,"first_pass":first,"after":after,"second_pass":second,"after_second_pass":again,
                    "integrity_ok":after["invalid"]==0 and again["invalid"]==0 and again["duplicate_keys"]==0 and second["added"]==0 and after["active"]==again["active"],
                    "positive_generation_observed":first["added"]>0 or after["active"]>0}
        finally:
            if original is None:os.environ.pop("CHESSBUILDER_DATA_DIR",None)
            else:os.environ["CHESSBUILDER_DATA_DIR"]=original

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--batch",type=int,default=100);args=parser.parse_args()
    if not 1<=args.batch<=1000:parser.error("batch deve estar entre 1 e 1000")
    report=audit(args.batch)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["integrity_ok"] else 1

if __name__=="__main__":raise SystemExit(main())
