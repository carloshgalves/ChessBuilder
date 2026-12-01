"""Local, review-first recognition of cropped book diagrams."""
import hashlib
import io
import json
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Literal
import chess
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field,model_validator
from chessbuilder.books import folder,material,candidate
from chessbuilder.db import connect

router=APIRouter(prefix="/api/diagrams")
VERSION="template-v1"
SIZE=32
def dependencies():
    try:
        import pypdfium2 as pdfium
        from PIL import Image
        import numpy as np
    except ImportError as exc:raise HTTPException(503,"Instale o extra diagrams: pip install -e '.[diagrams]'") from exc
    return pdfium,Image,np

class Region(BaseModel):
    page:int=Field(ge=1,le=1500)
    x:float=Field(ge=0,lt=1)
    y:float=Field(ge=0,lt=1)
    width:float=Field(gt=.02,le=1)
    height:float=Field(gt=.02,le=1)
    orientation:Literal["white","black"]="white"
    @model_validator(mode="after")
    def inside(self):
        if self.x+self.width>1.000001 or self.y+self.height>1.000001:raise ValueError("Recorte fora da página")
        return self

class Calibrate(BaseModel):
    region:Region
    fen:str=Field(max_length=120)
    previous:str|None=Field(default=None,pattern="^[a-f0-9]{64}$")

class Recognize(BaseModel):
    region:Region
    candidate_id:int=Field(ge=1)
    turn:Literal["w","b"]
    calibration:str|None=Field(default=None,pattern="^[a-f0-9]{64}$")

def render(mid,page):
    pdfium,Image,np=dependencies()
    with connect() as c:m=material(c,mid)
    if m["format"]!="pdf" or not 1<=page<=m["pages"]:raise HTTPException(422,"Página PDF inválida")
    path=folder()/(m["digest"]+".pdf")
    if not path.is_file():raise HTTPException(404,"PDF indisponível")
    doc=pdfium.PdfDocument(str(path))
    try:
        pg=doc[page-1]
        try:
            w,h=pg.get_size()
            if min(w,h)<=0:raise ValueError("Página inválida")
            bitmap=pg.render(scale=min(2.5,2000/max(w,h)))
            try:return bitmap.to_pil().convert("L").copy()
            finally:bitmap.close()
        finally:pg.close()
    finally:doc.close()

def extract_cells(image,region):
    _,Image,np=dependencies()
    w,h=image.size
    crop=(round(region.x*w),round(region.y*h),round((region.x+region.width)*w),round((region.y+region.height)*h))
    cropped=image.crop(crop)
    cw,ch=cropped.size
    if min(cw,ch)<160 or not .85<=cw/ch<=1.15:raise HTTPException(422,"Selecione o quadrado interno de 8×8 casas (mínimo 160 pixels)")
    cells=[]
    for row in range(8):
        for col in range(8):
            tile=cropped.crop((round(col*cw/8),round(row*ch/8),round((col+1)*cw/8),round((row+1)*ch/8)))
            # Discard a narrow border to reduce printed grid interference.
            tw,th=tile.size;pad=max(1,round(min(tw,th)*.04))
            tile=tile.crop((pad,pad,tw-pad,th-pad)).resize((SIZE,SIZE),Image.Resampling.BILINEAR)
            cells.append(np.asarray(tile,dtype=np.float32).reshape(-1)/255)
    return cells

def square(i,orientation):
    return chess.square(7-i%8,i//8) if orientation=="black" else chess.square(i%8,7-i//8)
def parity(sq):return (chess.square_file(sq)+chess.square_rank(sq))%2
def make_templates(cells,fen,orientation):
    b=chess.Board(fen)
    if not b.is_valid():raise HTTPException(422,"FEN de calibração inválida")
    templates=[]
    for i,cell in enumerate(cells):
        sq=square(i,orientation);p=b.piece_at(sq)
        templates.append({"piece":p.symbol() if p else ".", "parity":parity(sq),"pixels":cell.tolist()})
    if len({t["piece"] for t in templates})<5:raise HTTPException(422,"Calibração precisa de maior variedade de peças")
    return templates

def classify(cells,templates,orientation,turn,preview=False):
    _,_,np=dependencies()
    matches=[];board=chess.Board(None);uncertain=[]
    banks={p:([t["piece"] for t in templates if t["parity"]==p],np.asarray([t["pixels"] for t in templates if t["parity"]==p],dtype=np.float32)) for p in (0,1)}
    for i,cell in enumerate(cells):
        sq=square(i,orientation);distances={}
        labels,bank=banks[parity(sq)]
        if len(labels):
            for label,d in zip(labels,np.mean((bank-cell)**2,axis=1)):
                distances[label]=min(float(d),distances.get(label,float("inf")))
        ranked=sorted(distances.items(),key=lambda p:(p[1],p[0]))
        best,error=ranked[0] if ranked else (".",1)
        margin=ranked[1][1]-error if len(ranked)>1 else 0
        # Scores are residuals, not calibrated probabilities.
        accepted=len(ranked)>1 and error<=.018 and margin>=.002
        name=chess.square_name(sq)
        if (accepted or preview) and best!=".":board.set_piece_at(sq,chess.Piece.from_symbol(best))
        if not accepted:uncertain.append(name)
        matches.append({"square":name,"piece":best if accepted else None,"guess":best,"error":round(error,5),"margin":round(margin,5)})
    board.turn=turn=="w";board.castling_rights=0;board.ep_square=None
    return {"fen":board.fen(),"uncertain":uncertain,"matches":matches,"legal_shape":board.is_valid(),"approved":False}

@router.get("/{mid}/page/{page}")
def page_image(mid:int,page:int):
    im=render(mid,page);out=io.BytesIO();im.save(out,format="PNG")
    return Response(out.getvalue(),media_type="image/png",headers={"Cache-Control":"no-store"})

def calibration_path(mid,digest):
    return folder()/f"diagram-{mid}-{digest}.json"

def load_calibration(mid,sha):
    path=calibration_path(mid,sha)
    if not path.is_file():raise HTTPException(404,"Calibração inexistente")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise HTTPException(409,"Calibração alterada")
    data=json.loads(raw)
    if data.get("version")!=VERSION:raise HTTPException(409,"Versão de calibração incompatível")
    if "samples" not in data:data["samples"]=[{"region":data["region"],"fen":data["fen"]}]
    return data

@router.post("/{mid}/calibrate")
def calibrate(mid:int,body:Calibrate):
    try:templates=make_templates(extract_cells(render(mid,body.region.page),body.region),body.fen,body.region.orientation)
    except ValueError as exc:raise HTTPException(422,"FEN inválida") from exc
    samples=[{"region":body.region.model_dump(),"fen":body.fen}]
    if body.previous:
        previous=load_calibration(mid,body.previous)
        if len(previous["templates"])>=512:raise HTTPException(422,"Limite de oito diagramas de calibração")
        templates=previous["templates"]+templates
        samples=previous["samples"]+samples
    payload={"version":VERSION,"samples":samples,"templates":templates}
    raw=json.dumps(payload,separators=(",",":")).encode();sha=hashlib.sha256(raw).hexdigest()
    path=calibration_path(mid,sha)
    with tempfile.NamedTemporaryFile(dir=folder(),delete=False) as f:
        f.write(raw);tmp=f.name
    from pathlib import Path
    Path(tmp).replace(path)
    return {"calibration":sha,"classes":sorted({t["piece"] for t in templates}),"samples":len(samples)}

@router.post("/{mid}/recognize")
def recognize(mid:int,body:Recognize):
    with connect() as c:
        r=candidate(c,body.candidate_id)
        if r["material_id"]!=mid or r["status"] not in ("draft","position"):raise HTTPException(409,"Selecione um rascunho do material")
        if r["page"]!=body.region.page:raise HTTPException(422,"Página do candidato não coincide")
    templates=load_calibration(mid,body.calibration)["templates"] if body.calibration else generic_templates()
    result=classify(extract_cells(render(mid,body.region.page),body.region),templates,body.region.orientation,body.turn,preview=True)
    # No database changes here. The existing editor requires manual approval.
    return {**result,"provenance":{"material_id":mid,"candidate_id":body.candidate_id,"region":body.region.model_dump(),"calibration":body.calibration,"version":VERSION,"generic":not bool(body.calibration)}}

def suggest_regions(image):
    """Find axis-aligned, alternating chessboard-like square regions. Proposals only."""
    _,_,np=dependencies()
    try:import cv2
    except ImportError as exc:raise HTTPException(503,"Instale opencv-python-headless para localizar diagramas automaticamente") from exc
    arr=np.asarray(image,dtype=np.uint8);h,w=arr.shape
    # Closing joins borders and nearby squares; use multiple scales for different layouts.
    proposals=[]
    for block in (3,7,13):
        edges=cv2.Canny(arr,35,100)
        joined=cv2.morphologyEx(edges,cv2.MORPH_CLOSE,np.ones((block,block),np.uint8))
        contours,_=cv2.findContours(joined,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x,y,cw,ch=cv2.boundingRect(contour)
            if min(cw,ch)<160 or not .91<=cw/ch<=1.10 or cw>w*.99 or ch>h*.99:continue
            # Sample backgrounds near corners of each cell, away from most printed pieces.
            tile=arr[y:y+ch,x:x+cw];means=[]
            for r in range(8):
                for col in range(8):
                    cell=tile[round(r*ch/8):round((r+1)*ch/8),round(col*cw/8):round((col+1)*cw/8)]
                    a,b=cell.shape;dy=max(1,a//5);dx=max(1,b//5)
                    means.append(float(np.median(np.concatenate([cell[1:dy+1,1:dx+1].ravel(),cell[-dy-1:-1,-dx-1:-1].ravel()]))))
            means=np.array(means).reshape(8,8)
            parity=np.indices((8,8)).sum(axis=0)%2==0
            delta=abs(float(np.mean(means[parity])-np.mean(means[~parity])))
            noise=float(np.std(means[parity])+np.std(means[~parity]))/2
            if delta<12 or delta/(noise+5)<.8:continue
            proposals.append((delta/(noise+5),x,y,cw,ch))
    result=[]
    for score,x,y,cw,ch in sorted(proposals,reverse=True):
        if any(abs(x/w-q["x"])<.025 and abs(y/h-q["y"])<.025 and abs(cw/w-q["width"])<.04 for q in result):continue
        result.append({"x":x/w,"y":y/h,"width":cw/w,"height":ch/h,"score":round(score,2)})
        if len(result)>=20:break
    return result

@router.get("/{mid}/suggest/{page}")
def suggest(mid:int,page:int):
    return {"page":page,"regions":suggest_regions(render(mid,page)),"warning":"Regiões candidatas; confirme o quadrado interno e a orientação. Não são diagramas aprovados."}

@router.get("/{mid}/calibrations")
def calibrations(mid:int):
    with connect() as c:material(c,mid)
    items=[]
    for path in folder().glob(f"diagram-{mid}-*.json"):
        sha=path.stem.rsplit("-",1)[-1]
        if len(sha)!=64:continue
        try:payload=load_calibration(mid,sha)
        except (HTTPException,ValueError,OSError):continue
        items.append({"calibration":sha,"samples":len(payload["samples"]),"classes":len({t["piece"] for t in payload["templates"]})})
    return sorted(items,key=lambda x:(-x["samples"],x["calibration"]))[:50]

@router.post("/{mid}/scan/{page}")
def scan_page(mid:int,page:int):
    """Create stable, unapproved draft positions from page-region proposals."""
    image=render(mid,page)
    regions=suggest_regions(image)
    # Group nearby top edges into rows, then read from left to right.
    regions.sort(key=lambda x:(round(x["y"]/.045),x["x"]))
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS book_diagram_regions(candidate_id INTEGER PRIMARY KEY REFERENCES book_candidates(id),region TEXT NOT NULL)")
        c.execute("BEGIN IMMEDIATE") if not c.in_transaction else None
        m=material(c,mid)
        result=[]
        for region in regions:
            # Coordinate-derived label keeps repeat scans idempotent for identical proposals.
            key=hashlib.sha256(json.dumps([page,*[round(region[k],4) for k in ("x","y","width","height")]]).encode()).hexdigest()[:12]
            label=f"Página {page} — diagrama {key}"
            c.execute("INSERT OR IGNORE INTO book_candidates(material_id,label,page) VALUES(?,?,?)",(mid,label,page))
            cid=c.execute("SELECT id FROM book_candidates WHERE material_id=? AND label=?",(mid,label)).fetchone()[0]
            r={k:region[k] for k in ("x","y","width","height")}
            r.update(page=page,orientation="white")
            c.execute("INSERT OR IGNORE INTO book_diagram_regions VALUES(?,?)",(cid,json.dumps(r)))
            result.append({"id":cid,"region":r})
    return {"candidates":result,"warning":"Regiões candidatas; nenhuma posição publicada."}

@router.get("/{mid}/region/{cid}")
def candidate_region(mid:int,cid:int):
    with connect() as c:
        r=candidate(c,cid)
        if r["material_id"]!=mid:raise HTTPException(404,"Diagrama não pertence ao material")
        c.execute("CREATE TABLE IF NOT EXISTS book_diagram_regions(candidate_id INTEGER PRIMARY KEY REFERENCES book_candidates(id),region TEXT NOT NULL)")
        row=c.execute("SELECT region FROM book_diagram_regions WHERE candidate_id=?",(cid,)).fetchone()
        return {"region":json.loads(row[0]) if row else None}

@lru_cache(maxsize=1)
def generic_templates():
    """Bootstrap proposals from the already bundled piece artwork, not a trained OCR model."""
    _,Image,np=dependencies()
    try:import cairosvg
    except (ImportError,OSError) as exc:raise HTTPException(503,"Instale CairoSVG e libcairo2 para reconhecimento inicial.") from exc
    root=Path(__file__).resolve().parent.parent/"frontend"/"public"/"piece-assets"
    templates=[]
    for parity_ in (0,1):
        # A range of printed gray squares and light squares.
        levels=(95,130,165,195,220) if parity_==0 else (220,245,255)
        for gray in levels:
            templates.append({"piece":".","parity":parity_,"pixels":np.full(SIZE*SIZE,gray/255,dtype=np.float32).tolist()})
    for style in ("cburnett","merida","chessnut","spatial","celtic"):
        for symbol in "KQRBNPkqrbnp":
            path=root/style/(("w" if symbol.isupper() else "b")+symbol.upper()+".svg")
            if not path.is_file():continue
            try:
                art=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=path.read_bytes(),output_width=64,output_height=64))).convert("RGBA")
            except Exception:continue
            for size in (25,30,34,40):
                glyph=art.resize((size,size),Image.Resampling.LANCZOS)
                for parity_ in (0,1):
                    for gray in ((95,130,165,195,220) if parity_==0 else (220,245,255)):
                        canvas=Image.new("RGBA",(SIZE,SIZE),(gray,gray,gray,255))
                        canvas.paste(glyph,((SIZE-size)//2,(SIZE-size)//2),glyph)
                        templates.append({"piece":symbol,"parity":parity_,"pixels":(np.asarray(canvas.convert("L"),dtype=np.float32).reshape(-1)/255).tolist()})
    if len({x["piece"] for x in templates})<13:raise HTTPException(503,"Conjuntos locais de peças incompletos")
    return templates

class AutoFill(BaseModel):
    turn:Literal["w","b"]="w"
    calibration:str|None=Field(default=None,pattern="^[a-f0-9]{64}$")
    orientation:Literal["white","black"]="white"

@router.post("/{mid}/fill/{page}")
def fill_page(mid:int,page:int,body:AutoFill):
    scanned=scan_page(mid,page)
    im=render(mid,page)
    templates=load_calibration(mid,body.calibration)["templates"] if body.calibration else generic_templates()
    proposals=[]
    for item in scanned["candidates"]:
        region=Region(**{**item["region"],"orientation":body.orientation})
        result=classify(extract_cells(im,region),templates,region.orientation,body.turn,preview=True)
        proposals.append({"id":item["id"],**result})
    with connect() as c:
        for item in proposals:
            row=candidate(c,item["id"])
            if row["status"]!="draft" or row["fen"]:continue
            note="Prévia automática; confirme peças, orientação e lado a jogar. Casas incertas: "+(", ".join(item["uncertain"]) or "nenhuma segundo o classificador")+"."
            c.execute("UPDATE book_candidates SET fen=?,note=? WHERE id=?",(item["fen"],note,item["id"]))
    return {"candidates":proposals,"generic":not bool(body.calibration)}
