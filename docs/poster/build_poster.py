"""Build the Pricee A1 poster on the FDSIT template.

The template's header (the faculty title placeholder and the INTI-IU logo picture) is kept exactly as
it is; everything else on the poster slide is replaced, and the instructions slide is removed.

    python docs/poster/build_poster.py [template.pptx] [out.pptx]

Needs python-pptx and Pillow (text is measured with the Windows Segoe UI fonts so the layout is
computed, not guessed). Run make_assets.py first.
"""

import sys
from pathlib import Path

from lxml import etree
from PIL import Image, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Cm, Pt

HERE = Path(__file__).parent
ASSETS = HERE / "assets"
ICONS = ASSETS / "icons"
SCREENS = ASSETS / "screens"
LOGOS = HERE.parent.parent / "app" / "assets" / "platforms"
FYP = HERE.parent.parent.parent
TEMPLATE = FYP / "FDSIT Poster Presentation Template.pptx"
OUT = FYP / "poster" / "Pricee_Poster_A1.pptx"
KEEP = ("Title 3", "Picture 21")  # the locked header: faculty title and INTI-IU logo

# Palette: the app's emerald storefront, with the faculty red as the accent for headline numbers.
FOREST = "0B3B2E"
DEEP = "15803D"
EMERALD = "16A34A"
MINT = "ECFDF3"
MINT2 = "DCFCE7"
ON_FOREST = "E7F5EC"
ON_FOREST_MUTED = "A8C7B5"
INK = "0F1A14"
MUTED = "56665D"
PAGE = "F1F6F2"
BORDER = "DDE7E0"
RED = "C00000"
WHITE = "FFFFFF"
# Match-weight segments: validated categorical palette (dataviz validate_palette.js, all checks pass).
WEIGHT_COLOURS = ["16A34A", "0369A1", "B45309", "9333EA"]

FONT_FILES = {"regular": "segoeui.ttf", "bold": "segoeuib.ttf", "semibold": "seguisb.ttf", "black": "seguibl.ttf"}
FONT_NAMES = {"regular": "Segoe UI", "bold": "Segoe UI", "semibold": "Segoe UI Semibold", "black": "Segoe UI Black"}
LINE = 1.2  # line height as a multiple of the font size (set exactly on every paragraph)
PT_CM = 2.54 / 72

W, H = 30267275 / 360000, 21396325 / 360000  # the template's A1 landscape slide, cm (84.08 × 59.43)

_fonts: dict = {}


def font(weight: str) -> ImageFont.FreeTypeFont:
    if weight not in _fonts:
        _fonts[weight] = ImageFont.truetype(FONT_FILES[weight], 200)
    return _fonts[weight]


def text_cm(text: str, pt: float, weight: str = "regular") -> float:
    return font(weight).getlength(text) / 200 * pt * PT_CM


def wrap(text: str, pt: float, weight: str, width: float) -> list[str]:
    lines, line = [], ""
    for word in text.split(" "):
        trial = f"{line} {word}".strip()
        if line and text_cm(trial, pt, weight) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    return lines


def line_h(pt: float) -> float:
    return pt * LINE * PT_CM


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


# ---------------------------------------------------------------- shapes


def _alpha(fill_parent, alpha: float) -> None:
    clr = fill_parent.find(qn("a:solidFill")).find(qn("a:srgbClr"))
    etree.SubElement(clr, qn("a:alpha")).set("val", str(int(alpha * 100000)))


def shadow(shape, blur: float = 0.8, dist: float = 0.25, alpha: float = 0.16) -> None:
    sp_pr = shape._element.spPr
    eff = etree.SubElement(sp_pr, qn("a:effectLst"))
    sh = etree.SubElement(eff, qn("a:outerShdw"), blurRad=str(Cm(blur)), dist=str(Cm(dist)), dir="5400000",
                          algn="t", rotWithShape="0")
    clr = etree.SubElement(sh, qn("a:srgbClr"), val="0B3B2E")
    etree.SubElement(clr, qn("a:alpha")).set("val", str(int(alpha * 100000)))


def box(slide, x, y, w, h, fill=None, radius=0.0, line=None, line_w=0.05, alpha=None,
        shape=MSO_SHAPE.ROUNDED_RECTANGLE, grad=None, grad_angle=0, shade=None, rotation=0.0):
    kind = shape if (radius or shape != MSO_SHAPE.ROUNDED_RECTANGLE) else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(kind, Cm(x), Cm(y), Cm(w), Cm(h))
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = min(0.5, radius / min(w, h))
    if grad:
        shp.fill.gradient()
        shp.fill.gradient_angle = grad_angle
        stops = shp.fill.gradient_stops
        stops[0].color.rgb, stops[0].position = rgb(grad[0]), 0.0
        stops[1].color.rgb, stops[1].position = rgb(grad[1]), 1.0
    elif fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            _alpha(shp._element.spPr, alpha)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Cm(line_w)
    else:
        shp.line.fill.background()
    if shade:
        shadow(shp, **shade)
    if rotation:
        shp.rotation = rotation
    shp.text_frame.text = ""
    return shp


def text(slide, x, y, w, content, pt=24, weight="regular", color=INK, align="l", h=None, anchor="t",
         space_after=0.0, spacing=None):
    """Write text; content is a string, or a list of paragraphs, each a string or a list of runs
    (text, {pt, weight, color}). Returns the height used in cm (from measured wrapping)."""
    paras = content if isinstance(content, list) else [content]
    used = 0.0
    for para in paras:
        runs = para if isinstance(para, list) else [(para, {})]
        size = max(r[1].get("pt", pt) for r in runs)
        joined = "".join(r[0] for r in runs)
        lines = wrap(joined, size, runs[0][1].get("weight", weight), w)
        used += len(lines) * line_h(size)
    used += space_after * (len(paras) - 1)
    tb = slide.shapes.add_textbox(Cm(x), Cm(y), Cm(w), Cm(h if h is not None else used + 0.05))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        runs = para if isinstance(para, list) else [(para, {})]
        size = max(r[1].get("pt", pt) for r in runs)
        p.line_spacing = Pt(size * LINE)
        if space_after and i < len(paras) - 1:
            p.space_after = Cm(space_after)
        for chunk, style in runs:
            r = p.add_run()
            r.text = chunk
            wgt = style.get("weight", weight)
            r.font.name = FONT_NAMES[wgt]
            r.font.bold = wgt == "bold"
            r.font.size = Pt(style.get("pt", pt))
            r.font.color.rgb = rgb(style.get("color", color))
            if spacing:
                r.font._element.set("spc", str(int(spacing * 100)))
    return used


def icon(slide, name, colour, x, y, size):
    return slide.shapes.add_picture(str(ICONS / f"{name}--{colour}.png"), Cm(x), Cm(y), Cm(size), Cm(size))


def picture(slide, path, x, y, w, h, region=None, radius_pct=None):
    """Place an image cropped to `region` (l, t, r, b in px), trimmed at the bottom to fill w×h."""
    with Image.open(path) as im:
        iw, ih = im.size
    l, t, r, b = region or (0, 0, iw, ih)
    want_h = (r - l) * h / w
    b = min(ih, t + want_h)
    if b - t < want_h:  # not tall enough: trim the width instead
        r = l + (b - t) * w / h
    pic = slide.shapes.add_picture(str(path), Cm(x), Cm(y), Cm(w), Cm(h))
    pic.crop_left, pic.crop_top = l / iw, t / ih
    pic.crop_right, pic.crop_bottom = 1 - r / iw, 1 - b / ih
    if radius_pct is not None:
        geom = pic._element.spPr.find(qn("a:prstGeom"))
        geom.set("prst", "roundRect")
        av = geom.find(qn("a:avLst"))
        etree.SubElement(av, qn("a:gd"), name="adj", fmla=f"val {int(radius_pct * 1000)}")
    return pic


def fit_logo(slide, platform, cx, cy, max_w, max_h):
    with Image.open(LOGOS / f"{platform}.png") as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    slide.shapes.add_picture(str(LOGOS / f"{platform}.png"), Cm(cx - w / 2), Cm(cy - h / 2), Cm(w), Cm(h))


# ---------------------------------------------------------------- building blocks


def section_title(slide, x, y, w, number, title):
    box(slide, x, y, 2.1, 2.1, fill=EMERALD, shape=MSO_SHAPE.OVAL, shade={"blur": 0.4, "dist": 0.1, "alpha": 0.2})
    text(slide, x, y, 2.1, number, pt=28, weight="black", color=WHITE, align="c", h=2.1, anchor="m")
    text(slide, x + 2.6, y, w - 2.6, title, pt=38, weight="black", color=FOREST, h=2.1, anchor="m")
    end = x + 2.6 + text_cm(title, 38, "black") + 0.6
    if end < x + w - 0.5:
        box(slide, end, y + 1.0, x + w - end, 0.1, fill="BFE3CB")


def sub_title(slide, x, y, w, icon_name, title, colour=FOREST, pt=30):
    icon(slide, icon_name, "green", x, y + 0.05, 1.25)
    text(slide, x + 1.6, y, w - 1.6, title, pt=pt, weight="black", color=colour, h=1.35, anchor="m")
    return 1.35


def browser_card(slide, x, y, w, image, region, label):
    bar = 0.95
    ratio = (region[3] - region[1]) / (region[2] - region[0])
    inner_w = w - 0.3
    img_h = inner_w * ratio
    h = bar + img_h + 0.15
    box(slide, x, y, w, h, fill="E9EFEB", radius=0.45, shade={"blur": 1.4, "dist": 0.45, "alpha": 0.32})
    for i, c in enumerate(("F87171", "FBBF24", "34D399")):
        box(slide, x + 0.45 + i * 0.5, y + bar / 2 - 0.17, 0.34, 0.34, fill=c, shape=MSO_SHAPE.OVAL)
    text(slide, x + 2.2, y, w - 2.6, label, pt=18, weight="semibold", color=MUTED, h=bar, anchor="m")
    picture(slide, image, x + 0.15, y + bar, inner_w, img_h, region)
    return h


def laptop(slide, x, y, screen_w, image, region):
    ratio = (region[3] - region[1]) / (region[2] - region[0])
    screen_h = screen_w * ratio
    pad, chin = 0.7, 0.45
    bez_w, bez_h = screen_w + 2 * pad, screen_h + pad + chin
    box(slide, x, y, bez_w, bez_h, fill="111827", radius=0.7, shade={"blur": 1.8, "dist": 0.6, "alpha": 0.4})
    box(slide, x + bez_w / 2 - 0.12, y + pad / 2 - 0.12, 0.24, 0.24, fill="374151", shape=MSO_SHAPE.OVAL)
    picture(slide, image, x + pad, y + pad, screen_w, screen_h, region)
    base_y = y + bez_h
    box(slide, x - 2.2, base_y, bez_w + 4.4, 0.9, grad=("E5E7EB", "9CA3AF"), grad_angle=90, radius=0.45,
        shade={"blur": 1.0, "dist": 0.3, "alpha": 0.3})
    box(slide, x + bez_w / 2 - 2.6, base_y, 5.2, 0.32, fill="9CA3AF", radius=0.16)
    return bez_w, bez_h + 0.9


# ---------------------------------------------------------------- the poster


def build(template: Path, out: Path) -> None:
    prs = Presentation(str(template))
    # Drop the instructions slide (the first one); keep the poster canvas.
    sld_ids = prs.slides._sldIdLst
    first = list(sld_ids)[0]
    prs.part.drop_rel(first.get(qn("r:id")))
    sld_ids.remove(first)
    slide = prs.slides[0]
    for shp in list(slide.shapes):
        if shp.name not in KEEP:
            shp._element.getparent().remove(shp._element)

    band_top, band_bottom = 9.0, 24.8
    page_bottom = 56.45

    # ---- page background below the header, hero band
    box(slide, 0, band_top, W, page_bottom - band_top, fill=PAGE)
    box(slide, 0, band_top, W, band_bottom - band_top, grad=(FOREST, DEEP), grad_angle=0)
    for i in range(7):  # dot texture
        for j in range(4):
            box(slide, 30.4 + i * 0.75, 10.0 + j * 0.75, 0.14, 0.14, fill=WHITE, alpha=0.25, shape=MSO_SHAPE.OVAL)

    # ---- hero, left: project title
    hx, hw = 2.4, 33.5
    pill_text = "FINAL YEAR PROJECT  ·  2026"
    pw = text_cm(pill_text, 20, "bold") + 1.4
    box(slide, hx, 10.0, pw, 1.15, fill=MINT2, radius=0.575)
    text(slide, hx, 10.0, pw, pill_text, pt=20, weight="bold", color=FOREST, align="c", h=1.15, anchor="m")

    tile = 4.0
    box(slide, hx, 11.85, tile, tile, fill=WHITE, radius=1.0, rotation=-8,
        shade={"blur": 0.8, "dist": 0.25, "alpha": 0.3})
    icon(slide, "pricetag", "green", hx + 0.75, 12.6, tile - 1.5)
    text(slide, hx + tile + 0.9, 10.95, 28, "Pricee", pt=150, weight="black", color=WHITE, h=6.0, anchor="m")

    y = 17.35
    y += text(slide, hx, y, hw, "AI Cross-Platform Product Matching and Price Comparison System for "
              "Malaysian E-Commerce", pt=34, weight="bold", color=WHITE)
    y += 0.35
    y += text(slide, hx, y, hw, "Find the same product. Pay the lowest true total.", pt=28,
              weight="semibold", color="86EFAC")
    pills_y = max(y + 0.55, 22.1)
    pill_w, pill_h, gap = 7.7, 1.9, 0.55
    for i, p in enumerate(("shopee", "lazada", "taobao", "aliexpress")):
        px = hx + i * (pill_w + gap)
        box(slide, px, pills_y, pill_w, pill_h, fill=WHITE, radius=pill_h / 2,
            shade={"blur": 0.5, "dist": 0.15, "alpha": 0.25})
        fit_logo(slide, p, px + pill_w / 2, pills_y + pill_h / 2, pill_w - 2.0, pill_h - 0.75)

    # ---- hero, right: system screenshots (desktop web app)
    text(slide, 39.0, 9.75, 12, "SYSTEM SCREENSHOTS", pt=20, weight="bold", color="86EFAC", spacing=2)
    lap_x, lap_y, screen_w = 52.6, 10.05, 26.6
    laptop(slide, lap_x, lap_y, screen_w, SCREENS / "results.png", (0, 0, 2880, 1440))
    card_a = browser_card(slide, 39.0, 10.85, 14.4, SCREENS / "photo.png", (220, 360, 1915, 1185),
                          "Search by photo")
    card_b_y = 10.85 + card_a + 0.4
    card_b = browser_card(slide, 40.8, card_b_y, 14.4, SCREENS / "home.png", (225, 290, 2650, 1095), "Home")
    assert card_b_y + card_b < 26.3 - 1.0, "home card too close to the column headings"
    cap = "Results ranked by true total"
    cw = text_cm(cap, 20, "bold") + 1.6
    cx = lap_x + 2 * 0.7 + screen_w - cw - 0.4
    box(slide, cx, 21.9, cw, 1.2, fill=EMERALD, radius=0.6, shade={"blur": 0.5, "dist": 0.15, "alpha": 0.35})
    text(slide, cx, 21.9, cw, cap, pt=20, weight="bold", color=WHITE, align="c", h=1.2, anchor="m")

    # ---- four columns
    margin, gutter = 1.6, 1.2
    col_w = (W - 2 * margin - 3 * gutter) / 4
    cols = [margin + i * (col_w + gutter) for i in range(4)]
    top = 26.3
    body_y = top + 2.7

    # 01 Problem statement
    x = cols[0]
    section_title(slide, x, top, col_w, "01", "Problem Statement")
    y = body_y
    problems = [
        ("git-compare-outline", "Same product, different names",
         "“TWS Earbuds Pro X” on Shopee is “Wireless Earphone 5.3” on Taobao."),
        ("receipt-outline", "Hidden landed cost",
         "Shipping, 8% SST, vouchers and yuan prices change what you really pay."),
        ("globe-outline", "No tool covers Malaysia",
         "Google Shopping and cashback sites skip Shopee, Lazada and China."),
    ]
    # survey: what shoppers told us (sized to its content, anchored to the bottom of the column)
    stats = [("95.7%", "compare prices across platforms"), ("70.2%", "later found it cheaper elsewhere"),
             ("48.9%", "check every app by hand"), ("87.2%", "look beyond the item price")]
    tile_gap = 0.4
    tw = (col_w - 1.2 - tile_gap) / 2
    lab_h = max(len(wrap(lbl, 20, "semibold", tw - 0.8)) for _, lbl in stats) * line_h(20)
    th = 0.25 + line_h(54) + lab_h + 0.4
    survey_h = 2.3 + 2 * th + tile_gap + 1.15
    survey_top = page_bottom - survey_h
    # problem cards share the space above it
    inner = col_w - 4.1
    sizes = [(len(wrap(h_, 26, "bold", inner)) * line_h(26), len(wrap(b_, 24, "regular", inner)) * line_h(24))
             for _, h_, b_ in problems]
    card_gap = 0.4
    spare = survey_top - 0.5 - y - sum(hh + bh + 0.8 for hh, bh in sizes) - card_gap * (len(problems) - 1)
    col1_gap = spare
    pad = 0.4 + max(0.0, spare) / len(problems) / 2
    for (ic, head, body), (hh, bh) in zip(problems, sizes):
        card_h = hh + bh + 2 * pad
        box(slide, x, y, col_w, card_h, fill=WHITE, radius=0.5, shade={"blur": 0.7, "dist": 0.15, "alpha": 0.1})
        box(slide, x + 0.45, y + (card_h - 2.4) / 2, 2.4, 2.4, fill=MINT2, radius=0.6)
        icon(slide, ic, "forest", x + 0.85, y + (card_h - 1.6) / 2, 1.6)
        text(slide, x + 3.4, y + pad, inner, head, pt=26, weight="bold", color=FOREST)
        text(slide, x + 3.4, y + pad + hh, inner, body, pt=24, color=MUTED)
        y += card_h + card_gap
    box(slide, x, survey_top, col_w, survey_h, fill=FOREST, radius=0.6,
        shade={"blur": 0.8, "dist": 0.2, "alpha": 0.2})
    icon(slide, "people-outline", "white", x + 0.6, survey_top + 0.55, 1.3)
    text(slide, x + 2.3, survey_top + 0.5, col_w - 2.8, "What 47 shoppers told us", pt=28, weight="black",
         color=WHITE, h=1.4, anchor="m")
    t_top = survey_top + 2.3
    for i, (value, label) in enumerate(stats):
        tx = x + 0.6 + (i % 2) * (tw + tile_gap)
        ty = t_top + (i // 2) * (th + tile_gap)
        box(slide, tx, ty, tw, th, fill=WHITE, radius=0.45)
        text(slide, tx + 0.4, ty + 0.25, tw - 0.8, value, pt=54, weight="black", color=RED)
        text(slide, tx + 0.4, ty + 0.25 + line_h(54), tw - 0.8, label, pt=20, weight="semibold", color=INK)
    text(slide, x + 0.6, page_bottom - 1.0, col_w - 1.2, "Source: Pricee user survey, 2026 (n = 47)",
         pt=18, color=ON_FOREST_MUTED)

    # 02 Project objectives
    x = cols[1]
    section_title(slide, x, top, col_w, "02", "Project Objectives")
    y = body_y
    objectives = [
        "Read any Shopee or Lazada link and search four marketplaces automatically.",
        "Recognise the same product with multimodal AI: photo, title, specs and brand.",
        "Calculate the true landed cost in ringgit: price, vouchers, shipping, SST and exchange rate.",
        "Search by photo, Google Lens-style, with Google Cloud Vision and CLIP.",
        "Measure matching accuracy with precision, recall and F1 on hand-labelled pairs.",
    ]
    for i, obj in enumerate(objectives, 1):
        box(slide, x, y, 1.75, 1.75, fill=MINT2, shape=MSO_SHAPE.OVAL)
        text(slide, x, y, 1.75, str(i), pt=28, weight="black", color=FOREST, align="c", h=1.75, anchor="m")
        used = text(slide, x + 2.35, y + 0.1, col_w - 2.35, obj, pt=24, color=INK)
        y += max(used + 0.1, 1.75) + 0.35
    # how the AI decides: tall segmented bar (one whole, four parts)
    y += 0.15
    ai_top = y
    inner_x, inner_w = x + 0.6, col_w - 1.2
    weights = [("Image (CLIP)", 40), ("Title (MiniLM)", 30), ("Specs", 20), ("Brand / model", 10)]
    ai_title = "How the AI decides it is the same product"
    ai_note = "Plus rules for model codes and sizes. Only confident matches (70%+) can be the Best deal."
    gap, bar_h = 0.08, 1.5
    usable = inner_w - gap * (len(weights) - 1)
    # a block too narrow for its share prints none; that share goes beside its name in the legend
    labelled = [usable * share / 100 - 0.3 >= text_cm(f"{share}%", 24, "bold") + 0.1 for _, share in weights]
    legend = [name if fits else f"{name} {share}%" for (name, share), fits in zip(weights, labelled)]
    legend_rows, lx = 1, inner_x
    for name in legend:
        item_w = 0.85 + text_cm(name, 20, "semibold") + 0.6
        if lx + item_w > inner_x + inner_w:
            legend_rows, lx = legend_rows + 1, inner_x
        lx += item_w
    ai_h = (0.55 + len(wrap(ai_title, 24, "bold", inner_w)) * line_h(24) + 0.35 + 1.5 + 0.35
            + legend_rows * line_h(20) + (legend_rows - 1) * 0.15 + 0.3
            + len(wrap(ai_note, 20, "regular", inner_w)) * line_h(20) + 0.55)
    box(slide, x, ai_top, col_w, ai_h, fill=WHITE, radius=0.5, shade={"blur": 0.7, "dist": 0.15, "alpha": 0.1})
    y += 0.55
    y += text(slide, inner_x, y, inner_w, ai_title, pt=24, weight="bold", color=FOREST) + 0.35
    bx = inner_x
    for (name, share), colour, fits in zip(weights, WEIGHT_COLOURS, labelled):
        seg = usable * share / 100
        box(slide, bx, y, seg, bar_h, fill=colour, radius=0.15)
        if fits:
            text(slide, bx + 0.3, y, seg - 0.3, f"{share}%", pt=24, weight="bold", color=WHITE, h=bar_h,
                 anchor="m")
        bx += seg + gap
    y += bar_h + 0.35
    lx, ly = inner_x, y
    for name, colour in zip(legend, WEIGHT_COLOURS):
        item_w = 0.85 + text_cm(name, 20, "semibold") + 0.6
        if lx + item_w > inner_x + inner_w:
            lx, ly = inner_x, ly + line_h(20) + 0.15
        box(slide, lx, ly + 0.17, 0.5, 0.5, fill=colour, radius=0.1)
        text(slide, lx + 0.75, ly, item_w, name, pt=20, weight="semibold", color=INK)
        lx += item_w
    y = ly + line_h(20) + 0.3
    y += text(slide, inner_x, y, inner_w, ai_note, pt=20, color=MUTED) + 0.55
    # built with
    y += 0.45
    y += sub_title(slide, x, y, col_w, "layers-outline", "Built with", pt=26) + 0.25
    stack = ["Python · FastAPI", "Playwright", "CLIP", "MiniLM", "FAISS", "Google Cloud Vision",
             "Expo · React Native"]
    cx, cy = x, y
    chip_h = 1.05
    for chip in stack:
        cw = text_cm(chip, 19, "semibold") + 0.9
        if cx + cw > x + col_w:
            cx, cy = x, cy + chip_h + 0.25
        box(slide, cx, cy, cw, chip_h, fill=WHITE, radius=chip_h / 2, line="BFE3CB", line_w=0.04)
        text(slide, cx, cy, cw, chip, pt=19, weight="semibold", color=FOREST, align="c", h=chip_h, anchor="m")
        cx += cw + 0.25
    col2_end = cy + chip_h

    # 03 System features
    x = cols[2]
    section_title(slide, x, top, col_w, "03", "System Features")
    y = body_y
    steps = [
        ("camera-outline", "Paste a link or snap a photo", "Shopee or Lazada link, or any product photo"),
        ("search-outline", "Search 4 marketplaces at once", "Live and in parallel, cached for an hour"),
        ("sparkles-outline", "AI finds the same product", "Strong, possible and low match labels"),
        ("receipt-outline", "Count the true total", "Every cost included, in ringgit"),
        ("cart-outline", "Buy in the marketplace app", "One tap opens the listing"),
    ]
    disc = 2.2
    step_tops = []
    for ic, head, body in steps:
        step_tops.append(y)
        hh = text(slide, x + disc + 0.6, y + 0.05, col_w - disc - 0.6, head, pt=26, weight="bold", color=FOREST)
        bh = text(slide, x + disc + 0.6, y + 0.05 + hh, col_w - disc - 0.6, body, pt=22, color=MUTED)
        y += max(hh + bh + 0.1, disc) + 0.55
    # connector line behind the discs
    box(slide, x + disc / 2 - 0.06, step_tops[0] + disc / 2, 0.12, step_tops[-1] - step_tops[0], fill="86EFAC")
    for (ic, _, _), sy in zip(steps, step_tops):
        box(slide, x, sy, disc, disc, fill=EMERALD, shape=MSO_SHAPE.OVAL,
            shade={"blur": 0.4, "dist": 0.1, "alpha": 0.2})
        icon(slide, ic, "white", x + 0.45, sy + 0.45, disc - 0.9)
    # the receipt: a worked true-total example (from the app's How it works page)
    y += 0.1
    r_top = y
    r_bottom = page_bottom - 0.55
    box(slide, x, r_top, col_w, r_bottom - r_top, fill=WHITE, radius=0.25)
    tooth = 0.7
    n = int(col_w / tooth)
    tw_ = col_w / n
    for i in range(n):  # zig-zag tear-off edge
        tri = box(slide, x + i * tw_, r_bottom - 0.02, tw_, 0.45, fill=WHITE, shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
        tri.rotation = 180
    rx, rw = x + 0.8, col_w - 1.6
    ry = r_top + 0.6
    icon(slide, "receipt-outline", "green", rx, ry, 1.3)
    text(slide, rx + 1.7, ry, rw - 1.7, "Worked example: the true total", pt=26, weight="black", color=FOREST,
         h=1.3, anchor="m")
    ry += 1.85
    rows = [("Item price (MYR)", "RM368.12", INK), ("Discount", "−RM19.56", DEEP),
            ("After discount", "RM348.56", INK), ("SST (8%)", "RM27.88", INK),
            ("Shipping to Malaysia", "RM45.00", INK)]
    row_h = line_h(24) + 0.3
    for label, value, colour in rows:
        text(slide, rx, ry, rw * 0.62, label, pt=24, color=MUTED)
        text(slide, rx + rw * 0.4, ry, rw * 0.6, value, pt=24, weight="semibold", color=colour, align="r")
        ry += row_h
    ry += 0.15
    for i in range(int(rw / 0.5)):  # dashed rule
        box(slide, rx + i * 0.5, ry, 0.28, 0.06, fill="9CA3AF")
    ry += 0.45
    text(slide, rx, ry, rw * 0.5, "True total", pt=30, weight="black", color=FOREST, h=line_h(44), anchor="m")
    text(slide, rx + rw * 0.3, ry, rw * 0.7, "RM421.44", pt=44, weight="black", color=EMERALD, align="r")
    ry += line_h(44) + 0.25
    text(slide, rx, ry, rw, "Foreign prices are converted at a live exchange rate.", pt=20, color=MUTED)
    col3_end = r_bottom

    # 04 System strength
    x = cols[3]
    section_title(slide, x, top, col_w, "04", "System Strength")
    y = body_y
    tiles = [("0.74", "F1 score, cross-validated on 173 hand-labelled pairs"),
             ("~10 s", "to compare all four marketplaces live"),
             ("4", "marketplaces searched live, in parallel"),
             ("+0.08", "F1 gained by model-code and size rules")]
    tile_gap = 0.5
    tw = (col_w - tile_gap) / 2
    lab_h = max(len(wrap(lbl, 20, "semibold", tw - 0.9)) for _, lbl in tiles) * line_h(20)
    th = 0.25 + line_h(56) + lab_h + 0.4
    for i, (value, label) in enumerate(tiles):
        tx = x + (i % 2) * (tw + tile_gap)
        ty = y + (i // 2) * (th + tile_gap)
        box(slide, tx, ty, tw, th, grad=(FOREST, "14532D"), grad_angle=315, radius=0.5,
            shade={"blur": 0.7, "dist": 0.2, "alpha": 0.2})
        text(slide, tx + 0.45, ty + 0.25, tw - 0.9, value, pt=56, weight="black", color=WHITE)
        text(slide, tx + 0.45, ty + 0.25 + line_h(56), tw - 0.9, label, pt=20, weight="semibold",
             color=ON_FOREST)
    y += 2 * th + tile_gap + 0.55
    for b in ("Ranks by true total, not sticker price", "No account needed; history stays on device",
              "One codebase for Android and web"):
        icon(slide, "checkmark-circle", "green", x, y + 0.03, 0.95)
        y += text(slide, x + 1.3, y, col_w - 1.3, b, pt=24, weight="semibold", color=INK) + 0.2
    # acknowledgement
    y += 0.4
    y += sub_title(slide, x, y, col_w, "heart-outline", "Acknowledgement") + 0.2
    y += text(slide, x, y, col_w, "Thank you to my supervisor, [Supervisor name], the FDSIT lecturers, and "
              "the 47 shoppers who answered the Pricee survey.", pt=24, color=INK) + 0.5
    # student's details
    s_top = y
    rows = [("person-outline", "Dwalton Voo Jia Leung", "bold"), ("ticket-outline", "Student ID: I22022853", "regular"),
            ("school-outline", "BSc (Hons) Computer Science", "regular"), ("mail-outline", "[Email]", "regular")]
    card_h = page_bottom - s_top
    box(slide, x, s_top, col_w, card_h, fill=FOREST, radius=0.6, shade={"blur": 0.8, "dist": 0.2, "alpha": 0.2})
    sy = s_top + 0.55
    text(slide, x + 0.7, sy, col_w - 1.4, "Student's Details", pt=28, weight="black", color=WHITE)
    sy += line_h(28) + 0.3
    step = (s_top + card_h - 0.45 - sy) / len(rows)
    student_ok = step >= line_h(24)
    for ic, value, wgt in rows:
        icon(slide, ic, "white", x + 0.7, sy + (step - 0.95) / 2, 0.95)
        text(slide, x + 2.0, sy, col_w - 2.6, value, pt=24, weight=wgt, color=ON_FOREST, h=step, anchor="m")
        sy += step

    # ---- footer: references
    fy = page_bottom
    box(slide, 0, fy, W, H - fy, fill=FOREST)
    refs = ("Davis, F.D. (1989) Perceived usefulness, perceived ease of use, and user acceptance of information "
            "technology. MIS Quarterly, 13(3), pp.319–340.   ·   Johnson, J., Douze, M. and Jégou, H. (2019) "
            "Billion-scale similarity search with GPUs. IEEE Transactions on Big Data, 7(3), pp.535–547.   ·   "
            "Radford, A. et al. (2021) Learning transferable visual models from natural language supervision. "
            "Proc. ICML 2021, pp.8748–8763.   ·   Reimers, N. and Gurevych, I. (2019) Sentence-BERT: sentence "
            "embeddings using Siamese BERT-networks. Proc. EMNLP-IJCNLP 2019, pp.3982–3992.")
    label_w = text_cm("References", 20, "black") + 0.8
    text(slide, margin, fy, label_w, "References", pt=20, weight="black", color="86EFAC", h=H - fy, anchor="m")
    text(slide, margin + label_w, fy, W - 2 * margin - label_w, refs, pt=18, color=ON_FOREST, h=H - fy,
         anchor="m")

    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    report = {"col1_spare": round(col1_gap, 2), "col2_end": round(col2_end, 2), "col3_end": round(col3_end, 2),
              "student_row_step": round(step, 2), "student_ok": student_ok, "page_bottom": page_bottom,
              "refs_lines": len(wrap(refs, 18, "regular", W - 2 * margin - label_w))}
    print(f"saved {out}\n{report}")


if __name__ == "__main__":
    template = Path(sys.argv[1]) if len(sys.argv) > 1 else TEMPLATE
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    build(template, out)
