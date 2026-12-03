"""Edition-specific federation metadata; never infer from current nationality."""
from collections import defaultdict
from html.parser import HTMLParser
import re
import httpx
from chessbuilder.chess_results import Page,normalized

# FIDE codes are not always ISO alpha-3.
COUNTRIES=dict(BRA="Brazil",USA="United States",CHN="China",IND="India",ESP="Spain",ENG="England",FRA="France",GER="Germany",RUS="Russia",UKR="Ukraine",NOR="Norway",ARM="Armenia",AZE="Azerbaijan",UZB="Uzbekistan",IRI="Iran",NED="Netherlands",POL="Poland",ARG="Argentina",CUB="Cuba",POR="Portugal",HUN="Hungary",ROU="Romania",SRB="Serbia",CZE="Czechia",VIE="Vietnam",SUI="Switzerland",CAN="Canada",FIDE="FIDE",FID="FIDE",ISR="Israel",AUT="Austria",SLO="Slovenia",TUR="Turkey",KAZ="Kazakhstan",GEO="Georgia",BUL="Bulgaria",CRO="Croatia",DEN="Denmark",SWE="Sweden",PER="Peru",CHI="Chile",COL="Colombia",MEX="Mexico",PAR="Paraguay",EGY="Egypt",RSA="South Africa",AUS="Australia",NZL="New Zealand",PHI="Philippines",ITA="Italy",LAT="Latvia",LTU="Lithuania",EST="Estonia",FIN="Finland",ISL="Iceland",SVK="Slovakia",MDA="Moldova",BLR="Belarus",MGL="Mongolia",TKM="Turkmenistan",KGZ="Kyrgyzstan",BAN="Bangladesh",PAK="Pakistan",INA="Indonesia",MAS="Malaysia",SGP="Singapore",ECU="Ecuador",VEN="Venezuela",URU="Uruguay",BOL="Bolivia",CRC="Costa Rica",DOM="Dominican Republic",TUN="Tunisia",MAR="Morocco",ALG="Algeria",ANG="Angola",KEN="Kenya",NGR="Nigeria",SCO="Scotland",WLS="Wales",IRL="Ireland",GRE="Greece",BEL="Belgium",LUX="Luxembourg",BIH="Bosnia and Herzegovina",MKD="North Macedonia",ALB="Albania",MNE="Montenegro",UAE="United Arab Emirates",QAT="Qatar",KSA="Saudi Arabia")
def country(value):
    if not value:return None
    value=" ".join(value.split())
    if value in ("?","-"):return None
    aliases={"united states of america":"United States","czech republic":"Czechia","turkiye":"Turkey","turkey":"Turkey","brasil":"Brazil","russian federation":"Russia","islamic republic of iran":"Iran","republic of korea":"South Korea","fide":"FIDE"}
    return COUNTRIES.get(value.upper(),aliases.get(normalized(value),value))

def name_key(name):
    return " ".join(sorted(re.findall(r"[a-z0-9]+",normalized(name))))

def explicit_federation(headers,color):
    prefix=color.capitalize()
    for suffix in ("Federation","Fed","Country","Nat"):
        v=headers.get(prefix+suffix)
        if v and v not in ("?","-"):return country(v)
    return None

class ParticipantItems(HTMLParser):
    """Capture lists, definition lists and line-separated participant blocks."""
    BLOCKS={"li","dd","p","pre"}
    def __init__(self,html):
        super().__init__(convert_charrefs=True)
        self.items=[];self.stack=[];self.sup=0
        self.feed(html)
    def handle_starttag(self,tag,attrs):
        if tag in self.BLOCKS:self.stack.append((tag,[]))
        if tag=="sup":self.sup+=1
        if tag=="br":
            for _,buf in self.stack:buf.append("\x1e")
    def handle_endtag(self,tag):
        if tag=="sup":self.sup=max(0,self.sup-1)
        if tag in self.BLOCKS:
            for i in range(len(self.stack)-1,-1,-1):
                if self.stack[i][0]!=tag:continue
                _,buf=self.stack.pop(i)
                for part in "".join(buf).split("\x1e"):
                    item=" ".join(re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]","",part).split())
                    if item:self.items.append(item)
                break
    def handle_data(self,data):
        if not self.sup:
            for _,buf in self.stack:buf.append(data)

def parse_roster(html):
    rows=[]
    # Recent editions use a table with explicit FIDE ID and federation.
    for table in Page(html).tables:
        for i,header in enumerate(table):
            h=[x.casefold().strip() for x in header]
            if not {"name","federation","seed"}.issubset(h):continue
            for row in table[i+1:]:
                if len(row)<len(h):continue
                d=dict(zip(h,row))
                if not d["seed"].isdigit() or not d["name"] or not d["federation"]:continue
                fid=d.get("fide profile","")
                rows.append(dict(name=d["name"],country=country(d["federation"]),fide=fid if fid.isdigit() else None))
            if rows:return rows
    # Older editions use enumerated participants with federation codes in parentheses.
    seen=set()
    for item in ParticipantItems(html).items:
        if "→" in item:continue
        m=re.fullmatch(r"(?:(?:0?\d+)[.\s]+)?(?:GM |IM |FM |CM |WGM |WIM )?(.+?)\s*\(([A-Z]{3,4})(?:\s*\(([^()]+)\))?\)\s*,?\s*(?:(?:GM|IM|FM|CM|WGM|WIM|untitled)\s*,?\s*)?(\d{3,4})(?:\b.*)?",item)
        if not m:continue
        name,code,label,_=m.groups()
        name=re.sub(r"\s+\(?(?:GM|IM|FM|CM|WGM|WIM)\)?$","",name).strip()
        if not name or len(name)>100 or not re.search(r"[A-Za-z]",name):continue
        # Preserve FIDE neutral representation even if historical flag code differs.
        fed="FIDE" if label=="FIDE" else country(code if code in COUNTRIES else label or code)
        identity=(name_key(name),fed)
        if identity in seen:continue
        seen.add(identity);rows.append(dict(name=name,country=fed,fide=None))
    return rows

def roster_url(year):
    return f"https://en.wikipedia.org/wiki/Chess_World_Cup_{year}"

def fetch_roster(year):
    url=roster_url(year);data=bytearray()
    with httpx.stream("GET",url,timeout=30,follow_redirects=False,headers={"User-Agent":"ChessBuilder/0.1 (historical chess statistics)"}) as res:
        res.raise_for_status()
        for chunk in res.iter_bytes():
            data.extend(chunk)
            if len(data)>8_000_000:raise ValueError("Lista de participantes excede limite")
    rows=parse_roster(data.decode("utf-8",errors="replace"))
    if len(rows)<50:raise ValueError("Lista histórica de participantes não reconhecida")
    return rows

def roster_lookup(rows):
    byid=defaultdict(set);byname=defaultdict(set)
    for row in rows:
        if not row.get("country"):continue
        byname[name_key(row["name"])].add(row["country"])
        if row.get("fide"):byid[row["fide"]].add(row["country"])
    def lookup(name,fide=None):
        values=byid.get(fide) or byname.get(name_key(name))
        return next(iter(values)) if values and len(values)==1 else None
    return lookup
