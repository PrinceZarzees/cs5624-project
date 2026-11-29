#!/usr/bin/env python3
"""Render the progress report (simple Markdown) to PDF with reportlab.

    pip install reportlab   # not a project dependency
    python analysis/scripts/make_report_pdf.py analysis/progress_report.md analysis/PROGRESS_REPORT.pdf

Supports what the report uses: # / ## / ### headings, paragraphs, "- " bullets
(nested by indentation), "1. " numbered items, pipe tables, **bold**, *italic*,
`code`, [links](url) and figures: a line `![caption](path.png)` (path relative to
the Markdown file) becomes a full-width image with the caption under it.
"""
from __future__ import annotations

import os
import re
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

FONT_DIR = "/usr/share/fonts/dejavu-sans-fonts"
pdfmetrics.registerFont(TTFont("DV", f"{FONT_DIR}/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", f"{FONT_DIR}/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-I", f"{FONT_DIR}/DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DV-BI", f"{FONT_DIR}/DejaVuSans-BoldOblique.ttf"))
pdfmetrics.registerFont(TTFont("MONO", "/usr/share/fonts/liberation-mono/LiberationMono-Regular.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")

ACCENT = colors.HexColor("#1F4E79")
RULE = colors.HexColor("#BFC9D4")
SHADE = colors.HexColor("#EEF2F6")

BASE = ParagraphStyle("base", fontName="DV", fontSize=9.6, leading=13.4, alignment=TA_LEFT, spaceAfter=5)
CAPTION = ParagraphStyle("caption", parent=BASE, fontName="DV-I", fontSize=8.2, leading=11,
                         textColor=colors.HexColor("#555555"), spaceAfter=10)
CELL = ParagraphStyle("cell", parent=BASE, fontSize=8.4, leading=10.8, spaceAfter=0)
CELL_H = ParagraphStyle("cellh", parent=CELL, fontName="DV-B", textColor=colors.white)
STY = {
    1: ParagraphStyle("h1", parent=BASE, fontName="DV-B", fontSize=18, leading=22, textColor=ACCENT, spaceAfter=4),
    2: ParagraphStyle("h2", parent=BASE, fontName="DV-B", fontSize=13, leading=17, textColor=ACCENT,
                      spaceBefore=12, spaceAfter=5),
    3: ParagraphStyle("h3", parent=BASE, fontName="DV-B", fontSize=10.8, leading=14, spaceBefore=8, spaceAfter=3),
}


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"`([^`]+)`", r'<font face="MONO" size="8.6">\1</font>', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", text)
    return text


def make_table(lines: list[str], width: float):
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines]
    rows = [r for r in rows if not all(re.fullmatch(r":?-{3,}:?", c) for c in r)]
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    data = [[Paragraph(inline(c), CELL_H if i == 0 else CELL) for c in r] for i, r in enumerate(rows)]
    # column widths proportional to content length, first column a bit wider
    lens = [max(len(re.sub(r"[*`]", "", r[j])) for r in rows) for j in range(ncol)]
    lens = [min(max(l, 10), 45) for l in lens]
    # every column at least as wide as its longest header word (no mid-word breaks)
    floor = [max(pdfmetrics.stringWidth(w, "DV-B", CELL_H.fontSize) for w in (rows[0][j].split() or [""])) + 10
             for j in range(ncol)]
    widths = [width * l / sum(lens) for l in lens]
    short = [j for j in range(ncol) if widths[j] < floor[j]]
    if short:
        need = sum(floor[j] - widths[j] for j in short)
        rest = [j for j in range(ncol) if j not in short]
        spare = sum(widths[j] for j in rest)
        for j in short:
            widths[j] = floor[j]
        for j in rest:
            widths[j] -= need * widths[j] / spare
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    style = [("BACKGROUND", (0, 0), (-1, 0), ACCENT),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
             ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    style += [("BACKGROUND", (0, i), (-1, i), SHADE) for i in range(2, len(data), 2)]
    t.setStyle(TableStyle(style))
    return t


def figure(path: str, caption: str, width: float):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize()
    w = min(width, iw * 72 / 200)  # figures are saved at 200 dpi: print at natural size
    img = Image(path, width=w, height=w * ih / iw, hAlign="CENTER")
    return KeepTogether([Spacer(1, 4), img, Spacer(1, 3), Paragraph(inline(caption), CAPTION)])


def parse(md: str, width: float, base_dir: str = "."):
    story, lines, i = [], md.splitlines(), 0

    def list_block(start: int):
        """Collect consecutive list lines (bullets/numbers, with continuations)."""
        items, j = [], start
        while j < len(lines):
            l = lines[j]
            m = re.match(r"^(\s*)(- |\d+\. )(.*)$", l)
            if m:
                items.append([len(m.group(1)), m.group(2).strip(), m.group(3)])
            elif l.strip() and items and (l.startswith("  ") or l.startswith("\t")) and not l.strip().startswith("|"):
                items[-1][2] += " " + l.strip()
            elif not l.strip() and j + 1 < len(lines) and re.match(r"^\s+(- |\d+\. )", lines[j + 1]):
                pass
            else:
                break
            j += 1
        return items, j

    def build_list(items, level=0, pos=0):
        flow, ordered = [], items[pos][1].endswith(".")
        while pos < len(items):
            ind, mark, text = items[pos]
            if ind < level:
                break
            if ind > level:
                sub, pos = build_list(items, ind, pos)
                flow[-1].append(sub)
                continue
            flow.append([Paragraph(inline(text), BASE)])
            pos += 1
        lf = ListFlowable([ListItem(f, leftIndent=12 + level, value=None) for f in flow],
                          bulletType="1" if ordered else "bullet", start="1" if ordered else None,
                          bulletFormat="%s." if ordered else None,
                          bulletFontName="DV", bulletFontSize=8 if not ordered else 9.6,
                          leftIndent=14, bulletDedent=10)
        return lf, pos

    while i < len(lines):
        l = lines[i]
        if not l.strip():
            i += 1; continue
        m = re.match(r"^(#{1,3}) (.*)$", l)
        if m:
            story.append(Paragraph(inline(m.group(2)), STY[len(m.group(1))]))
            if len(m.group(1)) == 1:
                story.append(Table([[""]], colWidths=[width], rowHeights=[2],
                                   style=[("LINEBELOW", (0, 0), (-1, -1), 1.2, ACCENT)]))
                story.append(Spacer(1, 6))
            i += 1; continue
        m = re.match(r"^!\[(.*)\]\((.+)\)\s*$", l.strip())
        if m:
            story.append(figure(os.path.join(base_dir, m.group(2)), m.group(1), width))
            i += 1; continue
        if l.lstrip().startswith("|"):
            j = i
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
            t = make_table([x.strip() for x in lines[i:j]], width)
            story += [KeepTogether([t]) if j - i <= 14 else t, Spacer(1, 7)]
            i = j; continue
        if re.match(r"^\s*(- |\d+\. )", l):
            items, j = list_block(i)
            # a table nested under a list item (indented) is handled after the list
            lf, _ = build_list(items, items[0][0])
            story.append(lf)
            story.append(Spacer(1, 3))
            i = j; continue
        para = [l.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\s*\||\s*- |\s*\d+\. )", lines[i]):
            para.append(lines[i].strip()); i += 1
        story.append(Paragraph(inline(" ".join(para)), BASE))
    return story


def main(src: str, out: str):
    doc = SimpleDocTemplate(out, pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                            topMargin=0.75 * inch, bottomMargin=0.75 * inch,
                            title="CS 5624 progress report", author="CS 5624 team")
    width = letter[0] - 1.6 * inch
    story = parse(open(src, encoding="utf-8").read(), width, os.path.dirname(os.path.abspath(src)))

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("DV", 7.5); canvas.setFillColor(colors.grey)
        canvas.drawString(0.8 * inch, 0.45 * inch, "CS 5624 — Harness Optimization for Graph Reasoning: progress report")
        canvas.drawRightString(letter[0] - 0.8 * inch, 0.45 * inch, f"page {d.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
