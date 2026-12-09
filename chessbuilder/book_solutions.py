"""Locate numbered solutions in local PDFs and replay their notation against a diagram."""
import re
import shutil
import unicodedata
from collections import defaultdict
from contextlib import closing
from functools import lru_cache

import chess
from fastapi import HTTPException

from chessbuilder.book_lines import playable_lines
from chessbuilder.db import connect, db_path

FIGURINES = str.maketrans({
    "♔": "K", "♚": "K", "♕": "Q", "♛": "Q", "♖": "R", "♜": "R",
    "♗": "B", "♝": "B", "♘": "N", "♞": "N",
    "¢": "K", "£": "Q", "¦": "R", "¥": "B", "¤": "N", "†": "+", "×": "x",
})
SOLUTION_MARK = "\uf0fc"
HEADING = re.compile(r"(?m)^[ \t]*(\d{1,4})[.)][ \t]+(?=(?:[^\W\d_]\.\s*)*[^\W\d_]{2,}\b)")
SAN = r"(?:[O0]-[O0](?:-[O0])?|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|(?:[a-h]x)?[a-h][1-8](?:=?[QRBN])?)[+#]?"
MOVES = re.compile(
    rf"(?<![\w-])(?:(?P<number>\d{{1,3}})\s*(?P<dots>\.[ .]*?)\s*)?(?P<san>{SAN})(?![\w-])"
    rf"|(?P<mark>[{SOLUTION_MARK}✓✔])"
)
SEPARATOR = re.compile(r"[\s!?+±µ²³–=.,;:()\[\]-]*")
REFERENCE = re.compile(
    r"\b(?:solutions?|solucoes|respostas?|resoluciones|losungen)"
    r"\s*(?:on\s+|na\s+|en\s+)?(?:pages?|paginas?|seite|p\.)?\s*(\d{1,4})\b",
    re.I,
)


def solution_lines(board, text):
    """Accept legal numbered lines and their marked endpoints, without following game prose."""
    text = text.translate(FIGURINES).replace("…", "...")
    has_marks = bool(re.search(rf"[{SOLUTION_MARK}✓✔]", text))
    tokens = list(MOVES.finditer(text))
    paths, marked, line, positions = [], [], [], [board]
    origin = last_end = None
    blocked = False
    for token in tokens:
        if token["mark"]:
            if line and not blocked and (SEPARATOR.fullmatch(text[last_end:token.start()])
                                          or text[last_end:token.start()].strip() in ("mate", "checkmate")):
                marked.append(line.copy())
            continue
        numbered = token["number"] is not None
        if origin is None and not numbered:
            continue
        if origin is not None and not has_marks and not SEPARATOR.fullmatch(text[last_end:token.start()]):
            break
        if numbered:
            ply_number = 2 * int(token["number"]) + (token["dots"].count(".") >= 2)
            if origin is None:
                if bool(ply_number % 2) == board.turn:
                    return []
                origin = ply_number
            index = ply_number - origin
            if not 0 <= index <= len(line):
                blocked = True
                continue
        elif blocked or not SEPARATOR.fullmatch(text[last_end:token.start()]):
            continue
        else:
            index = len(line)
        position = positions[index].copy(stack=False)
        if text[token.end():].startswith(("??", "?!")):
            if not line:
                return []
            blocked = True
            continue
        try:
            move = position.parse_san(token["san"])
        except ValueError:
            if not line:
                return []
            blocked = True
            continue
        if line and index < len(line):
            paths.append(line)
        position.push(move)
        line = [*line[:index], move.uci()]
        positions = [*positions[:index + 1], position]
        last_end = token.end()
        blocked = False
    if has_marks:
        return playable_lines(marked)
    return playable_lines([*paths, line])


@lru_cache(maxsize=4)
def digital_index(database, mid, digest):
    with connect(database) as c:
        pages = {row["page"]: row["text"] for row in c.execute(
            "SELECT page,text FROM book_pages WHERE material_id=? ORDER BY page", (mid,)
        )}
    index = defaultdict(list)
    printed_pages = defaultdict(list)
    for page, text in pages.items():
        for number, section in numbered_sections(text):
            index[number].append((page, section))
        heading = next((line.strip() for line in text.splitlines() if line.strip()), "")
        printed = re.match(r"^(\d{1,4})(?:\s|$)", heading)
        if printed:
            printed_pages[int(printed[1])].append(page)
    return pages, index, printed_pages


def numbered_sections(text):
    matches = list(HEADING.finditer(text))
    for i, match in enumerate(matches):
        start = text.find("\n", match.end())
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        if 0 <= start < end:
            yield int(match[1]), text[start:end]


def diagram_number(mid, row, *, allow_ocr=True):
    from chessbuilder import books, diagrams

    if re.fullmatch(r"\d{1,4}", row["label"].strip()):
        return int(row["label"])
    crop = diagrams.candidate_region(mid, row["id"])["region"]
    if not crop:
        return None
    x, y, w, h = (crop[key] for key in ("x", "y", "width", "height"))
    left, right = max(0, x - .32*w), x - .12*w
    top, bottom = max(0, y - .04*h), y + .16*h
    if left >= right:
        return None
    with diagrams.open_pdf_page(mid, row["page"]) as page, closing(page.get_textpage()) as text:
        width, height = page.get_size()
        digits = text.get_text_bounded(left=left*width, right=right*width,
                                        bottom=(1-bottom)*height, top=(1-top)*height).strip()
        digits = "\n".join(line.strip() for line in digits.splitlines()
                           if re.fullmatch(r"\d{1,4}", line.strip()))
    if not digits and allow_ocr and shutil.which("tesseract"):
        image = diagrams.render(mid, row["page"])
        width, height = image.size
        clip = image.crop((round(left*width), round(top*height), round(right*width), round(bottom*height)))
        digits = books.ocr_image(clip, psm=7).strip()
    return int(digits) if re.fullmatch(r"\d{1,4}", digits) else None


def single_solution(entries, board):
    matches = {}
    for page, text in entries:
        lines = solution_lines(board, text)
        if lines:
            matches.setdefault(tuple(sorted(map(tuple, lines))), (page, lines))
    return next(iter(matches.values())) if len(matches) == 1 else None


def find_book_solution(row, board, *, allow_ocr=True):
    """Return the physical PDF page and variants only when the association is unique."""
    from chessbuilder import books

    if not row["page"] or not board.is_valid():
        return None
    mid = row["material_id"]
    with connect() as c:
        book = books.material(c, mid)
    if book["format"] != "pdf":
        return None
    try:
        number = diagram_number(mid, row, allow_ocr=allow_ocr)
    except (HTTPException, OSError, ValueError, RuntimeError):
        return None
    if number is None:
        return None
    pages, index, printed_pages = digital_index(db_path(), mid, book["digest"])
    with connect() as c:
        cached = {}
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='book_ocr_pages'").fetchone():
            cached = {item["page"]: item["text"] for item in c.execute(
                "SELECT page,text FROM book_ocr_pages WHERE material_id=?", (mid,)
            )}
    can_ocr = allow_ocr and shutil.which("tesseract")
    text = pages.get(row["page"], "")
    if not text.strip():
        text = cached.get(row["page"], "")
    if not text.strip() and can_ocr:
        try:
            text = books.ocr_page(mid, row["page"])["ocr_text"]
        except HTTPException:
            pass
    clean = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
    hinted = []
    if row["solution_page"]:
        hinted.append(row["solution_page"])
    for match in REFERENCE.finditer(clean):
        printed = int(match[1])
        if printed > row["page"] - 5:
            hinted.extend(printed_pages.get(printed) or [printed, printed + 1, printed - 1])
    known = list(index.get(number, ()))
    known.extend((p, section) for p, text in cached.items()
                 for n, section in numbered_sections(text) if n == number)
    if hinted:
        selected = single_solution(((p, section) for p, section in known if p in hinted), board)
        if selected:
            return selected
    selected = single_solution(((p, section) for p, section in known if p >= row["page"]), board)
    if selected:
        return selected
    if not can_ocr:
        return None
    ocr_entries = []
    for page in list(dict.fromkeys(hinted))[:6]:
        if not 1 <= page <= book["pages"]:
            continue
        if pages.get(page, "").strip() or page in cached:
            continue
        try:
            text = books.ocr_page(mid, page)["ocr_text"]
        except HTTPException:
            continue
        ocr_entries.extend((page, section) for n, section in numbered_sections(text) if n == number)
    return single_solution(ocr_entries, board)
