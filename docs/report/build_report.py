"""Assemble the Pricee FYP final report (FYP4202 Project II) as Word + PDF.

Order: cover (FDSIT template, source formatting kept) → front matter (roman pages) → Chapters 1–2 (Doc I) →
Chapter 3 (Doc II) → Chapters 4–7 (content/*.md) → References → Appendices.

Chapters 1–3 are carried over from the submitted documents with only the fixes in fixes.yaml (decision with the
student: keep them as written). Everything new is written in content/*.md, a small Markdown dialect:

    # / ## / ### / ####          headings (Heading 1–4)
    - item / 1. item             bullet / numbered list
    | a | b |  + "Table: x.y …"  table, caption line directly below it
    ![Figure 4.1: …](path){width=6}   picture with caption (Figure / Diagram)
    ```python caption="Code 5.1: …"   code listing with caption
    \\newpage                    page break
    **bold**, *italic*, `code`; [TO FILL …] is highlighted for the student

Run:  .venv\\Scripts\\python.exe build_report.py          (writes ..\\..\\..\\report\\Pricee_Final_Report.docx and .pdf)
"""

import copy
import re
import subprocess
import sys
from pathlib import Path

import docx
import yaml
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph
from docxcompose.composer import Composer

HERE = Path(__file__).parent
REPO = HERE.parents[1]
FYP = REPO.parent
CONTENT = HERE / "content"
ASSETS = HERE / "assets"
OUT_DIR = FYP / "report"
OUT_DOCX = OUT_DIR / "Pricee_Final_Report.docx"
ANDROID_DIR = OUT_DIR / "android"  # the student's own Android screenshots

DOC1 = FYP / "Pricee_Project_Documentation_I.docx"
DOC2 = FYP / "Pricee_Project_Documentation_II.docx"
COVER = FYP / "coverpageFYP (BCSI).docx"

TITLE = "Pricee: AI Cross-Platform Product Matching and Price Comparison System for Malaysian E-Commerce"
STUDENT = "Dwalton Voo Jia Leung"
STUDENT_ID = "I22022853"
HEADER_TEXT = "Project Title: Pricee"
FOOTER_TEXT = f"Prepared by: {STUDENT} ({STUDENT_ID})\tFYP4202 Project II\tAug 2026 Session"

BODY_FONT = "Times New Roman"
CODE_FONT = "Consolas"
CAPTION_KINDS = ("Figure", "Diagram", "Table", "Code")


# ----------------------------------------------------------------------------------------------- XML helpers

def el(tag: str, **attrs: str) -> OxmlElement:
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn(k), v)
    return e


PPR_ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
             "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
             "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid",
             "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
             "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange"]


def order_ppr(ppr) -> None:
    """Put pPr children back in schema order after appending to it (Word is strict about the sequence)."""
    rank = {qn(f"w:{name}"): i for i, name in enumerate(PPR_ORDER)}
    children = list(ppr)
    for c in children:
        ppr.remove(c)
    for c in sorted(children, key=lambda c: rank.get(c.tag, len(rank))):
        ppr.append(c)


def body_elements(doc: docx.document.Document) -> list:
    return [e for e in doc.element.body.iterchildren() if e.tag != qn("w:sectPr")]


def para_text(p_el) -> str:
    return "".join(t.text or "" for t in p_el.iter(qn("w:t")))


def has_picture(p_el) -> bool:
    return bool(p_el.findall(".//" + qn("w:drawing")) or p_el.findall(".//" + qn("w:pict")))


def style_name(doc, p_el) -> str:
    return Paragraph(p_el, doc).style.name if p_el.tag == qn("w:p") else ""


def add_field(paragraph: Paragraph, instr: str, placeholder: str = "") -> None:
    """Complex field (PAGE, TOC …); Word fills it when fields are updated."""
    run = paragraph.add_run()
    run._r.append(el("w:fldChar", **{"w:fldCharType": "begin", "w:dirty": "true"}))
    run = paragraph.add_run()
    instr_el = el("w:instrText", **{"xml:space": "preserve"})
    instr_el.text = f" {instr} "
    run._r.append(instr_el)
    paragraph.add_run()._r.append(el("w:fldChar", **{"w:fldCharType": "separate"}))
    paragraph.add_run(placeholder)
    paragraph.add_run()._r.append(el("w:fldChar", **{"w:fldCharType": "end"}))


def flatten_fields(p_el) -> None:
    """Replace complex fields (e.g. Doc I's SEQ caption numbers) by their current result text."""
    runs = list(p_el.iter(qn("w:r")))
    state = None
    for r in runs:
        fc = r.find(qn("w:fldChar"))
        if fc is not None:
            kind = fc.get(qn("w:fldCharType"))
            state = {"begin": "instr", "separate": "result", "end": None}[kind]
            r.getparent().remove(r)
            continue
        if state == "instr":
            r.getparent().remove(r)
    for simple in p_el.findall(".//" + qn("w:fldSimple")):
        parent = simple.getparent()
        idx = parent.index(simple)
        for child in list(simple):
            parent.insert(idx, child)
            idx += 1
        parent.remove(simple)


def replace_in_paragraph(p_el, old: str, new: str) -> int:
    """Text replace that works across run boundaries; formatting of the first affected run is kept."""
    count = 0
    search_from = 0
    while True:
        texts = list(p_el.iter(qn("w:t")))
        full = "".join(t.text or "" for t in texts)
        pos = full.find(old, search_from)
        if pos < 0:
            return count
        count += 1
        search_from = pos + len(new)  # continue after the replacement (it may contain `old`)
        start, end = pos, pos + len(old)
        offset = 0
        first = True
        for t in texts:
            text = t.text or ""
            a, b = offset, offset + len(text)
            offset = b
            if b <= start or a >= end:
                continue
            lo, hi = max(start, a) - a, min(end, b) - a
            if first:
                t.text = text[:lo] + new + text[hi:]
                first = False
            else:
                t.text = text[:lo] + text[hi:]
            t.set(qn("xml:space"), "preserve")


def all_paragraphs(doc) -> list:
    return list(doc.element.body.iter(qn("w:p")))


# ----------------------------------------------------------------------------------------------- source documents

def trimmed(path: Path, start: str, end: str | None) -> docx.document.Document:
    """A copy of the document holding only the body from the paragraph starting with `start` up to (not
    including) the paragraph starting with `end`."""
    doc = docx.Document(path)
    elements = body_elements(doc)
    # TOC lines ("CHAPTER 3: …<tab>1") also start with the headings, so they never mark the range
    texts = [para_text(e).strip() if e.tag == qn("w:p") and e.find(".//" + qn("w:tab")) is None else ""
             for e in elements]
    i0 = next(i for i, t in enumerate(texts) if t.startswith(start))
    i1 = next((i for i, t in enumerate(texts) if end and t.startswith(end) and i > i0), len(elements))
    body = doc.element.body
    for i, e in enumerate(elements):
        if i < i0 or i >= i1:
            body.remove(e)
    return doc


def apply_fixes(doc, fixes: list[dict], label: str) -> None:
    paragraphs = all_paragraphs(doc)
    for fix in fixes:
        n = sum(replace_in_paragraph(p, fix["old"], fix["new"]) for p in paragraphs)
        expected = fix.get("count", 1)
        if n != expected:
            raise SystemExit(f"[{label}] fix {fix['old']!r}: expected {expected} replacement(s), made {n}")


def number_requirements(doc) -> None:
    """Doc II's SRS says its requirements are uniquely numbered (and 3.3.6 cites NFR-09) but the tables had no
    IDs: prefix FR-01… / NFR-01… in the first cell, so Chapters 4-6 can trace to them."""
    found = set()
    for tbl in doc.element.body.iter(qn("w:tbl")):
        rows = tbl.findall(qn("w:tr"))
        first = para_text(rows[0].find(qn("w:tc"))).strip()
        prefix = {"Requirement": "FR", "Quality attribute": "NFR"}.get(first)
        if not prefix:
            continue
        found.add(prefix)
        for n, row in enumerate(rows[1:], start=1):
            cell_p = row.find(qn("w:tc")).find(qn("w:p"))
            t = next(cell_p.iter(qn("w:t")))
            t.text = f"{prefix}-{n:02d}: {t.text}"
            t.set(qn("xml:space"), "preserve")
    if found != {"FR", "NFR"}:
        raise SystemExit(f"Requirement tables not found: {found}")


def split_text_and_picture(doc) -> None:
    """Doc I §1.4.4 and Doc II §3.1.5 have a figure inside a text paragraph, directly before its caption.
    Put the text first and the picture in its own centred paragraph, so picture and caption stay together."""
    for p in all_paragraphs(doc):
        if not has_picture(p) or not para_text(p).strip():
            continue
        nxt = p.getnext()
        if nxt is None or "Caption" not in style_name(doc, nxt):
            continue
        pic = el("w:p")
        ppr = el("w:pPr")
        ppr.append(el("w:jc", **{"w:val": "center"}))
        pic.append(ppr)
        for r in list(p.iter(qn("w:r"))):
            if r.findall(".//" + qn("w:drawing")) or r.findall(".//" + qn("w:pict")):
                pic.append(r)
        p.addnext(pic)


def drop_empty_tail(doc) -> None:
    """Remove empty paragraphs (and page-break-only paragraphs) at the end of a trimmed part."""
    elements = body_elements(doc)
    for e in reversed(elements):
        if e.tag == qn("w:p") and not para_text(e).strip() and not has_picture(e) \
                and e.find(".//" + qn("w:sectPr")) is None:
            e.getparent().remove(e)
        else:
            break


def prepare_cover() -> docx.document.Document:
    """The FDSIT cover template with its formatting made explicit (so the report's own styles can't change it),
    the title in the shadowed box, the student's details, and the photo in the template's photo frame."""
    doc = docx.Document(COVER)
    style_rpr = {"Title": (15, True), "Body Text": (12, None), "Normal": (None, None)}
    for p in doc.paragraphs + [Paragraph(x, doc) for x in doc.element.body.iter(qn("w:p"))]:
        size, bold = style_rpr.get(p.style.name, (None, None))
        # The template's defaults have no spacing; the report's (Doc II) add 10 pt after and 1.15 lines. Make
        # every missing part explicit so the cover keeps the template's spacing and fits on one page.
        ppr = p._p.get_or_add_pPr()
        if ppr.find(qn("w:spacing")) is None:
            p.paragraph_format.space_before = Pt(0)  # python-docx inserts w:spacing in schema order
        spacing = ppr.find(qn("w:spacing"))
        for attr, value in (("w:before", "0"), ("w:after", "0"), ("w:line", "240")):
            if spacing.get(qn(attr)) is None:
                spacing.set(qn(attr), value)
        if spacing.get(qn("w:lineRule")) is None:
            spacing.set(qn("w:lineRule"), "auto")
        if p.style.name == "Normal" and p.alignment is None:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for r in p.runs:
            r.font.name = r.font.name or "Arial"
            rpr = r._r.get_or_add_rPr()
            fonts = rpr.find(qn("w:rFonts"))
            if fonts is None:
                fonts = el("w:rFonts")
                rpr.insert(0, fonts)
            for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                fonts.set(qn(attr), r.font.name)
            if size and r.font.size is None:
                r.font.size = Pt(size)
            if bold and r.font.bold is None:
                r.font.bold = True

    # Title in the text box (DrawingML and VML fallback both say "PROJECT TITLE:")
    for box in doc.element.body.iter(qn("w:txbxContent")):
        paragraphs = box.findall(qn("w:p"))
        label = paragraphs[0]
        label_run = label.findall(qn("w:r"))[0]
        title_p = copy.deepcopy(label)
        for r in title_p.findall(qn("w:r"))[1:]:
            title_p.remove(r)
        title_run = title_p.findall(qn("w:r"))[0]
        for t in title_run.findall(qn("w:t")):
            title_run.remove(t)
        t = el("w:t", **{"xml:space": "preserve"})
        t.text = TITLE
        title_run.append(t)
        rpr = title_run.find(qn("w:rPr"))
        if rpr is not None and rpr.find(qn("w:b")) is None:
            rpr.append(el("w:b"))
        jc = title_p.find(qn("w:pPr")) is not None and title_p.find(qn("w:pPr")).find(qn("w:jc"))
        label.addnext(title_p)
        del label_run, jc

    # Student details
    for p in doc.paragraphs:
        text = p.text
        if text.startswith(("Student Name", "Student ID")):
            p.paragraph_format.right_indent = Pt(0)  # the template's 3.1" right indent wraps the full name
            value = STUDENT if text.startswith("Student Name") else " " + STUDENT_ID
            run = p.add_run(value)
            run.font.name = "Arial"
            run.font.size = Pt(12)
    _cover_photo(doc)
    # The template ends with an internal section break and empty lines that spill onto a blank second page
    for sp in doc.element.body.findall(".//" + qn("w:pPr") + "/" + qn("w:sectPr")):
        sp.getparent().remove(sp)
    drop_empty_tail(doc)
    return doc


def _cover_photo(doc) -> None:
    """Put the photo into the template's 'Rectangle 1' frame: a picture anchored exactly where the frame is."""
    photo = ASSETS / "private" / "author_photo.jpg"
    rect = next(d for d in doc.element.body.iter(qn("wp:anchor"))
                if d.find(qn("wp:docPr")).get("name") == "Rectangle 1")
    extent = rect.find(qn("wp:extent"))
    cx, cy = int(extent.get("cx")), int(extent.get("cy"))
    holder = rect
    while holder.tag != qn("w:r"):
        holder = holder.getparent()
    paragraph = Paragraph(holder.getparent(), doc)
    run = paragraph.add_run()
    inline = run.add_picture(str(photo), width=Emu(cx), height=Emu(cy))._inline
    anchor = copy.deepcopy(rect)
    graphic = anchor.find(qn("a:graphic"))
    anchor.replace(graphic, copy.deepcopy(inline.find(qn("a:graphic"))))
    anchor.find(qn("wp:docPr")).set("name", "Author photo")
    wp14 = "{http://schemas.microsoft.com/office/word/2010/wordprocessingDrawing}"
    for tag in ("sizeRelH", "sizeRelV"):
        for e in anchor.findall(wp14 + tag):
            anchor.remove(e)
    drawing = inline.getparent()
    drawing.replace(inline, anchor)
    # remove the empty frame (keep its alternate-content wrapper out of the way)
    alt = holder.find("{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent")
    if alt is not None:
        holder.remove(alt)


# ----------------------------------------------------------------------------------------------- report styles

def setup_styles(doc) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(12)
    for name, size in (("Heading 1", 16), ("Heading 2", 14), ("Heading 3", 12), ("Heading 4", 12)):
        s = styles[name]
        s.font.name = BODY_FONT
        s.font.size = Pt(size)
        s.font.bold = True
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.font.italic = name == "Heading 4"
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        s.paragraph_format.keep_with_next = True
    styles["Heading 1"].paragraph_format.page_break_before = True
    s = styles["Heading 4"]
    s.paragraph_format.space_before = Pt(8)
    s.paragraph_format.space_after = Pt(4)
    s.element.get_or_add_pPr()
    if s.element.pPr.find(qn("w:outlineLvl")) is None:
        s.element.pPr.append(el("w:outlineLvl", **{"w:val": "3"}))
        order_ppr(s.element.pPr)

    caption = styles["Caption"]
    caption.font.name = BODY_FONT
    caption.font.size = Pt(9)
    caption.font.bold = True
    caption.font.italic = True
    caption.font.color.rgb = RGBColor(0, 0, 0)
    caption.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_after = Pt(10)
    for kind in CAPTION_KINDS:
        name = f"Caption {kind}"
        if name not in [x.name for x in styles]:
            st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = caption
            st.quick_style = False

    if "Code Block" not in [x.name for x in styles]:
        code = styles.add_style("Code Block", WD_STYLE_TYPE.PARAGRAPH)
        code.base_style = normal
        code.font.name = CODE_FONT
        code.font.size = Pt(8.5)
        pf = code.paragraph_format
        pf.line_spacing = 1.0
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        ppr = code.element.get_or_add_pPr()
        ppr.append(el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": "F2F2F2"}))
        order_ppr(ppr)
    if "Table Text" not in [x.name for x in styles]:
        tt = styles.add_style("Table Text", WD_STYLE_TYPE.PARAGRAPH)
        tt.base_style = normal
        tt.font.size = Pt(10)
        tt.paragraph_format.line_spacing = 1.0
        tt.paragraph_format.space_after = Pt(2)
        tt.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    names = {x.name for x in styles}
    for level in range(1, 10):  # TOC and list entries: left aligned, not justified like body text
        if f"toc {level}" in names:
            styles[f"toc {level}"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for name in ("Header", "Footer"):  # stops inside the text width (the styles had a right stop past it)
        _tabs(styles[name].element.get_or_add_pPr(), [("center", TEXT_WIDTH_TWIPS // 2), ("right", TEXT_WIDTH_TWIPS)])
    for name in ("List Bullet", "List Number"):
        styles[name].font.name = BODY_FONT
        styles[name].font.size = Pt(12)
        styles[name].paragraph_format.line_spacing = 1.5
        styles[name].paragraph_format.space_after = Pt(3)


def keep_tables_with_captions(doc) -> None:
    """A caption below a table must not be pushed to the next page alone: keep the table's last row with it."""
    for tbl in doc.element.body.iter(qn("w:tbl")):
        nxt = tbl.getnext()
        if nxt is None or nxt.tag != qn("w:p") or "Caption" not in style_name(doc, nxt):
            continue
        rows = tbl.findall(qn("w:tr"))
        for p_el in rows[-1].iter(qn("w:p")):
            Paragraph(p_el, doc).paragraph_format.keep_with_next = True


def classify_captions(doc) -> None:
    """One caption style per kind, so the Lists of Figures / Diagrams / Tables / Code are TOC fields."""
    for p_el in all_paragraphs(doc):
        p = Paragraph(p_el, doc)
        if not p.style.name.startswith("Caption"):
            continue
        if not p.text.strip() and not has_picture(p_el):  # a stray empty caption from the source documents
            p_el.getparent().remove(p_el)
            continue
        flatten_fields(p_el)
        text = p.text.strip()
        kind = next((k for k in CAPTION_KINDS if text.startswith(k + " ")), None)
        if kind:
            p.style = doc.styles[f"Caption {kind}"]


# ----------------------------------------------------------------------------------------------- Markdown rendering

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|\[TO FILL[^\]]*\])")


def add_inline(paragraph: Paragraph, text: str, size: float | None = None) -> None:
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`"):
            run = paragraph.add_run(part[1:-1])
            run.font.name = CODE_FONT
            run.font.size = Pt((size or 12) - 1.5)
            continue
        elif part.startswith("[TO FILL"):
            run = paragraph.add_run(part)
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
            run.bold = True
        elif part.startswith("*") and part.endswith("*"):
            run = paragraph.add_run(part[1:-1])
            run.italic = True
        else:
            run = paragraph.add_run(part)
        if size:
            run.font.size = Pt(size)


def resolve_asset(path: str) -> Path:
    for base in (ASSETS, REPO / "docs", REPO, FYP):
        candidate = base / path
        if candidate.is_file():
            return candidate
    raise SystemExit(f"Missing asset: {path}")


def add_caption(doc, text: str) -> None:
    kind = next((k for k in CAPTION_KINDS if text.startswith(k + " ")), None)
    p = doc.add_paragraph(text, style=f"Caption {kind}" if kind else "Caption")
    if not kind:
        raise SystemExit(f"Caption without a kind: {text}")
    del p


def set_cell_shading(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    tcpr.append(el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": fill}))


def add_table(doc, rows: list[list[str]], widths: list[float] | None = None) -> None:
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.style = doc.styles["Table Grid"]
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j, value in enumerate(row):
            cell = table.cell(i, j)
            cell.paragraphs[0].style = doc.styles["Table Text"]
            lines = value.split("<br>")
            for k, line in enumerate(lines):
                p = cell.paragraphs[0] if k == 0 else cell.add_paragraph(style="Table Text")
                add_inline(p, line.strip(), size=10)
                if i == 0:
                    for r in p.runs:
                        r.bold = True
            if i == 0:
                set_cell_shading(cell, "E7E6E6")
    header = table.rows[0]._tr.get_or_add_trPr()
    header.append(el("w:tblHeader"))
    if widths:
        for row in table.rows:
            for j, w in enumerate(widths):
                row.cells[j].width = Inches(w)


def add_code(doc, lines: list[str], size: float | None = None) -> None:
    for line in lines or [""]:
        p = doc.add_paragraph(style="Code Block")
        run = p.add_run(line.replace("\t", "    ") or " ")
        run.font.name = CODE_FONT
        if size:
            run.font.size = Pt(size)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def page_break(doc) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def render_markdown(doc, text: str) -> None:
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("<!--"):
            i += 1
            continue
        if stripped == r"\newpage":
            page_break(doc)
            i += 1
            continue
        if m := re.match(r"^(#{1,4})\s+(.*)$", stripped):
            doc.add_heading(m.group(2).strip(), level=len(m.group(1)))
            i += 1
            continue
        if m := re.match(r'^::include\s+(\S+)\s+caption="([^"]+)"$', stripped):
            source = REPO / m.group(1)
            add_caption(doc, m.group(2))
            add_code(doc, source.read_text(encoding="utf-8").rstrip("\n").splitlines(), size=7.5)
            i += 1
            continue
        if stripped.startswith("```"):
            caption = re.search(r'caption="([^"]+)"', stripped)
            j = i + 1
            block = []
            while not lines[j].strip().startswith("```"):
                block.append(lines[j].rstrip())
                j += 1
            if caption:
                add_caption(doc, caption.group(1))
            add_code(doc, block)
            i = j + 1
            continue
        if m := re.match(r"^!\[([^\]]*)\]\(([^)]+)\)(\{width=([\d.]+)\})?$", stripped):
            width = float(m.group(4)) if m.group(4) else 6.0
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.line_spacing = 1.0
            if m.group(2) == "android:":
                shots = sorted(x for x in ANDROID_DIR.glob("*") if x.suffix.lower() in (".png", ".jpg", ".jpeg"))
                if shots:
                    each = min(2.0, (6.2 - 0.1 * len(shots[:3])) / len(shots[:3]))
                    for x in shots[:3]:
                        p.add_run().add_picture(str(x), width=Inches(each))
                        p.add_run("  ")
                else:
                    add_inline(p, "[TO FILL: put 2-3 Android screenshots (home, results with the sticky Buy bar, "
                                  "the marketplace app opened by Buy) in report\\android and rebuild]")
            else:
                p.add_run().add_picture(str(resolve_asset(m.group(2))), width=Inches(width))
            if m.group(1):
                add_caption(doc, m.group(1))
            i += 1
            continue
        if stripped.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            widths = None
            if i < len(lines) and lines[i].strip().startswith("{widths="):
                widths = [float(w) for w in lines[i].strip()[8:-1].split(",")]
                i += 1
            add_table(doc, rows, widths)
            if i < len(lines) and lines[i].strip().startswith("Table: "):
                add_caption(doc, lines[i].strip()[7:])
                i += 1
            else:
                doc.add_paragraph().paragraph_format.space_after = Pt(0)
            continue
        if m := re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", line):
            level = len(m.group(1)) // 2
            style = "List Number" if m.group(2)[0].isdigit() else "List Bullet"
            if level:
                style += " 2"
            p = doc.add_paragraph(style=style)
            add_inline(p, m.group(3))
            i += 1
            continue
        # paragraph: join following non-blank, non-block lines
        buf = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
                r"^(#{1,4}\s|[-*]\s|\d+\.\s|\||!\[|```|\\newpage)", lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        p = doc.add_paragraph()
        add_inline(p, " ".join(buf))


def render_file(doc, name: str) -> None:
    render_markdown(doc, (CONTENT / name).read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------------------------- sections

SECTION_MARK = "§§SECTION§§"


def mark_section_end(doc) -> None:
    doc.add_paragraph(SECTION_MARK)


def sect_pr(orientation: str = "portrait", margins: dict | None = None) -> OxmlElement:
    sp = el("w:sectPr")
    portrait = orientation == "portrait"
    w, h = (11906, 16838) if portrait else (16838, 11906)
    pg = el("w:pgSz", **{"w:w": str(w), "w:h": str(h)})
    if not portrait:
        pg.set(qn("w:orient"), "landscape")
    sp.append(pg)
    m = margins or {"top": 1440, "right": 1259, "bottom": 1440, "left": 1440, "header": 708, "footer": 708}
    sp.append(el("w:pgMar", **{f"w:{k}": str(v) for k, v in m.items()}, **{"w:gutter": "0"}))
    sp.append(el("w:cols", **{"w:space": "708"}))
    return sp


def convert_marks(doc, specs: list[OxmlElement]) -> None:
    marks = [p for p in all_paragraphs(doc) if para_text(p) == SECTION_MARK]
    if len(marks) != len(specs):
        raise SystemExit(f"{len(marks)} section marks for {len(specs)} section definitions")
    for p, sp in zip(marks, specs, strict=True):
        for r in p.findall(qn("w:r")):
            p.remove(r)
        ppr = p.find(qn("w:pPr"))
        if ppr is None:
            ppr = el("w:pPr")
            p.insert(0, ppr)
        spacing = el("w:spacing", **{"w:after": "0", "w:line": "240", "w:lineRule": "auto"})
        ppr.append(spacing)
        ppr.append(sp)
        order_ppr(ppr)


def setup_sections(doc, specs: list[OxmlElement]) -> None:
    """Cover (no header), front matter (roman, from i), first body section (arabic, from 1). Every later section
    inherits header/footer and continues the numbering; landscape sections keep their size."""
    sections = list(doc.sections)
    idx_cover = next(i for i, s in enumerate(sections) if s._sectPr is specs[0])
    idx_front = next(i for i, s in enumerate(sections) if s._sectPr is specs[1])
    if (idx_cover, idx_front) != (0, 1):
        raise SystemExit(f"Unexpected section layout: cover {idx_cover}, front matter {idx_front}")
    for s in sections:
        sp = s._sectPr
        for tag in ("w:headerReference", "w:footerReference", "w:titlePg", "w:pgNumType"):
            for e in sp.findall(qn(tag)):
                sp.remove(e)
        s.start_type = WD_SECTION.NEW_PAGE
    front, body = sections[1], sections[2]
    front._sectPr.append(el("w:pgNumType", **{"w:fmt": "lowerRoman", "w:start": "1"}))
    body._sectPr.append(el("w:pgNumType", **{"w:fmt": "decimal", "w:start": "1"}))
    for s in sections[3:]:
        s._sectPr.append(el("w:pgNumType", **{"w:fmt": "decimal"}))
    for s, body_part in ((front, False), (body, True)):
        s.header.is_linked_to_previous = False
        s.footer.is_linked_to_previous = False
        write_header(s.header, body_part)
        write_footer(s.footer)
    for s in sections[3:]:
        s.header.is_linked_to_previous = True
        s.footer.is_linked_to_previous = True
    # The cover: blank header/footer parts so nothing is inherited backwards
    cover = sections[0]
    cover.header.is_linked_to_previous = False
    cover.footer.is_linked_to_previous = False
    for part in (cover.header, cover.footer):
        for p in part.paragraphs:
            for r in p.runs:
                r.text = ""


def _rule(paragraph: Paragraph, side: str) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    borders = el("w:pBdr")
    borders.append(el(f"w:{side}", **{"w:val": "single", "w:sz": "6", "w:space": "1", "w:color": "000000"}))
    ppr.append(borders)
    order_ppr(ppr)


def _tabs(paragraph: Paragraph, stops: list[tuple[str, int]]) -> None:
    """Set tab stops on a style or paragraph pPr, replacing any it already has."""
    ppr = paragraph._p.get_or_add_pPr() if isinstance(paragraph, Paragraph) else paragraph
    for old in ppr.findall(qn("w:tabs")):
        ppr.remove(old)
    tabs = el("w:tabs")
    for kind, pos in stops:
        tabs.append(el("w:tab", **{"w:val": kind, "w:pos": str(pos)}))
    ppr.append(tabs)
    order_ppr(ppr)


TEXT_WIDTH_TWIPS = 11906 - 1440 - 1259


def write_header(header, body_part: bool) -> None:
    p = header.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.style = header.part.document.styles["Normal"] if False else p.style
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _rule(p, "bottom")
    run = p.add_run(HEADER_TEXT + "\t\tPage ")
    for x in (run,):
        x.font.name, x.font.size = BODY_FONT, Pt(10)
    add_field(p, "PAGE", "1")
    if body_part:
        p.add_run(" of ")
        add_field(p, "PAGEREF _ReportEnd \\h", "1")
    for r in p.runs:
        r.font.name, r.font.size = BODY_FONT, Pt(10)


def write_footer(footer) -> None:
    p = footer.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _rule(p, "top")
    run = p.add_run(FOOTER_TEXT)
    run.font.name, run.font.size = BODY_FONT, Pt(9)


def bookmark_end(doc) -> None:
    """Bookmark on the last paragraph: the header's 'of N' is PAGEREF to it (arabic body page count)."""
    p = doc.add_paragraph()
    p._p.append(el("w:bookmarkStart", **{"w:id": "990001", "w:name": "_ReportEnd"}))
    p._p.append(el("w:bookmarkEnd", **{"w:id": "990001"}))


# ----------------------------------------------------------------------------------------------- front matter

def toc_page(doc, title: str, instr: str) -> None:
    p = doc.add_paragraph(title, style="TOC Heading")
    p.paragraph_format.page_break_before = True
    for r in p.runs:
        r.font.name, r.font.size, r.bold = BODY_FONT, Pt(16), True
        r.font.color.rgb = RGBColor(0, 0, 0)
    add_field(doc.add_paragraph(), instr, "Right-click and choose Update Field.")


def front_matter(doc) -> None:
    render_file(doc, "00_front_matter.md")
    toc_page(doc, "TABLE OF CONTENTS", 'TOC \\o "1-3" \\h \\z \\u')
    for kind, title in (("Figure", "LIST OF FIGURES"), ("Diagram", "LIST OF DIAGRAMS"),
                        ("Table", "LIST OF TABLES"), ("Code", "LIST OF CODE LISTINGS")):
        toc_page(doc, title, f'TOC \\h \\z \\t "Caption {kind},1"')


# ----------------------------------------------------------------------------------------------- build

def build() -> Path:
    fixes = yaml.safe_load((HERE / "fixes.yaml").read_text(encoding="utf-8"))

    master = docx.Document(DOC2)
    for e in body_elements(master):
        master.element.body.remove(e)
    setup_styles(master)
    composer = Composer(master)
    doc = composer.doc

    specs: list[OxmlElement] = []
    # 0. cover
    composer.append(prepare_cover())
    mark_section_end(doc)
    specs.append(sect_pr(margins={"top": 1580, "right": 660, "bottom": 280, "left": 1660,
                                  "header": 720, "footer": 720}))
    # 1. front matter
    front_matter(doc)
    mark_section_end(doc)
    specs.append(sect_pr())

    # 2. Chapters 1–2 (Doc I) and Chapter 3 (Doc II)
    part1 = trimmed(DOC1, "CHAPTER 1: INTRODUCTION", "REFERENCES")
    apply_fixes(part1, fixes["doc1"], "Doc I")
    split_text_and_picture(part1)
    drop_empty_tail(part1)
    composer.append(part1)
    part2 = trimmed(DOC2, "CHAPTER 3: METHODOLOGY AND SYSTEM DESIGN", "REFERENCES")
    apply_fixes(part2, fixes["doc2"], "Doc II")
    number_requirements(part2)
    split_text_and_picture(part2)
    drop_empty_tail(part2)
    composer.append(part2)

    # 3. Chapters 4–7, references
    for name in ("04_system_design.md", "05_system_development.md", "06_testing_evaluation.md",
                 "07_conclusion.md", "08_references.md"):
        render_file(doc, name)

    # 4. Appendices
    render_file(doc, "09_appendix_a.md")
    appendix = trimmed(DOC2, "APPENDIX A: PRICEE USER SURVEY QUESTIONNAIRE", "APPENDIX C: TURNITIN")
    apply_fixes(appendix, fixes["doc2_appendices"], "Doc II appendices")
    drop_empty_tail(appendix)
    composer.append(appendix)
    for name in ("10_appendix_d_user_manual.md", "11_appendix_e_test_cases.md", "12_appendix_f_uat.md",
                 "13_appendix_g_code.md", "14_appendix_h_turnitin.md"):
        render_file(doc, name)
    bookmark_end(doc)

    convert_marks(doc, specs)
    classify_captions(doc)
    keep_tables_with_captions(doc)
    setup_sections(doc, specs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)
    return OUT_DOCX


def build_uat() -> list[Path]:
    """The UAT form and recording sheet (Appendix F) as printable stand-alone documents in report/uat."""
    text = (CONTENT / "12_appendix_f_uat.md").read_text(encoding="utf-8")
    text = text.split("<!-- results -->")[0]   # the completed results stay in the report only
    form, sheet = text.split("<!-- sheet -->")
    form = form.replace("# APPENDIX F: USER ACCEPTANCE TEST FORM, RECORDING SHEET AND RESULTS",
                        "# PRICEE USER ACCEPTANCE TEST")
    outputs = []
    for name, body, landscape in (("Pricee_UAT_Form.docx", form, False),
                                  ("Pricee_UAT_Recording_Sheet.docx", "# PRICEE UAT RECORDING SHEET\n" + sheet, True)):
        doc = docx.Document(DOC2)
        for e in body_elements(doc):
            doc.element.body.remove(e)
        setup_styles(doc)
        doc.styles["Heading 1"].paragraph_format.page_break_before = False
        render_markdown(doc, body)
        section = doc.sections[-1]
        for e in section._sectPr.findall(qn("w:pgNumType")):
            section._sectPr.remove(e)
        if landscape:
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width, section.page_height = section.page_height, section.page_width
            section.left_margin = section.right_margin = Inches(0.6)
        for part in (section.header, section.footer):
            part.is_linked_to_previous = False
            for p in part.paragraphs:
                for r in list(p.runs):
                    r._r.getparent().remove(r._r)
        section.footer.paragraphs[0].add_run(f"Pricee final year project, {STUDENT} ({STUDENT_ID})").font.size = Pt(9)
        path = OUT_DIR / "uat" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(path)
        outputs.append(path)
    return outputs


def export_pdf(path: Path) -> Path:
    script = HERE / "update_and_export.ps1"
    result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                             "-Docx", str(path)], capture_output=True, text=True)
    print(result.stdout.strip())
    if result.returncode != 0:
        print(result.stderr)
        raise SystemExit("Word could not update fields / export the PDF.")
    return path.with_suffix(".pdf")


if __name__ == "__main__":
    out = build()
    print("Saved", out)
    for uat in build_uat():
        print("Saved", uat)
    if "--no-pdf" not in sys.argv:
        print("Saved", export_pdf(out))
