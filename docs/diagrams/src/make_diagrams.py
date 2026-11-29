#!/usr/bin/env python3
"""Generate the two report diagrams for the Book Store Database (CMPE341, Group 2).

    python3 docs/diagrams/src/make_diagrams.py

Writes, next to this folder (docs/diagrams/):
    er-diagram.svg / er-diagram.png               conceptual ER diagram, crow's foot notation
    relational-schema.svg / relational-schema.png logical schema (9 tables, PK/FK, FK arrows)

No third-party Python packages are needed. The relational diagram reads its tables and
columns from db/01_schema.sql (falls back to the built-in model if that file is missing).
PNGs are rasterised with headless Google Chrome (white background, >= 2400 px wide).
Layout coordinates are hand-tuned; the script checks every connector for crossings,
overlaps and lines running through boxes and prints any problem it finds.
"""
import os
import re
import subprocess
import sys
import tempfile
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(OUT_DIR))
SCHEMA_SQL = os.path.join(REPO, "db", "01_schema.sql")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PNG_SCALE = 2.6  # ~950-1020 px wide SVG -> >= 2400 px PNG
PRINT_WIDTH_PT = 16 / 2.54 * 72   # figure width in the A4 report (16 cm = 453.5 pt)
MIN_PRINT_PT = 7.0                # no text smaller than this on paper

FONT = "Arial, Helvetica, sans-serif"
INK = "#1a1a1a"      # text
LINE = "#262626"     # box borders and connectors
MUTED = "#5f5f5f"    # secondary text (U markers, notes, legend)
HEAD = "#e3eaf3"     # the one restrained accent: table/entity header band

# --------------------------------------------------------------------------- text metrics
# Helvetica/Arial advance widths (1/1000 em) - enough to size boxes without a font library.
_REG = dict(zip("abcdefghijklmnopqrstuvwxyz",
                [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
                 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500]))
_REG.update(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                [667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
                 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611]))
_BOLD = dict(zip("abcdefghijklmnopqrstuvwxyz",
                 [556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
                  611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500]))
_BOLD.update(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                 [722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
                  667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611]))
_COMMON = {" ": 278, "_": 556, "(": 333, ")": 333, ",": 278, ".": 278, "-": 333, ":": 278,
           "=": 584, "/": 278}
for _d in "0123456789":
    _COMMON[_d] = 556


def text_width(s, size, bold=False):
    table = _BOLD if bold else _REG
    return sum(table.get(c, _COMMON.get(c, 600)) for c in s) / 1000.0 * size


# --------------------------------------------------------------------------- svg helpers
class Svg:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.parts = []
        self.segments = []   # (connector_id, (x1,y1), (x2,y2)) for the layout checker
        self.boxes = []      # (name, x, y, w, h)
        self.labels = []     # (text, x, y, w, h) label bounding boxes
        self.min_font = 99.0

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size, weight="normal", anchor="start", fill=INK, style="normal",
             halo=False):
        self.min_font = min(self.min_font, float(size))
        extra = ' stroke="#ffffff" stroke-width="5" stroke-linejoin="round" paint-order="stroke"' if halo else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
                 f'font-style="{style}" text-anchor="{anchor}" fill="{fill}"{extra}>{escape(s)}</text>')

    def line(self, a, b, width=1.6, dash=None, color=LINE):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                 f'stroke="{color}" stroke-width="{width}" stroke-linecap="butt"{d}/>')

    def polyline(self, pts, cid, width=1.6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" fill="none" stroke="{LINE}" stroke-width="{width}" '
                 f'stroke-linejoin="miter"{d}/>')
        for a, b in zip(pts, pts[1:]):
            self.segments.append((cid, a, b))

    def render(self):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">')
        bg = f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="#ffffff"/>'
        return "\n".join([head, bg] + self.parts + ["</svg>"]) + "\n"


# --------------------------------------------------------------------------- layout checker
def check_layout(svg, name):
    problems = []
    segs = svg.segments

    def horiz(a, b):
        return abs(a[1] - b[1]) < 0.01

    for i in range(len(segs)):
        ci, a1, b1 = segs[i]
        for j in range(i + 1, len(segs)):
            cj, a2, b2 = segs[j]
            if ci == cj:
                continue
            h1, h2 = horiz(a1, b1), horiz(a2, b2)
            if h1 != h2:  # perpendicular: proper crossing?
                (ha, hb), (va, vb) = ((a1, b1), (a2, b2)) if h1 else ((a2, b2), (a1, b1))
                x, y = va[0], ha[1]
                if (min(ha[0], hb[0]) < x < max(ha[0], hb[0])
                        and min(va[1], vb[1]) < y < max(va[1], vb[1])):
                    problems.append(f"crossing: {ci} x {cj} at ({x:.0f},{y:.0f})")
            else:  # parallel: overlapping or uncomfortably close?
                k = 1 if h1 else 0      # the coordinate that is constant
                m = 0 if h1 else 1      # the coordinate that varies
                dist = abs(a1[k] - a2[k])
                lo = max(min(a1[m], b1[m]), min(a2[m], b2[m]))
                hi = min(max(a1[m], b1[m]), max(a2[m], b2[m]))
                if hi - lo > 1 and dist < 12:
                    problems.append(f"parallel {dist:.0f}px apart: {ci} / {cj}")
    for cid, a, b in segs:
        for bname, x, y, w, h in svg.boxes:
            # does the segment pass through the interior of the box?
            x0, y0, x1, y1 = x + 0.5, y + 0.5, x + w - 0.5, y + h - 0.5
            if horiz(a, b):
                if y0 < a[1] < y1 and max(min(a[0], b[0]), x0) < min(max(a[0], b[0]), x1):
                    problems.append(f"line {cid} runs through box {bname}")
            else:
                if x0 < a[0] < x1 and max(min(a[1], b[1]), y0) < min(max(a[1], b[1]), y1):
                    problems.append(f"line {cid} runs through box {bname}")
    for text, lx, ly, lw, lh in svg.labels:
        for bname, x, y, w, h in svg.boxes:
            if lx < x + w and lx + lw > x and ly < y + h and ly + lh > y:
                problems.append(f"label '{text}' overlaps box {bname}")
        for cid, a, b in segs:
            if horiz(a, b):
                if ly < a[1] < ly + lh and max(min(a[0], b[0]), lx) < min(max(a[0], b[0]), lx + lw):
                    problems.append(f"label '{text}' overlaps line {cid}")
            else:
                if lx < a[0] < lx + lw and max(min(a[1], b[1]), ly) < min(max(a[1], b[1]), ly + lh):
                    problems.append(f"label '{text}' overlaps line {cid}")
    for text, lx, ly, lw, lh in svg.labels:
        if lx < 0 or ly < 0 or lx + lw > svg.w or ly + lh > svg.h:
            problems.append(f"label '{text}' clipped by canvas")
    for bname, x, y, w, h in svg.boxes:
        if x < 0 or y < 0 or x + w > svg.w or y + h > svg.h:
            problems.append(f"box {bname} clipped by canvas")
    pt = svg.min_font * PRINT_WIDTH_PT / svg.w
    if pt < MIN_PRINT_PT:
        problems.append(f"smallest text prints at {pt:.1f} pt at 16 cm width (< {MIN_PRINT_PT} pt)")
    print(f"[{name}] smallest text {svg.min_font:g}px = {pt:.1f} pt when printed 16 cm wide")
    print(f"[{name}] layout check: " + ("OK" if not problems else f"{len(problems)} problem(s)"))
    for p in problems:
        print("   -", p)
    return problems


# =========================================================================== ER diagram
class Entity:
    HEADER_H, ROW_H, PAD = 38, 26, 10

    def __init__(self, name, x, y, attrs, w=210):
        self.name, self.x, self.y, self.w = name, x, y, w
        self.attrs = attrs  # list of (attribute, flags) flags subset of {"pk","u"}
        self.h = self.HEADER_H + len(attrs) * self.ROW_H + self.PAD

    left = property(lambda s: s.x)
    right = property(lambda s: s.x + s.w)
    top = property(lambda s: s.y)
    bottom = property(lambda s: s.y + s.h)
    cx = property(lambda s: s.x + s.w / 2)
    cy = property(lambda s: s.y + s.h / 2)

    def draw(self, svg):
        x, y, w, h = self.x, self.y, self.w, self.h
        svg.boxes.append((self.name, x, y, w, h))
        svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="{LINE}" stroke-width="1.6"/>')
        svg.add(f'<rect x="{x + 0.8}" y="{y + 0.8}" width="{w - 1.6}" height="{self.HEADER_H - 0.8}" fill="{HEAD}"/>')
        svg.line((x, y + self.HEADER_H), (x + w, y + self.HEADER_H), width=1.2)
        svg.text(x + w / 2, y + 25.5, self.name, 18, weight="bold", anchor="middle")
        for i, (attr, flags) in enumerate(self.attrs):
            by = y + self.HEADER_H + i * self.ROW_H + 19.5
            svg.text(x + 12, by, attr, 17)
            if "pk" in flags:
                svg.line((x + 12, by + 3), (x + 12 + text_width(attr, 17), by + 3), width=1.2, color=INK)
            if "u" in flags:
                svg.text(x + w - 12, by, "U", 15, weight="bold", anchor="end", fill=MUTED)
        assert max(text_width(a, 17) for a, _ in self.attrs) + 44 < w, self.name


def crow_marker(svg, end, toward, kind):
    """Draw a crow's foot end marker at `end` (on the entity border). `toward` is the next
    point along the connector (away from the entity). kind: one | one_many | zero_many."""
    ex, ey = end
    dx, dy = toward[0] - ex, toward[1] - ey
    n = (dx * dx + dy * dy) ** 0.5
    dx, dy = dx / n, dy / n
    px, py = -dy, dx

    def at(t):
        return ex + dx * t, ey + dy * t

    def bar(t):
        cx, cy = at(t)
        svg.line((cx + px * 9, cy + py * 9), (cx - px * 9, cy - py * 9), width=1.8)

    def foot():
        fx, fy = at(17)
        svg.line((ex + px * 10, ey + py * 10), (fx, fy), width=1.6)
        svg.line((ex - px * 10, ey - py * 10), (fx, fy), width=1.6)

    def circle(t):
        cx, cy = at(t)
        svg.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="6" fill="#ffffff" stroke="{LINE}" stroke-width="1.6"/>')

    if kind == "one":          # exactly one  ||
        bar(9)
        bar(17)
    elif kind == "one_many":   # one or many  |<
        foot()
        bar(26)
    elif kind == "zero_many":  # zero or many o<
        foot()
        circle(29)
    else:
        raise ValueError(kind)


def rel_label(svg, text, x, y, anchor="middle"):
    """Relationship verb label; (x, y) is the text baseline anchor point."""
    size = 16
    w = text_width(text, size)
    svg.text(x, y, text, size, style="italic", anchor=anchor, halo=True)
    x0 = x - w / 2 if anchor == "middle" else (x if anchor == "start" else x - w)
    svg.labels.append((text, x0, y - size * 0.8, w, size * 1.0))


def er_diagram():
    W = 960
    colA, colB, colC = 30, 375, 720

    author = Entity("AUTHOR", colB, 30, [("author_id", {"pk"}), ("first_name", set()),
                                         ("last_name", set()), ("nationality", set()),
                                         ("birth_year", set())])
    book = Entity("BOOK", colB, author.bottom + 92, [
        ("book_id", {"pk"}), ("isbn", {"u"}), ("title", set()), ("publication_year", set()),
        ("price", set()), ("stock_quantity", set()), ("page_count", set()), ("language", set()), ("cover_image", set())])
    publisher = Entity("PUBLISHER", colA, 0, [("publisher_id", {"pk"}), ("name", {"u"}),
                                              ("city", set()), ("country", set()), ("email", set())])
    category = Entity("CATEGORY", colC, 0, [("category_id", {"pk"}), ("name", {"u"}),
                                            ("description", set())])
    publisher.y = book.cy - publisher.h / 2
    category.y = book.cy - category.h / 2
    order = Entity("ORDER", colA, publisher.bottom + 84, [
        ("order_id", {"pk"}), ("order_date", set()), ("status", set()),
        ("shipping_address", set()), ("total_amount", set())])
    review = Entity("REVIEW", colC, 0, [("review_id", {"pk"}), ("rating", set()),
                                        ("comment", set()), ("review_date", set())])
    review.y = order.cy - review.h / 2
    user = Entity("USER_ACCOUNT", colB, order.cy + 58, [
        ("user_id", {"pk"}), ("username", {"u"}), ("password_hash", set()), ("full_name", set()),
        ("email", {"u"}), ("phone", set()), ("address", set()), ("role", set()),
        ("created_at", set())])
    entities = [author, book, publisher, category, order, review, user]
    svg = Svg(W, int(user.bottom + 30))

    # ---- connectors: (id, points, kind at first point, kind at last point, label spec)
    y_pb = book.cy
    x_ob = book.left + 42          # ORDER-BOOK riser under BOOK
    x_rb = book.right - 42         # REVIEW-BOOK riser under BOOK
    conns = [
        ("publishes", [(publisher.right, y_pb), (book.left, y_pb)], "one", "zero_many"),
        ("classifies", [(category.left, y_pb), (book.right, y_pb)], "one", "zero_many"),
        ("writes(author)", [(author.cx, author.bottom), (book.cx, book.top)], "one_many", "zero_many"),
        ("contains", [(order.right, order.cy), (x_ob, order.cy), (x_ob, book.bottom)], "zero_many", "one_many"),
        ("is about", [(review.left, review.cy), (x_rb, review.cy), (x_rb, book.bottom)], "zero_many", "one"),
        ("places", [(user.left, user.cy), (order.cx, user.cy), (order.cx, order.bottom)], "one", "zero_many"),
        ("writes(user)", [(user.right, user.cy), (review.cx, user.cy), (review.cx, review.bottom)], "one", "zero_many"),
    ]
    for e in entities:
        e.draw(svg)
    for cid, pts, k1, k2 in conns:
        svg.polyline(pts, cid)
        crow_marker(svg, pts[0], pts[1], k1)
        crow_marker(svg, pts[-1], pts[-2], k2)

    # ---- relationship labels (verbs), placed on the free middle part of each line
    rel_label(svg, "publishes", (publisher.right + book.left) / 2, y_pb - 9)
    rel_label(svg, "classifies", (category.left + book.right) / 2, y_pb - 9)
    rel_label(svg, "writes", book.cx + 12, (author.bottom + book.top) / 2 + 5, anchor="start")
    rel_label(svg, "contains", (order.right + x_ob) / 2 + 4, order.cy + 22)
    rel_label(svg, "is about", (review.left + x_rb) / 2 - 4, review.cy - 9)
    rel_label(svg, "places", (order.cx + user.left) / 2 + 10, user.cy - 9)
    rel_label(svg, "writes", (user.right + review.cx) / 2 - 10, user.cy - 9)

    # ---- attributes of the M:N relationship ORDER contains BOOK
    ra_w, ra_h = 118, 64
    ra_x = (order.right + x_ob) / 2 - ra_w / 2 + 4
    ra_y = order.cy - 34 - ra_h
    attach_x = ra_x + ra_w / 2
    svg.add(f'<rect x="{ra_x:.1f}" y="{ra_y:.1f}" width="{ra_w}" height="{ra_h}" fill="#ffffff" '
            f'stroke="{LINE}" stroke-width="1.3" stroke-dasharray="5 3"/>')
    svg.text(ra_x + 12, ra_y + 25, "quantity", 17)
    svg.text(ra_x + 12, ra_y + 51, "unit_price", 17)
    svg.polyline([(attach_x, ra_y + ra_h), (attach_x, order.cy)], "contains-attrs", width=1.3, dash="4 3")
    svg.boxes.append(("contains-attrs", ra_x, ra_y, ra_w, ra_h))

    # ---- notation key (top-left, empty corner)
    kx, ky = colA, 30
    svg.text(kx, ky + 15, "Notation", 16, weight="bold", fill=INK)
    keys = [("one", "exactly one"), ("one_many", "one or many"), ("zero_many", "zero or many")]
    for i, (kind, desc) in enumerate(keys):
        yy = ky + 50 + i * 38
        edge_x = kx + 64
        # small entity-box fragment (open on the right) so the marker visibly touches an entity
        svg.add(f'<polyline points="{edge_x + 26},{yy - 14} {edge_x},{yy - 14} {edge_x},{yy + 14} '
                f'{edge_x + 26},{yy + 14}" fill="none" stroke="{LINE}" stroke-width="1.6"/>')
        svg.line((kx, yy), (edge_x, yy))
        crow_marker(svg, (edge_x, yy), (kx, yy), kind)
        svg.text(edge_x + 40, yy + 5.5, desc, 16, fill=INK)
    svg.text(kx, ky + 182, "underlined = primary key", 16, fill=MUTED)
    svg.text(kx, ky + 204, "U = unique", 16, fill=MUTED)
    svg.boxes.append(("notation", kx, ky, 240, 210))

    return svg


# =========================================================================== relational schema
FALLBACK_TABLES = {
    "user_account": ["user_id", "username", "password_hash", "full_name", "email", "phone",
                     "address", "role", "created_at"],
    "author": ["author_id", "first_name", "last_name", "nationality", "birth_year"],
    "publisher": ["publisher_id", "name", "city", "country", "email"],
    "category": ["category_id", "name", "description"],
    "book": ["book_id", "isbn", "title", "publication_year", "price", "stock_quantity",
             "page_count", "language", "cover_image", "publisher_id", "category_id"],
    "book_author": ["book_id", "author_id"],
    "orders": ["order_id", "user_id", "order_date", "status", "shipping_address", "total_amount"],
    "order_item": ["order_id", "book_id", "quantity", "unit_price"],
    "review": ["review_id", "user_id", "book_id", "rating", "comment", "review_date"],
}
FALLBACK_PK = {"book_author": ["book_id", "author_id"], "order_item": ["order_id", "book_id"]}
FALLBACK_FK = {("book", "publisher_id"): ("publisher", "publisher_id"),
               ("book", "category_id"): ("category", "category_id"),
               ("book_author", "book_id"): ("book", "book_id"),
               ("book_author", "author_id"): ("author", "author_id"),
               ("orders", "user_id"): ("user_account", "user_id"),
               ("order_item", "order_id"): ("orders", "order_id"),
               ("order_item", "book_id"): ("book", "book_id"),
               ("review", "user_id"): ("user_account", "user_id"),
               ("review", "book_id"): ("book", "book_id")}
FALLBACK_UNIQUE = {("user_account", "username"), ("user_account", "email"),
                   ("publisher", "name"), ("category", "name"), ("book", "isbn")}
FALLBACK_TABLE_UNIQUE = {"review": [["user_id", "book_id"]]}


def parse_schema(path):
    """Very small CREATE TABLE parser for db/01_schema.sql (PostgreSQL)."""
    sql = open(path, encoding="utf-8").read()
    sql = re.sub(r"--[^\n]*", "", sql)
    tables, pk, fk, uniq, tuniq = {}, {}, {}, set(), {}
    for m in re.finditer(r"CREATE\s+TABLE\s+(\w+)\s*\((.*?)\);", sql, re.S | re.I):
        tname, body = m.group(1).lower(), m.group(2)
        # split on commas at paren depth 0
        items, depth, cur = [], 0, ""
        for ch in body:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            if ch == "," and depth == 0:
                items.append(cur)
                cur = ""
            else:
                cur += ch
        items.append(cur)
        cols = []
        for raw in items:
            item = " ".join(raw.split())
            if not item:
                continue
            up = item.upper()
            if up.startswith("PRIMARY KEY"):
                pk[tname] = [c.strip().lower() for c in re.search(r"\((.*?)\)", item).group(1).split(",")]
            elif up.startswith("UNIQUE"):
                tuniq.setdefault(tname, []).append(
                    [c.strip().lower() for c in re.search(r"\((.*?)\)", item).group(1).split(",")])
            elif up.startswith(("FOREIGN KEY", "CONSTRAINT", "CHECK")):
                fm = re.search(r"FOREIGN\s+KEY\s*\((\w+)\)\s*REFERENCES\s+(\w+)\s*\((\w+)\)", item, re.I)
                if fm:
                    fk[(tname, fm.group(1).lower())] = (fm.group(2).lower(), fm.group(3).lower())
            else:
                col = item.split()[0].lower()
                cols.append(col)
                if re.search(r"\bPRIMARY\s+KEY\b", item, re.I):
                    pk[tname] = [col]
                if re.search(r"\bUNIQUE\b", item, re.I):
                    uniq.add((tname, col))
                rm = re.search(r"REFERENCES\s+(\w+)\s*\((\w+)\)", item, re.I)
                if rm:
                    fk[(tname, col)] = (rm.group(1).lower(), rm.group(2).lower())
        tables[tname] = cols
    return tables, pk, fk, uniq, tuniq


class Table:
    HEADER_H, ROW_H, MARK_W, W = 38, 30, 66, 236

    def __init__(self, name, cols, pk, fks, uniq, notes, x, y):
        self.name, self.cols, self.pk, self.fks = name, cols, pk, fks
        self.uniq, self.notes = uniq, notes
        self.x, self.y, self.w = x, y, self.W
        self.h = self.HEADER_H + len(cols) * self.ROW_H + len(notes) * 24 + (10 if notes else 0)

    left = property(lambda s: s.x)
    right = property(lambda s: s.x + s.w)
    bottom = property(lambda s: s.y + s.h)

    def row_y(self, col):
        return self.y + self.HEADER_H + self.cols.index(col) * self.ROW_H + self.ROW_H / 2

    def draw(self, svg):
        x, y, w, h = self.x, self.y, self.w, self.h
        svg.boxes.append((self.name, x, y, w, h))
        svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="{LINE}" stroke-width="1.6"/>')
        svg.add(f'<rect x="{x + 0.8}" y="{y + 0.8}" width="{w - 1.6}" height="{self.HEADER_H - 0.8}" fill="{HEAD}"/>')
        svg.line((x, y + self.HEADER_H), (x + w, y + self.HEADER_H), width=1.2)
        svg.line((x + self.MARK_W, y + self.HEADER_H), (x + self.MARK_W, y + self.HEADER_H + len(self.cols) * self.ROW_H),
                 width=0.9, color="#9a9a9a")
        svg.text(x + w / 2, y + 25.5, self.name, 18, weight="bold", anchor="middle")
        for i, col in enumerate(self.cols):
            ry = y + self.HEADER_H + i * self.ROW_H
            if i:
                svg.line((x, ry), (x + w, ry), width=0.6, color="#d2d2d2")
            by = ry + 21
            tags = []
            if col in self.pk:
                tags.append("PK")
            if col in self.fks:
                tags.append("FK")
            if col in self.uniq:
                tags.append("U")
            if tags:
                assert text_width(" ".join(tags), 16, bold=True) + 8 < self.MARK_W, tags
                svg.text(x + self.MARK_W / 2, by - 0.5, " ".join(tags), 16, weight="bold",
                         anchor="middle", fill=INK if ("PK" in tags or "FK" in tags) else MUTED)
            svg.text(x + self.MARK_W + 10, by, col, 17)
            if col in self.pk:
                svg.line((x + self.MARK_W + 10, by + 3), (x + self.MARK_W + 10 + text_width(col, 17), by + 3),
                         width=1.2, color=INK)
            assert self.MARK_W + 10 + text_width(col, 17) + 8 < w, (self.name, col)
        for k, note in enumerate(self.notes):
            ny = y + self.HEADER_H + len(self.cols) * self.ROW_H
            if k == 0:
                svg.line((x, ny), (x + w, ny), width=0.9, color="#9a9a9a")
            assert text_width(note, 16) + 20 < w, note
            svg.text(x + 10, ny + 23 + k * 24, note, 16, style="italic", fill=MUTED)


def arrow(svg, pts, cid):
    """Orthogonal FK connector; arrowhead at the last point (the referenced PK)."""
    svg.polyline(pts, cid)
    (ax, ay), (bx, by) = pts[-2], pts[-1]
    dx, dy = bx - ax, by - ay
    n = (dx * dx + dy * dy) ** 0.5
    dx, dy = dx / n, dy / n
    px, py = -dy, dx
    L, Wd = 12, 5
    base = (bx - dx * L, by - dy * L)
    tri = [(bx, by), (base[0] + px * Wd, base[1] + py * Wd), (base[0] - px * Wd, base[1] - py * Wd)]
    svg.add('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in tri) + f'" fill="{LINE}"/>')
    # small dot marks the FK end
    sx, sy = pts[0]
    svg.add(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="2.6" fill="{LINE}"/>')


def relational_diagram():
    if os.path.exists(SCHEMA_SQL):
        tables, pk, fk, uniq, tuniq = parse_schema(SCHEMA_SQL)
        source = SCHEMA_SQL
    else:
        tables, pk, fk, uniq, tuniq = (FALLBACK_TABLES, {}, FALLBACK_FK, FALLBACK_UNIQUE,
                                       FALLBACK_TABLE_UNIQUE)
        pk = {t: FALLBACK_PK.get(t, [cols[0]]) for t, cols in tables.items()}
        source = "built-in model"
    print(f"[relational] columns from {source}")
    expected = {"user_account", "author", "publisher", "category", "book", "book_author",
                "orders", "order_item", "review"}
    assert set(tables) == expected, f"unexpected table set: {sorted(tables)}"

    LM = 28                     # left margin channel
    colA = LM + 30
    colB = colA + Table.W + 100
    colC = colB + Table.W + 100
    RM = colC + Table.W + 28    # right margin channel
    W = RM + 28

    def mk(name, x, y):
        fks = {c for (t, c) in fk if t == name}
        notes = [f"UNIQUE ({', '.join(u)})" for u in tuniq.get(name, []) if len(u) > 1]
        return Table(name, tables[name], pk.get(name, []), fks,
                     {c for (t, c) in uniq if t == name}, notes, x, y)

    T = {}
    T["user_account"] = mk("user_account", colA, 58)
    T["review"] = mk("review", colB, 0)
    # align review.user_id with user_account.user_id so that FK arrow is straight
    T["review"].y = T["user_account"].row_y("user_id") - (T["review"].row_y("user_id") - T["review"].y)
    row2 = max(T["user_account"].bottom, T["review"].bottom) + 70
    T["book"] = mk("book", colB, row2)
    T["book_author"] = mk("book_author", colC, 0)
    T["book_author"].y = T["book"].row_y("book_id") - (T["book_author"].row_y("book_id") - T["book_author"].y)
    T["author"] = mk("author", colC, 0)
    T["author"].y = T["book_author"].y - 70 - T["author"].h
    T["orders"] = mk("orders", colA, row2 + 40)
    T["order_item"] = mk("order_item", colA, T["orders"].bottom + 70)
    T["publisher"] = mk("publisher", colC, 0)
    T["publisher"].y = T["book"].row_y("publisher_id") - (T["publisher"].row_y("publisher_id") - T["publisher"].y)
    T["category"] = mk("category", colB, T["book"].bottom + 66)

    H = int(max(t.bottom for t in T.values()) + 70)
    svg = Svg(W, H)
    for t in T.values():
        t.draw(svg)

    b, ba, au, us = T["book"], T["book_author"], T["author"], T["user_account"]
    rv, od, oi, pu, ca = T["review"], T["orders"], T["order_item"], T["publisher"], T["category"]
    gapAB = (us.right, b.left)
    x_a = gapAB[0] + 24       # order_item.order_id -> orders
    x_r = gapAB[0] + 50       # review.book_id -> book
    x_b = gapAB[0] + 76       # order_item.book_id -> book
    x_c = b.right + 40        # book.category_id -> category
    off = 7                   # two arrows reach book.book_id on the left side

    conns = [
        ("review.user_id", [(rv.left, rv.row_y("user_id")), (us.right, us.row_y("user_id"))]),
        ("review.book_id", [(rv.left, rv.row_y("book_id")), (x_r, rv.row_y("book_id")),
                            (x_r, b.row_y("book_id") - off), (b.left, b.row_y("book_id") - off)]),
        ("orders.user_id", [(od.left, od.row_y("user_id")), (LM, od.row_y("user_id")),
                            (LM, us.row_y("user_id")), (us.left, us.row_y("user_id"))]),
        ("order_item.order_id", [(oi.right, oi.row_y("order_id")), (x_a, oi.row_y("order_id")),
                                 (x_a, od.row_y("order_id")), (od.right, od.row_y("order_id"))]),
        ("order_item.book_id", [(oi.right, oi.row_y("book_id")), (x_b, oi.row_y("book_id")),
                                (x_b, b.row_y("book_id") + off), (b.left, b.row_y("book_id") + off)]),
        ("book_author.book_id", [(ba.left, ba.row_y("book_id")), (b.right, b.row_y("book_id"))]),
        ("book_author.author_id", [(ba.right, ba.row_y("author_id")), (RM, ba.row_y("author_id")),
                                   (RM, au.row_y("author_id")), (au.right, au.row_y("author_id"))]),
        ("book.publisher_id", [(b.right, b.row_y("publisher_id")), (pu.left, pu.row_y("publisher_id"))]),
        ("book.category_id", [(b.right, b.row_y("category_id")), (x_c, b.row_y("category_id")),
                              (x_c, ca.row_y("category_id")), (ca.right, ca.row_y("category_id"))]),
    ]
    drawn = set()
    for cid, pts in conns:
        arrow(svg, pts, cid)
        drawn.add(tuple(cid.split(".")))
    missing = set(fk) - drawn
    assert not missing, f"FKs in schema without an arrow: {missing}"

    # legend
    ly = H - 34
    legend = ("PK = primary key (underlined)  \u00b7  FK = foreign key, the arrow points to the "
              "referenced primary key  \u00b7  U = unique")
    svg.text(LM, ly, legend, 16, fill=MUTED)
    svg.labels.append(("legend", LM, ly - 13, text_width(legend, 16), 17))
    return svg, fk


# =========================================================================== output
def render_png(svg_text, w, h, png_path):
    with tempfile.TemporaryDirectory() as td:
        page = os.path.join(td, "page.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write("<!doctype html><html><head><meta charset='utf-8'><style>"
                    "html,body{margin:0;padding:0;background:#fff;overflow:hidden}svg{display:block}"
                    f"</style></head><body>{svg_text}</body></html>")
        cmd = [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
               "--no-default-browser-check", f"--user-data-dir={os.path.join(td, 'profile')}",
               f"--window-size={w},{h}", f"--force-device-scale-factor={PNG_SCALE}",
               f"--screenshot={png_path}", "file://" + page]
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)


def main():
    if not os.path.exists(CHROME):
        sys.exit("Google Chrome not found; PNG rendering needs it")
    ok = True
    er = er_diagram()
    ok &= not check_layout(er, "er")
    rel, _ = relational_diagram()
    ok &= not check_layout(rel, "relational")
    for name, svg in (("er-diagram", er), ("relational-schema", rel)):
        text = svg.render()
        with open(os.path.join(OUT_DIR, name + ".svg"), "w", encoding="utf-8") as f:
            f.write(text)
        render_png(text, svg.w, svg.h, os.path.join(OUT_DIR, name + ".png"))
        print(f"wrote {name}.svg / {name}.png ({svg.w}x{svg.h} -> x{PNG_SCALE})")
    if not ok:
        print("layout problems found (see above)")


if __name__ == "__main__":
    main()
