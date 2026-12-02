"""Conservative display metadata for historical games; never rewrite original PGN."""
import io
import re
import chess.pgn

ONLINE=re.compile(r"chess\.com|lichess|chess24|internet|\bonline\b|playchess|titled tuesday|speed chess championship|chessbrah|chessclub",re.I)
SPECIAL=re.compile(r"\bsimul\b|simultaneous|simult[aâ]nea|exhibition|blindfold|odds|deep blue|deeper blue|deep junior|deep fritz|computer|handicap|consultation|advanced chess",re.I)
MATCH=re.compile(r"\bmatch\b|\bcandidates?\b.*\b(?:qf|sf|final|quarterfinal|semifinal)\s*\d*\b",re.I)
TITLE=re.compile(r"\bworld\s*(?:ch(?:ess)?\s*)?(?:championship|champ|ch)\b|\bworldchamp\b",re.I)
# Title tournaments/knockouts are not bilateral matches.
TITLE_TOURNAMENT_YEARS={"1948","1998","1999","2000","2001","2002","2004","2005","2007"}
NON_MATCH=re.compile(r"team|olympiad|round robin|tournament|rapid|blitz|knockout|\bko\b|women|junior",re.I)

def year_from(*values):
    for value in values:
        m=re.search(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)",value or "")
        if m:return m[1]
    return "Ano não informado"

def event_metadata(event,pgn,white,black,played_at=None,round_=None):
    h=chess.pgn.read_headers(io.StringIO(pgn or "")) or {}
    raw=(event or h.get("Event") or "").strip()
    site=(h.get("Site") or "").strip()
    year=year_from(h.get("Date"),h.get("EventDate"),played_at,raw,site)
    combined=" ".join([raw,site,white or "",black or ""])
    online=bool(ONLINE.search(combined))
    special=bool(SPECIAL.search(combined))
    is_match=(bool(MATCH.search(raw)) and not bool(NON_MATCH.search(raw))) or bool(re.search(r"\bCandidates?\b.*\b(?:QF|SF|Final)\d*\b",raw,re.I))
    title_match=bool(TITLE.search(raw)) and year.isdigit() and year not in TITLE_TOURNAMENT_YEARS and not NON_MATCH.search(raw)
    is_match=is_match or title_match
    # Historical event records before widespread online play or explicit physical site.
    physical=(year.isdigit() and int(year)<1990) or bool(site and site not in ("?","-","Internet") and not online)
    category="other" if special else "online" if online else "otb" if physical else "other"
    label=raw if raw and raw!="?" else "Evento não informado"
    m=re.search(r"\b(?:candidates?|candidatos)\s*[- ]?\s*(qf|sf|f|final|quarterfinal|semifinal)\s*\d*\b",raw,re.I)
    if m:
        stage={"qf":"Quartas de final","quarterfinal":"Quartas de final","sf":"Semifinal","semifinal":"Semifinal","f":"Final","final":"Final"}[m[1].lower()]
        opponents=" × ".join(sorted([white,black],key=str.casefold))
        label=f"Matches de Candidatos — {stage} · {opponents}"
        is_match=True
    elif re.fullmatch(r"candidates?(?: tournament)?",raw,re.I):label="Torneio de Candidatos"
    elif title_match:
        label="Campeonato Mundial — "+" × ".join(sorted([white,black],key=str.casefold))
    elif special and re.search(r"deep blue|deeper blue",combined,re.I):label="Match Kasparov × Deep Blue";is_match=True
    if is_match and not m and not title_match and not re.search(r"deep blue|deeper blue",combined,re.I):
        label=raw+" · "+" × ".join(sorted([white,black],key=str.casefold))
    return {"event":label,"year":year,"raw_event":raw,"site":site,"category":category,"is_match":int(is_match)}

def ensure_metadata(c,corpus_id):
    c.execute("""CREATE TABLE IF NOT EXISTS historical_display_v2(
      corpus_id INTEGER NOT NULL,game_id INTEGER NOT NULL,event TEXT NOT NULL,year TEXT NOT NULL,
      raw_event TEXT NOT NULL,site TEXT NOT NULL,category TEXT NOT NULL,is_match INTEGER NOT NULL,
      PRIMARY KEY(corpus_id,game_id))""")
    c.execute("CREATE INDEX IF NOT EXISTS historical_display_v2_scope ON historical_display_v2(corpus_id,category,is_match,year,event)")
    rows=c.execute("""SELECT e.corpus_id,e.game_id,e.event,e.round,g.pgn,g.white,g.black,g.played_at
      FROM historical_entries e JOIN games g ON g.id=e.game_id
      WHERE (? IS NULL OR e.corpus_id=?) AND NOT EXISTS(SELECT 1 FROM historical_display_v2 d WHERE d.corpus_id=e.corpus_id AND d.game_id=e.game_id)""",(corpus_id,corpus_id)).fetchall()
    for row in rows:
        m=event_metadata(row["event"],row["pgn"],row["white"],row["black"],row["played_at"],row["round"])
        c.execute("INSERT OR IGNORE INTO historical_display_v2 VALUES(?,?,?,?,?,?,?,?)",(row["corpus_id"],row["game_id"],m["event"],m["year"],m["raw_event"],m["site"],m["category"],m["is_match"]))

def category_clause(category):
    if category=="matches":return "d.is_match=1",[]
    if category in ("otb","online","other"):return "d.category=?",[category]
    return "1",[]
