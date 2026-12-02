"""Local, review-first recognition of cropped book diagrams."""
import hashlib
import io
import json
import tempfile
import re
import shutil
import subprocess
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Literal
import chess
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import BaseModel,Field,model_validator
from chessbuilder.books import folder,material,candidate
from chessbuilder.db import connect
from chessbuilder.diagram_constraints import reconstruct_labels
from chessbuilder.diagram_style import rank_style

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
    turn:Literal["auto","w","b"]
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

def refine_grid(image,crop):
    """Small grid alignment search based on alternating corner backgrounds."""
    _,_,np=dependencies()
    arr=np.asarray(image,dtype=np.float32);x,y,r,b=crop
    cw,ch=r-x,b-y
    if min(cw,ch)<160:return crop
    # Use corner interiors to avoid pieces and ignore fine printed hatching.
    step=max(1,round(min(cw,ch)/160))
    shifts=(-2*step,-step,0,step,2*step)
    rows,cols=np.indices((8,8));mask=(rows+cols)%2==0
    best=crop;best_score=-float("inf")
    for dx in shifts:
        for dy in shifts:
            for inset in (-step,0,step,2*step):
                a,d,e,g=x+dx+inset,y+dy+inset,r+dx-inset,b+dy-inset
                if a<0 or d<0 or e>arr.shape[1] or g>arr.shape[0]:continue
                sx,sy=(e-a)/8,(g-d)/8
                samples=[]
                for fx,fy in ((.13,.13),(.87,.13),(.13,.87),(.87,.87)):
                    xx=np.clip(np.rint(a+(cols+fx)*sx).astype(int),0,arr.shape[1]-1)
                    yy=np.clip(np.rint(d+(rows+fy)*sy).astype(int),0,arr.shape[0]-1)
                    samples.append(arr[yy,xx])
                vals=np.median(samples,axis=0)
                score=abs(vals[mask].mean()-vals[~mask].mean())-.5*(vals[mask].std()+vals[~mask].std())-.4*(abs(dx)+abs(dy)+abs(inset))
                if score>best_score:best_score=score;best=(a,d,e,g)
    return best

def extract_cells(image,region):
    _,Image,np=dependencies()
    w,h=image.size
    crop=(round(region.x*w),round(region.y*h),round((region.x+region.width)*w),round((region.y+region.height)*h))
    crop=refine_grid(image,crop)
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

def features(pixels):
    _,_,np=dependencies()
    arr=np.asarray(pixels,dtype=np.float32).reshape(-1,SIZE,SIZE)
    border=np.concatenate([arr[:,:3,:].reshape(len(arr),-1),arr[:,-3:,:].reshape(len(arr),-1),arr[:,:,:3].reshape(len(arr),-1),arr[:,:,-3:].reshape(len(arr),-1)],axis=1)
    bg=np.median(border,axis=1)[:,None,None]
    residual=arr-bg
    # Suppress fine halftone / hatch patterns without destroying solid outlines.
    smooth=(residual[:,1:-1,1:-1]*4+residual[:,:-2,1:-1]+residual[:,2:,1:-1]+residual[:,1:-1,:-2]+residual[:,1:-1,2:])/8
    residual=residual.copy();residual[:,1:-1,1:-1]=smooth
    # Signed foreground preserves light/dark piece interiors; edges encode silhouette.
    dx=np.diff(arr,axis=2,append=arr[:,:,-1:]);dy=np.diff(arr,axis=1,append=arr[:,-1:,:])
    edge=np.sqrt(dx*dx+dy*dy)
    return residual.reshape(len(arr),-1),edge.reshape(len(arr),-1)

def classify(cells,templates,orientation,turn,preview=False):
    _,_,np=dependencies()
    matches=[];board=chess.Board(None);uncertain=[]
    # Calibrations supplied by the user take precedence. For uncalibrated books,
    # a matching printed style is evaluated before generic screen artwork.
    style=None
    if not any(t.get('calibrated') for t in templates):
        try:style=rank_style(cells)
        except ImportError:pass
    banks={}
    for p in (() if style else (0,1)):
        group=[t for t in templates if t["parity"]==p]
        raw=np.asarray([t["pixels"] for t in group],dtype=np.float32)
        if len(group):
            fg,edge=features(raw);banks[p]=(group,raw,fg,edge)
    for i,cell in enumerate(cells):
        sq=square(i,orientation);distances={}
        if style is not None:distances=dict(style[i])
        elif parity(sq) in banks:
            group,bank,fg,edges=banks[parity(sq)]
            has_calibrated=any(x.get("calibrated") for x in group)
            cell=np.asarray(cell,dtype=np.float32);cf,ce=features([cell])
            # Compare both background-invariant foreground and original image.
            errors=.35*np.mean((bank-cell)**2,axis=1)+.50*np.mean((fg-cf)**2,axis=1)+.15*np.mean((edges-ce)**2,axis=1)
            for t,d in zip(group,errors):
                label=t["piece"];cost=float(d)+(0 if t.get("calibrated") else .001 if has_calibrated else 0)
                distances[label]=min(cost,distances.get(label,float("inf")))
        # Empty squares must not win merely by matching the gray background.
        if style is None and "." in distances and len(distances)>1:
            img=np.asarray(cell).reshape(SIZE,SIZE)
            center=img[5:-5,5:-5]
            # Compare central dark ink against the border, allowing textured squares.
            border=np.concatenate([img[:4,:].ravel(),img[-4:,:].ravel(),img[:,:4].ravel(),img[:,-4:].ravel()])
            threshold=float(np.median(border))-.22
            excess=float(np.mean(center<threshold)-np.mean(border<threshold))
            if excess>.12:distances["."]+=min(.012,excess*.025)
        ranked=sorted(distances.items(),key=lambda p:(p[1],p[0]))
        best,error=ranked[0] if ranked else (".",1)
        margin=ranked[1][1]-error if len(ranked)>1 else 0
        accepted=len(ranked)>1 and (error<=.006 and margin>=.0004 if style is not None else error<=.018 and margin>=.002)
        name=chess.square_name(sq)
        if (accepted or preview) and best!=".":board.set_piece_at(sq,chess.Piece.from_symbol(best))
        if not accepted:uncertain.append(name)
        matches.append({"square":name,"piece":best if accepted else None,"guess":best,"error":round(error,5),"margin":round(margin,5),"alternatives":[{"piece":k,"error":round(v,5)} for k,v in ranked[:3]],"all_alternatives":[{"piece":k,"error":v} for k,v in ranked]})
    repairs=[]
    if preview and style is None:
        labels=reconstruct_labels(matches,turn)
        if labels is not None:
            for m in matches:
                sq=chess.parse_square(m["square"]);new=labels[sq]
                if new!=m["guess"]:
                    repairs.append({"square":m["square"],"from":m["guess"],"to":new})
                    m["guess"]=new;m["piece"]=None;uncertain.append(m["square"])
                    board.set_piece_at(sq,None if new=="." else chess.Piece.from_symbol(new))
    for m in matches:m.pop("all_alternatives",None)
    # Legal constraints flag suspicious predictions, never silently invent a king.
    for color in (chess.WHITE,chess.BLACK):
        king="K" if color else "k"
        if len(board.pieces(chess.KING,color))!=1:
            for m in matches:
                if m["guess"]==king or any(a["piece"]==king for a in m["alternatives"]):uncertain.append(m["square"])
        for sq in board.pieces(chess.PAWN,color):
            if chess.square_rank(sq) in (0,7):uncertain.append(chess.square_name(sq))
    valid_turns=[]
    for side in ("w","b"):
        board.turn=side=="w"
        if board.is_valid():valid_turns.append(side)
    inferred=turn if turn in ("w","b") else valid_turns[0] if len(valid_turns)==1 else None
    board.turn=(inferred or "w")=="w";board.castling_rights=0;board.ep_square=None
    return {"fen":board.fen(),"uncertain":sorted(set(uncertain)),"matches":matches,"legal_shape":board.is_valid(),"approved":False,"turn_detected":inferred,"turn_source":"manual" if turn!="auto" else "legal_position" if inferred else "unknown","valid_turns":valid_turns,"repairs":repairs,"recognizer":"printed-style" if style is not None else "calibrated" if any(t.get("calibrated") for t in templates) else "generic"}

def caption_turn(text):
    text=unicodedata.normalize("NFKD",text.lower())
    text="".join(c for c in text if not unicodedata.combining(c))
    white=r"(?:white\s+(?:to\s+move|plays|moves)|(?:as\s+)?brancas\s+(?:jogam|a jogar|movem)|(?:las\s+)?blancas\s+(?:juegan|mueven)|weiss\s+(?:am zug|zieht)|blancs\s+(?:jouent|au trait))"
    black=r"(?:black\s+(?:to\s+move|plays|moves)|(?:as\s+)?pretas\s+(?:jogam|a jogar|movem)|(?:las\s+)?negras\s+(?:juegan|mueven)|schwarz\s+(?:am zug|zieht)|noirs\s+(?:jouent|au trait))"
    w,b=bool(re.search(white,text)),bool(re.search(black,text))
    return "w" if w and not b else "b" if b and not w else None

def nearby_caption(mid,region):
    pdfium,_,_=dependencies()
    with connect() as c:m=material(c,mid)
    doc=pdfium.PdfDocument(str(folder()/(m["digest"]+".pdf")))
    try:
        pg=doc[region.page-1]
        try:
            w,h=pg.get_size();tp=pg.get_textpage()
            try:
                x1,x2=region.x*w,(region.x+region.width)*w
                y1,y2=(1-region.y-region.height)*h,(1-region.y)*h
                return " ".join(tp.get_text_bounded(left=x1,bottom=max(0,a),right=x2,top=min(h,b)) for a,b in ((y1-.045*h,y1),(y2,y2+.035*h)) if max(0,a)<min(h,b))
            finally:tp.close()
        finally:pg.close()
    finally:doc.close()

def triangle_turn(image,region):
    """Recognize the conventional filled down / outlined up marker at board right."""
    if image is None:return None
    _,_,np=dependencies()
    try:import cv2
    except ImportError:return None
    w,h=image.size;side=region.width*w
    x=round((region.x+region.width)*w);y=round(region.y*h);bottom=round((region.y+region.height)*h)
    pad=max(3,round(side*.18));depth=max(5,round(side*.12))
    found=set()
    for edge,expected in ((y,"b"),(bottom,"w")):
        top=max(0,edge-depth if expected=="w" else edge-round(depth*.18))
        end=min(h,edge+round(depth*.18) if expected=="w" else edge+depth)
        arr=np.asarray(image.crop((x,top,min(w,x+pad),end)),dtype=np.uint8)
        if arr.size<20:continue
        _,bw=cv2.threshold(arr,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
        contours,_=cv2.findContours(bw,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            a,bb,c,d=cv2.boundingRect(contour)
            if min(c,d)<max(4,side*.025) or max(c,d)>side*.13 or not .65<c/d<1.8:continue
            if a<1 or a+c>=arr.shape[1] or bb<1 or bb+d>=arr.shape[0]:continue
            hull=cv2.convexHull(contour);poly=cv2.approxPolyDP(hull,.10*cv2.arcLength(hull,True),True)
            if len(poly)!=3:continue
            pts=sorted(poly.reshape(-1,2).tolist(),key=lambda z:z[1])
            up=abs(pts[1][1]-pts[2][1])<d*.35 and pts[1][1]-pts[0][1]>d*.45
            down=abs(pts[0][1]-pts[1][1])<d*.35 and pts[2][1]-pts[1][1]>d*.45
            mask=np.zeros_like(bw);cv2.drawContours(mask,[hull],0,255,-1)
            ink=float(np.mean(bw[mask>0]>0))
            if expected=="b" and down and ink>.72:found.add("b")
            if expected=="w" and up and .12<ink<.72:found.add("w")
    return next(iter(found)) if len(found)==1 else None

def resolve_turn(mid,region,image,templates,turn):
    cells=extract_cells(image,region)
    if turn!="auto":return classify(cells,templates,region.orientation,turn,preview=True)
    try:caption=nearby_caption(mid,region)
    except (OSError,ValueError,RuntimeError):caption=""
    detected=caption_turn(caption)
    if not detected and not caption.strip() and image is not None and shutil.which("tesseract"):
        w,h=image.size
        strips=[]
        for a,b in ((region.y-.035,region.y),(region.y+region.height,region.y+region.height+.045)):
            if max(0,a)>=min(1,b):continue
            strip=image.crop((round(region.x*w),round(max(0,a)*h),round((region.x+region.width)*w),round(min(1,b)*h)))
            if min(strip.size)<5:continue
            out=io.BytesIO();strip.save(out,format="PNG")
            try:
                proc=subprocess.run(["tesseract","stdin","stdout","-l","eng+por","--psm","6"],input=out.getvalue(),capture_output=True,timeout=5)
                if proc.returncode==0:strips.append(proc.stdout.decode(errors="replace"))
            except (OSError,subprocess.TimeoutExpired):pass
        detected=caption_turn(" ".join(strips))
    marker=triangle_turn(image,region)
    conflict=bool(marker and detected and marker!=detected)
    detected=None if conflict else detected or marker
    result=classify(cells,templates,region.orientation,detected or "auto",preview=True)
    if conflict:
        result["turn_detected"]=None;result["turn_source"]="caption_conflict"
    if detected:
        result["turn_source"]="symbol" if marker else "caption"
        if detected not in result.get("valid_turns",[]):result["turn_source"]="caption_conflict";result["turn_detected"]=None
    return result

def recognition_templates(mid,calibration):
    generic=generic_templates()
    if not calibration:return generic
    return [{**t,"calibrated":True} for t in load_calibration(mid,calibration)["templates"]]+generic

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
    templates=recognition_templates(mid,body.calibration)
    result=resolve_turn(mid,body.region,render(mid,body.region.page),templates,body.turn)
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
        levels=(95,130,165,195,220,245,255) if parity_==0 else (180,220,245,255)
        for gray in levels:
            templates.append({"piece":".","parity":parity_,"pixels":np.full(SIZE*SIZE,gray/255,dtype=np.float32).tolist()})
    for style in ("cburnett","merida","chessnut","spatial","celtic"):
        for symbol in "KQRBNPkqrbnp":
            path=root/style/(("w" if symbol.isupper() else "b")+symbol.upper()+".svg")
            if not path.is_file():continue
            try:
                art=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=path.read_bytes(),output_width=64,output_height=64))).convert("RGBA")
            except Exception:continue
            for size in (20,24,28,30,32):
                glyph=art.resize((size,size),Image.Resampling.LANCZOS)
                for parity_ in (0,1):
                    for gray in ((95,130,165,195,220,245,255) if parity_==0 else (180,220,245,255)):
                        canvas=Image.new("RGBA",(SIZE,SIZE),(gray,gray,gray,255))
                        canvas.paste(glyph,((SIZE-size)//2,(SIZE-size)//2),glyph)
                        templates.append({"piece":symbol,"parity":parity_,"pixels":(np.asarray(canvas.convert("L"),dtype=np.float32).reshape(-1)/255).tolist()})
    if len({x["piece"] for x in templates})<13:raise HTTPException(503,"Conjuntos locais de peças incompletos")
    return templates

class AutoFill(BaseModel):
    turn:Literal["auto","w","b"]="auto"
    calibration:str|None=Field(default=None,pattern="^[a-f0-9]{64}$")
    orientation:Literal["white","black"]="white"

@router.post("/{mid}/fill/{page}")
def fill_page(mid:int,page:int,body:AutoFill):
    scanned=scan_page(mid,page)
    im=render(mid,page)
    templates=recognition_templates(mid,body.calibration)
    proposals=[]
    for item in scanned["candidates"]:
        region=Region(**{**item["region"],"orientation":body.orientation})
        result=resolve_turn(mid,region,im,templates,body.turn)
        proposals.append({"id":item["id"],**result})
    with connect() as c:
        for item in proposals:
            row=candidate(c,item["id"])
            if row["status"]!="draft" or (row["fen"] and not (row["note"] or "").startswith("Prévia automática")):continue
            note="Prévia automática; lado a jogar: "+str(item.get("turn_detected") or "não identificado — confirme manualmente")+". Fonte: "+str(item.get("turn_source","manual"))+". Confira peças e orientação. Casas incertas: "+(", ".join(item["uncertain"]) or "nenhuma segundo o classificador")+"."
            c.execute("UPDATE book_candidates SET fen=?,note=? WHERE id=?",(item["fen"],note,item["id"]))
    return {"candidates":proposals,"generic":not bool(body.calibration)}
