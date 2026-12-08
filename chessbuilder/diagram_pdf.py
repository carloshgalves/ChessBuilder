"""Read chess pieces and turn markers from a PDF's positioned text glyphs."""
from contextlib import closing
from ctypes import create_string_buffer
from typing import NamedTuple

import chess

# The same piece has a lowercase glyph for a light square and uppercase
# for a dark square. The font encodes these glyphs in the private-use range.
MERIDA_PIECES = dict(zip("pnbrkqomvtlw", "PNBRKQpnbrkq"))
WINGDINGS_TURNS = {0xF071: "▼", 0xF072: "△"}


class Glyph(NamedTuple):
    x: float
    y: float
    width: float
    height: float
    symbol: str


def diagram_glyphs(page):
    """Return the glyphs and their centers in image-relative coordinates."""
    from pypdfium2 import PdfiumError, raw

    if page.get_rotation():
        return []
    left, bottom, right, top = page.get_bbox()
    width, height = right - left, top - bottom
    if min(width, height) <= 0:
        return []

    glyphs = []
    name = create_string_buffer(128)
    try:
        with closing(page.get_textpage()) as text:
            for index in range(text.count_chars()):
                code = raw.FPDFText_GetUnicode(text, index)
                if code != ord(" ") and not 0xF020 <= code <= 0xF07E:
                    continue
                length = raw.FPDFText_GetFontInfo(text, index, name, len(name), None)
                if not 0 < length <= len(name):
                    continue
                font = name.value.rsplit(b"+", 1)[-1]
                if font == b"Chess-Merida-Regular":
                    symbol = chr(code & 0x7F)
                elif font == b"Wingdings3" and code in WINGDINGS_TURNS:
                    symbol = WINGDINGS_TURNS[code]
                else:
                    continue
                x0, y0, x1, y1 = text.get_charbox(index, loose=font == b"Chess-Merida-Regular")
                advance = x1 - x0
                glyphs.append(Glyph((x0 + advance / 2 - left) / width,
                                    (top - (y0 + y1) / 2) / height,
                                    advance / width, advance / height, symbol))
    except PdfiumError:
        return []
    return glyphs


def pdf_turn_markers(glyphs, region):
    """Find the filled triangle by rank 8 or the outlined triangle by rank 1."""
    sides = set()
    for x, y, width, _, symbol in glyphs:
        if symbol not in ("▼", "△"):
            continue
        dx = (x - region.x - region.width) / region.width
        if not .025 <= dx <= .18 or not .025 <= width / region.width <= .13:
            continue
        row = (y - region.y) / region.height
        if symbol == "▼" and -.03 <= row <= .15:
            sides.add("b")
        elif symbol == "△" and .85 <= row <= 1.03:
            sides.add("w")
    return sides


def merida_frames(glyphs):
    """Propose inner bounds from the font's top-left frame glyph."""
    for x, y, width, height, symbol in glyphs:
        if symbol == "1" and min(width, height) > 0:
            yield {"x": x + width / 2, "y": y + height / 2,
                   "width": width * 8, "height": height * 8}


def merida_board(glyphs, region):
    """Accept only a complete grid with one known, correctly aligned glyph per square."""
    slots = {}
    for x, y, _, _, glyph in glyphs:
        if glyph in ("△", "▼"):
            continue
        col = 8 * (x - region.x) / region.width
        row = 8 * (y - region.y) / region.height
        if not (0 <= row < 8 and 0 <= col < 8):
            continue
        i, j = int(row), int(col)
        dark = (i + j) % 2 == 1
        if abs(row - i - .5) > .3 or abs(col - j - .5) > .3 or (i, j) in slots:
            return None
        if glyph == ("+" if dark else " "):
            slots[i, j] = None
        elif glyph.isupper() == dark and (piece := MERIDA_PIECES.get(glyph.lower())):
            slots[i, j] = chess.Piece.from_symbol(piece)
        else:
            return None
    if len(slots) != 64:
        return None
    board = chess.Board(None)
    for (i, j), piece in slots.items():
        if piece:
            sq = chess.square(7 - j, i) if region.orientation == "black" else chess.square(j, 7 - i)
            board.set_piece_at(sq, piece)
    return board
