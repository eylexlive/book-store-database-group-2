#!/usr/bin/env python3
"""Generate the two overview diagrams of the Book Store project (CMPE341, Group 2).

    python3 docs/diagrams/src/make_architecture.py

Writes, next to this folder (docs/diagrams/):
    architecture.svg / .png   how one page request travels: browser -> Flask -> PostgreSQL
    deployment.svg / .png     how the app is reached on the server: Cloudflare -> nginx -> containers

Same look as the ER diagram (it reuses the colours and the PNG renderer of make_diagrams.py).
"""
import os
from html import escape

from make_diagrams import FONT, HEAD, INK, LINE, MUTED, OUT_DIR, render_png

MONO = "Menlo, Consolas, monospace"


class Canvas:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def box(self, x, y, w, h, title, lines, mono_from=None):
        """A box with a header band and a few text lines. Returns (x, y, w, h)."""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="{LINE}" stroke-width="1.6"/>')
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="34" fill="{HEAD}" stroke="{LINE}" stroke-width="1.6"/>')
        self.text(x + w / 2, y + 23, title, 17, bold=True, anchor="middle")
        for i, line in enumerate(lines):
            mono = mono_from is not None and i >= mono_from
            self.text(x + 14, y + 58 + i * 23, line, 14 if mono else 15, mono=mono, fill=INK if not mono else "#333")
        return x, y, w, h

    def group(self, x, y, w, h, label, label_at_bottom=False):
        """A dashed frame around several boxes."""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{MUTED}" '
                          f'stroke-width="1.3" stroke-dasharray="6 4"/>')
        self.text(x + 12, y + h - 10 if label_at_bottom else y + 20, label, 14, fill=MUTED, italic=True)

    def text(self, x, y, s, size, bold=False, anchor="start", fill=INK, mono=False, italic=False):
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" '
            f'font-weight="{"bold" if bold else "normal"}" font-style="{"italic" if italic else "normal"}" '
            f'text-anchor="{anchor}" fill="{fill}">{escape(s)}</text>')

    def arrow(self, x1, y1, x2, y2, label="", above=True):
        """A straight arrow from (x1, y1) to (x2, y2) with a small label."""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{LINE}" stroke-width="1.6" '
                          f'marker-end="url(#head)"/>')
        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            if y1 == y2:
                self.text(mx, my - 8 if above else my + 19, label, 14, anchor="middle")
            else:
                self.text(mx + 10, my + 5, label, 14)

    def line(self, x1, y1, x2, y2):
        """A plain line (first part of an arrow that turns a corner)."""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{LINE}" stroke-width="1.6"/>')

    def svg(self):
        defs = (f'<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
                f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker></defs>')
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}">{defs}<rect width="100%" height="100%" fill="#fff"/>'
                + "".join(self.parts) + "</svg>")


def architecture():
    c = Canvas(1040, 330)
    c.group(345, 20, 680, 250, "started together with:  docker compose up")
    c.box(20, 80, 190, 150, "Browser", ["the user opens an", "address, e.g. /orders,", "or sends a form"])
    c.box(370, 60, 280, 190, "web container: Flask backend",
          ["finds the function for the address,", "runs its SQL, fills an HTML template",
           "app.py  auth.py  db.py", "shop.py  admin.py", "templates/  static/"], mono_from=2)
    c.box(760, 60, 250, 190, "db container: PostgreSQL 17",
          ["9 tables with constraints,", "created on the first start:", "01_schema.sql", "02_seed.sql"], mono_from=2)
    c.arrow(210, 130, 370, 130, "1  request")
    c.arrow(370, 190, 210, 190, "4  HTML page", above=False)
    c.arrow(650, 130, 760, 130, "2  SQL")
    c.arrow(760, 190, 650, 190, "3  rows", above=False)
    c.text(20, 305, "Every page works in the same four steps. Values typed by the user travel separately "
                    "from the SQL text (%s placeholders).", 14, fill=MUTED)
    return c


def deployment():
    c = Canvas(1080, 330)
    c.group(520, 150, 545, 150, "Linux server on Google Cloud (Ubuntu 24.04), public IP 35.202.102.170", label_at_bottom=True)
    c.box(20, 60, 220, 110, "Visitor's browser", ["https://bookstore.", "kahvenikaptin.com"], mono_from=0)
    c.box(310, 60, 170, 110, "Cloudflare", ["DNS record (A) and", "HTTPS proxy"])
    c.box(540, 165, 210, 100, "nginx (reverse proxy)", ["listens on 80 and 443,", "forwards to 127.0.0.1:8090"])
    c.box(790, 165, 120, 100, "web", ["Flask app", "port 8090"])
    c.box(945, 165, 110, 100, "db", ["PostgreSQL", "(not public)"])
    c.arrow(240, 115, 310, 115)
    c.text(275, 105, "HTTPS", 14, anchor="middle")
    c.line(480, 115, 645, 115)
    c.text(562, 105, "HTTPS, port 443", 14, anchor="middle")
    c.arrow(645, 115, 645, 165)
    c.arrow(750, 215, 790, 215)
    c.arrow(910, 215, 945, 215)
    c.text(20, 315, "Only nginx is reachable from outside: by the domain (HTTPS) or by the IP address (HTTP). The two containers "
                    "are the same ones that docker compose up starts on any computer.", 14, fill=MUTED)
    return c


def main():
    for name, canvas in (("architecture", architecture()), ("deployment", deployment())):
        svg = canvas.svg()
        with open(os.path.join(OUT_DIR, name + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        render_png(svg, canvas.w, canvas.h, os.path.join(OUT_DIR, name + ".png"))
        print(f"wrote {name}.svg / {name}.png ({canvas.w}x{canvas.h})")
    print("remember: copy er-diagram.svg, relational-schema.svg and architecture.svg to app/static/diagrams/")


if __name__ == "__main__":
    main()
