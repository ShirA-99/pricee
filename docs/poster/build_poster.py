"""Build the Pricee A1 poster on the FDSIT template (refined emerald design, Plus Jakarta Sans).

The template's header (the faculty title placeholder and the INTI-IU logo picture) is kept exactly as it
is; everything else on the poster slide is replaced, and the instructions slide is removed.

    python docs/poster/build_poster.py [template.pptx] [out.pptx]

Needs python-pptx and Pillow, the fonts from install_fonts.ps1 (text is measured with the real font files,
so the layout is computed, not guessed; the build stops if anything would overflow) and the screenshots
and icons from make_assets.py.
"""

import struct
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
FONTS = ASSETS / "fonts"
LOGOS = HERE.parent.parent / "app" / "assets" / "platforms"
MARK = HERE.parent.parent / "app" / "assets" / "images" / "splash-icon.png"
FYP = HERE.parent.parent.parent
TEMPLATE = FYP / "FDSIT Poster Presentation Template.pptx"
OUT = FYP / "poster" / "Pricee_Poster_A1.pptx"
KEEP = ("Title 3", "Picture 21")  # the locked header: faculty title and INTI-IU logo

# Palette: the app's emerald storefront.
FOREST = "0B3B2E"
FOREST2 = "0F5132"
DEEP = "15803D"
EMERALD = "16A34A"
LIGHT = "86EFAC"
MINT = "ECFDF3"
MINT2 = "DCFCE7"
ON_FOREST = "E7F5EC"
ON_FOREST_MUTED = "A8C7B5"
INK = "0F1A14"
MUTED = "56665D"
PAGE = "F4F8F5"
HAIRLINE = "E1EBE4"
WHITE = "FFFFFF"
# Match-weight segments: validated categorical palette (dataviz validate_palette.js, all checks pass).
WEIGHT_COLOURS = ["16A34A", "0369A1", "B45309", "9333EA"]

FONT_FILES = {
    "regular": "PlusJakartaSans-Regular.ttf", "medium": "PlusJakartaSans-Medium.ttf",
    "semibold": "PlusJakartaSans-SemiBold.ttf", "bold": "PlusJakartaSans-Bold.ttf",
    "extrabold": "PlusJakartaSans-ExtraBold.ttf", "mono": "JetBrainsMono-Regular.ttf",
    "monobold": "JetBrainsMono-Bold.ttf",
}
BOLD_STYLE = {"bold", "monobold"}  # these are the Bold style of their family; the rest are families of their own
PT_CM = 2.54 / 72

W, H = 30267275 / 360000, 21396325 / 360000  # the template's A1 landscape slide, cm (84.08 × 59.43)


# ---------------------------------------------------------------- fonts and measuring


def _family_name(path: Path) -> str:
    """The font's Windows family name (name ID 1), which is what PowerPoint lists and stores."""
    data = path.read_bytes()
    for i in range(struct.unpack(">H", data[4:6])[0]):
        tag, _, offset, _ = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        if tag == b"name":
            break
    _, count, strings = struct.unpack(">HHH", data[offset:offset + 6])
    for i in range(count):
        pid, _, lang, nid, length, start = struct.unpack(">HHHHHH", data[offset + 6 + 12 * i:offset + 18 + 12 * i])
        if pid == 3 and lang == 0x409 and nid == 1:
            return data[offset + strings + start:offset + strings + start + length].decode("utf-16-be")
    raise ValueError(f"no family name in {path.name}")


FONT_NAMES = {weight: _family_name(FONTS / file) for weight, file in FONT_FILES.items()}
_fonts: dict = {}


def font(weight: str) -> ImageFont.FreeTypeFont:
    if weight not in _fonts:
        _fonts[weight] = ImageFont.truetype(str(FONTS / FONT_FILES[weight]), 200)
    return _fonts[weight]


def text_cm(text: str, pt: float, weight: str = "regular", spacing: float = 0.0) -> float:
    return font(weight).getlength(text) / 200 * pt * PT_CM + spacing * PT_CM * max(len(text) - 1, 0)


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


def line_h(pt: float, line: float = 1.25) -> float:
    return pt * line * PT_CM


_USED: dict[str, set[str]] = {}


def check_glyphs() -> None:
    """Every character used must exist in its font (a missing one would print as a box)."""
    missing = []
    for weight, chars in _USED.items():
        f = font(weight)
        blank = f.getmask("").getbbox()
        for ch in sorted(chars):
            if ch.strip() and f.getmask(ch).getbbox() == blank and ch != "":
                missing.append(f"{ch!r} in {FONT_NAMES[weight]}")
    if missing:
        raise SystemExit("Characters missing from the fonts: " + ", ".join(missing))


def rgb(hex_: str) -> RGBColor:
    return RGBColor.from_string(hex_)


# ---------------------------------------------------------------- shapes


def _alpha(fill_parent, alpha: float) -> None:
    clr = fill_parent.find(qn("a:solidFill")).find(qn("a:srgbClr"))
    etree.SubElement(clr, qn("a:alpha")).set("val", str(int(alpha * 100000)))


def shadow(shape, blur: float = 1.0, dist: float = 0.2, alpha: float = 0.07) -> None:
    sp_pr = shape._element.spPr
    eff = etree.SubElement(sp_pr, qn("a:effectLst"))
    sh = etree.SubElement(eff, qn("a:outerShdw"), blurRad=str(Cm(blur)), dist=str(Cm(dist)), dir="5400000",
                          algn="t", rotWithShape="0")
    clr = etree.SubElement(sh, qn("a:srgbClr"), val="0B3B2E")
    etree.SubElement(clr, qn("a:alpha")).set("val", str(int(alpha * 100000)))


def box(slide, x, y, w, h, fill=None, radius=0.0, line=None, line_w=0.03, alpha=None,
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


def glow(slide, cx, cy, w, h, colour, alpha):
    """A soft radial light: an oval whose path gradient fades from `alpha` at the centre to clear."""
    shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Cm(cx - w / 2), Cm(cy - h / 2), Cm(w), Cm(h))
    shp.line.fill.background()
    sp_pr = shp._element.spPr
    for tag in ("a:solidFill", "a:gradFill", "a:noFill"):
        for el in sp_pr.findall(qn(tag)):
            sp_pr.remove(el)
    grad = etree.Element(qn("a:gradFill"), rotWithShape="1")
    stops = etree.SubElement(grad, qn("a:gsLst"))
    for pos, a in ((0, alpha), (45000, alpha * 0.45), (100000, 0.0)):
        gs = etree.SubElement(stops, qn("a:gs"), pos=str(pos))
        clr = etree.SubElement(gs, qn("a:srgbClr"), val=colour)
        etree.SubElement(clr, qn("a:alpha"), val=str(int(a * 100000)))
    path = etree.SubElement(grad, qn("a:path"), path="circle")
    etree.SubElement(path, qn("a:fillToRect"), l="50000", t="50000", r="50000", b="50000")
    sp_pr.find(qn("a:prstGeom")).addnext(grad)
    shp.text_frame.text = ""
    return shp


def card(slide, x, y, w, h, fill=WHITE, radius=0.55):
    """The poster's one card style: white, rounded, hairline border, one soft shadow."""
    return box(slide, x, y, w, h, fill=fill, radius=radius, line=HAIRLINE if fill == WHITE else None,
               shade={"blur": 1.1, "dist": 0.22, "alpha": 0.07})


def text(slide, x, y, w, content, pt=24, weight="regular", color=INK, align="l", h=None, anchor="t",
         space_after=0.0, spacing=None, line=1.25):
    """Write text; content is a string, or a list of paragraphs, each a string or a list of runs
    (text, {pt, weight, color}). Returns the height used in cm (from measured wrapping)."""
    paras = content if isinstance(content, list) else [content]
    used = 0.0
    for para in paras:
        runs = para if isinstance(para, list) else [(para, {})]
        size = max(r[1].get("pt", pt) for r in runs)
        joined = "".join(r[0] for r in runs)
        lines = wrap(joined, size, runs[0][1].get("weight", weight), w)
        used += len(lines) * line_h(size, line)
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
        p.line_spacing = Pt(size * line)
        if space_after and i < len(paras) - 1:
            p.space_after = Cm(space_after)
        for chunk, style in runs:
            r = p.add_run()
            r.text = chunk
            wgt = style.get("weight", weight)
            _USED.setdefault(wgt, set()).update(chunk)
            r.font.name = FONT_NAMES[wgt]
            r.font.bold = wgt in BOLD_STYLE
            r.font.size = Pt(style.get("pt", pt))
            r.font.color.rgb = rgb(style.get("color", color))
            if spacing:
                r.font._element.set("spc", str(int(spacing * 100)))
    return used


def icon(slide, name, colour, x, y, size):
    return slide.shapes.add_picture(str(ICONS / f"{name}--{colour}.png"), Cm(x), Cm(y), Cm(size), Cm(size))


def icon_tile(slide, x, y, size, name, fill=MINT2, colour="forest"):
    box(slide, x, y, size, size, fill=fill, radius=size * 0.28)
    inner = size * 0.6
    icon(slide, name, colour, x + (size - inner) / 2, y + (size - inner) / 2, inner)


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


def region_ratio(region) -> float:
    return (region[3] - region[1]) / (region[2] - region[0])


# ---------------------------------------------------------------- devices


def browser_card(slide, x, y, w, image, region, label):
    bar = 0.95
    inner_w = w - 0.3
    img_h = inner_w * region_ratio(region)
    h = bar + img_h + 0.15
    box(slide, x, y, w, h, fill="EEF2EF", radius=0.45, shade={"blur": 1.6, "dist": 0.5, "alpha": 0.35})
    for i, c in enumerate(("F87171", "FBBF24", "34D399")):
        box(slide, x + 0.45 + i * 0.5, y + bar / 2 - 0.17, 0.34, 0.34, fill=c, shape=MSO_SHAPE.OVAL)
    text(slide, x + 2.2, y, w - 2.6, label, pt=18, weight="semibold", color=MUTED, h=bar, anchor="m")
    picture(slide, image, x + 0.15, y + bar, inner_w, img_h, region)
    return h


def laptop(slide, x, y, screen_w, image, region):
    screen_h = screen_w * region_ratio(region)
    pad, chin = 0.65, 0.45
    bez_w, bez_h = screen_w + 2 * pad, screen_h + pad + chin
    box(slide, x, y, bez_w, bez_h, fill="111827", radius=0.7, shade={"blur": 2.0, "dist": 0.7, "alpha": 0.45})
    box(slide, x + bez_w / 2 - 0.12, y + pad / 2 - 0.12, 0.24, 0.24, fill="374151", shape=MSO_SHAPE.OVAL)
    picture(slide, image, x + pad, y + pad, screen_w, screen_h, region)
    base_y = y + bez_h
    box(slide, x - 1.2, base_y, bez_w + 2.4, 0.9, grad=("E5E7EB", "9CA3AF"), grad_angle=90, radius=0.45,
        shade={"blur": 1.2, "dist": 0.35, "alpha": 0.35})
    box(slide, x + bez_w / 2 - 2.6, base_y, 5.2, 0.32, fill="9CA3AF", radius=0.16)
    return bez_w, bez_h + 0.9


def phone(slide, x, y, w, image, region):
    pad = 0.32
    screen_w = w - 2 * pad
    screen_h = screen_w * region_ratio(region)
    h = screen_h + 2 * pad
    box(slide, x, y, w, h, fill="111827", radius=1.15, shade={"blur": 2.0, "dist": 0.7, "alpha": 0.5})
    picture(slide, image, x + pad, y + pad, screen_w, screen_h, region, radius_pct=9)
    box(slide, x + w / 2 - 1.0, y + pad + 0.22, 2.0, 0.42, fill="111827", radius=0.21)  # camera notch
    return h


# ---------------------------------------------------------------- building blocks


def section_header(slide, x, y, number, label, title) -> float:
    text(slide, x, y, 18, f"{number}  ·  {label.upper()}", pt=18, weight="bold", color=EMERALD, spacing=3)
    text(slide, x, y + 0.8, 19, title, pt=40, weight="extrabold", color=FOREST, line=1.1)
    box(slide, x, y + 2.75, 2.6, 0.16, fill=EMERALD, radius=0.08)
    return 3.15


def card_title(slide, x, y, w, icon_name, title, pt=26, colour=FOREST, icon_colour="green") -> float:
    size = 1.15
    icon(slide, icon_name, icon_colour, x, y + (line_h(pt) - size) / 2, size)
    return text(slide, x + size + 0.45, y, w - size - 0.45, title, pt=pt, weight="bold", color=colour)


# ---------------------------------------------------------------- content

PROBLEMS = [
    ("git-compare-outline", "Same product, different names",
     "“TWS Earbuds Pro X” on Shopee is “Wireless Earphone 5.3” on Taobao."),
    ("receipt-outline", "Hidden landed cost",
     "Shipping, 8% SST, vouchers and yuan prices change what you really pay."),
    ("globe-outline", "No tool covers Malaysia",
     "Google Shopping and cashback sites skip Shopee, Lazada and China."),
]
SURVEY = [(95.7, "compare prices across platforms"), (70.2, "later found it cheaper elsewhere"),
          (48.9, "check every app by hand"), (87.2, "look beyond the item price")]
OBJECTIVES = [
    ("link-outline", "Read a Shopee, Lazada or TikTok Shop link and search five marketplaces."),
    ("sparkles-outline", "Match the same product with AI: photo, title, specs and brand."),
    ("receipt-outline", "Work out the true landed cost in ringgit, every fee included."),
    ("camera-outline", "Search by photo, Google Lens-style, with Cloud Vision and CLIP."),
    ("analytics-outline", "Measure matching accuracy (precision, recall, F1) on labelled pairs."),
]
RECEIPT = [("Item price (MYR)", "RM368.12", INK), ("Discount", "−RM19.56", DEEP),
           ("After discount", "RM348.56", INK), ("SST (8%)", "RM27.88", INK), ("Shipping to MY", "RM45.00", INK)]
STEPS = [
    ("search-outline", "Search by name, link or photo", "Type it, paste a link or snap a photo"),
    ("layers-outline", "Five marketplaces at once", "Live and in parallel, cached for an hour"),
    ("sparkles-outline", "AI finds the same product", "Strong, possible and low matches"),
    ("receipt-outline", "Counts the true total", "Shipping, SST, vouchers and currency"),
    ("cart-outline", "Buy in the marketplace app", "One tap opens the listing"),
]
FEATURES = [
    ("chatbubbles-outline", "AI buying advice & reviews"), ("basket-outline", "Basket of several products"),
    ("warning-outline", "\"Too cheap\" warning"), ("language-outline", "English, Malay, Chinese"),
    ("share-social-outline", "Share to Pricee (Android)"), ("git-compare-outline", "Compare & price watch"),
]
WEIGHTS = [("Photo", 40), ("Title", 30), ("Specs", 20), ("Brand", 10)]
STATS = [("0.74", "analytics-outline", "F1 score, cross-validated on 173 hand-labelled pairs"),
         ("~10 s", "speedometer-outline", "to compare all five marketplaces live"),
         ("5", "storefront-outline", "marketplaces searched live, in parallel"),
         ("+0.08", "trending-up-outline", "F1 gained by model-code and size rules")]
STRENGTHS = ["Ranks by true total, not sticker price", "No account needed; history stays on device",
             "One codebase for Android and web"]
# The student's own details and acknowledgement (as edited by hand in the poster).
SUPERVISOR = "Ms Noor Zuhaili Md Yasin"
STUDENT = [("person-outline", "Dwalton Voo Jia Leung", "bold"), ("ticket-outline", "Student ID: I22022853", "regular"),
           ("school-outline", "BCSI", "regular"), ("mail-outline", "I22022853@student.newinti.edu.my", "regular")]
REFERENCES = (
    "Davis, F.D. (1989) Perceived usefulness, perceived ease of use, and user acceptance of information technology. "
    "MIS Quarterly, 13(3), pp.319–340.   ·   Johnson, J., Douze, M. and Jégou, H. (2019) Billion-scale similarity "
    "search with GPUs. IEEE Transactions on Big Data, 7(3), pp.535–547.   ·   Radford, A. et al. (2021) Learning "
    "transferable visual models from natural language supervision. Proc. ICML 2021, pp.8748–8763.   ·   Reimers, N. "
    "and Gurevych, I. (2019) Sentence-BERT: sentence embeddings using Siamese BERT-networks. Proc. EMNLP-IJCNLP 2019, "
    "pp.3982–3992.")


# ---------------------------------------------------------------- the poster


def build(template: Path, out: Path) -> None:
    prs = Presentation(str(template))
    sld_ids = prs.slides._sldIdLst
    first = list(sld_ids)[0]  # the instructions slide
    prs.part.drop_rel(first.get(qn("r:id")))
    sld_ids.remove(first)
    slide = prs.slides[0]
    for shp in list(slide.shapes):
        if shp.name not in KEEP:
            shp._element.getparent().remove(shp._element)

    band_top, band_bottom, page_bottom = 9.0, 24.8, 56.7
    col_bottom = page_bottom - 0.5  # every column ends on this line
    overflow: list[str] = []

    def fits(name: str, bottom: float, limit: float) -> None:
        if bottom > limit + 0.01:
            overflow.append(f"{name} ends at {bottom:.2f} cm, past {limit:.2f}")

    # ---- page and hero band
    box(slide, 0, band_top, W, page_bottom - band_top, fill=PAGE)
    box(slide, 0, band_top, W, band_bottom - band_top, grad=(FOREST, FOREST2), grad_angle=0)
    glow(slide, 20.0, 17.6, 40.0, 15.2, "22C55E", 0.30)
    glow(slide, 66.0, 16.5, 34.0, 15.2, LIGHT, 0.20)
    box(slide, 0, band_bottom - 0.12, W, 0.12, fill=EMERALD)  # a crisp edge under the hero

    # ---- hero, left: the project
    hx, hw = 2.4, 33.5
    tile = 3.7
    # the app's mark (speed tag on a white tile), rendered by app/scripts/make_icons.py
    box(slide, hx, 10.55, tile, tile, fill=WHITE, radius=tile * 116 / 512,
        shade={"blur": 1.0, "dist": 0.3, "alpha": 0.35})
    slide.shapes.add_picture(str(MARK), Cm(hx), Cm(10.55), Cm(tile), Cm(tile))
    text(slide, hx + tile + 0.8, 9.7, 28, "Pricee", pt=150, weight="extrabold", color=WHITE, h=5.7, anchor="m",
         line=1.0, spacing=-2)
    y = 15.75
    y += text(slide, hx, y, hw, "AI Cross-Platform Product Matching and Price Comparison System for Malaysian "
              "E-Commerce", pt=32, weight="bold", color=WHITE, line=1.15) + 0.3
    y += text(slide, hx, y, hw, "Find the same product. Pay the lowest true total.", pt=26, weight="medium",
              color=LIGHT) + 0.45
    # how you search: name, link or photo
    cx = hx
    text(slide, cx, y, 6, "Search by", pt=19, weight="semibold", color=ON_FOREST_MUTED, h=1.05, anchor="m")
    cx += text_cm("Search by", 19, "semibold") + 0.45
    for ic, label in (("search-outline", "name"), ("link-outline", "link"), ("camera-outline", "photo")):
        cw = 0.7 + 0.5 + text_cm(label, 19, "semibold") + 0.55
        box(slide, cx, y, cw, 1.05, fill=WHITE, alpha=0.14, radius=0.525, line="FFFFFF", line_w=0.02)
        icon(slide, ic, "white", cx + 0.34, y + 0.225, 0.6)
        text(slide, cx + 1.05, y, cw - 1.05, label, pt=19, weight="semibold", color=WHITE, h=1.05, anchor="m")
        cx += cw + 0.3
    y += 1.05 + 0.45
    pill_w, pill_h, gap = 6.3, 1.6, 0.5
    for i, p in enumerate(("shopee", "lazada", "tiktok", "taobao", "aliexpress")):
        px = hx + i * (pill_w + gap)
        box(slide, px, y, pill_w, pill_h, fill=WHITE, radius=pill_h / 2, shade={"blur": 0.6, "dist": 0.15,
                                                                                 "alpha": 0.25})
        if p == "tiktok":  # a square icon, so the name goes beside it (as in the app)
            fit_logo(slide, p, px + 1.25, y + pill_h / 2, 0.9, 0.9)
            text(slide, px + 1.85, y, pill_w - 2.1, "TikTok Shop", pt=20, weight="bold", color=INK, h=pill_h,
                 anchor="m")
        else:
            fit_logo(slide, p, px + pill_w / 2, y + pill_h / 2, pill_w - 1.6, pill_h - 0.7)
    y += pill_h + 0.35
    y += text(slide, hx, y, hw, [[("Built with  ", {"weight": "semibold", "color": LIGHT}),
                                  ("FastAPI · Playwright · CLIP · MiniLM · FAISS · Cloud Vision · Qwen2.5 · Expo",
                                   {"weight": "regular", "color": ON_FOREST})]], pt=18)
    fits("hero text", y, band_bottom - 0.25)

    # ---- hero, right: system screenshots (light mode), web and Android
    rx = 37.4
    text(slide, rx, 9.65, 18, "SYSTEM SCREENSHOTS  ·  WEB & ANDROID", pt=18, weight="bold", color=LIGHT, spacing=2)
    photo_region = (0, 0, 1500, 582)
    card_h = browser_card(slide, rx, 10.75, 13.0, SCREENS / "photo.png", photo_region, "Search by photo")
    cy = 10.75 + card_h + 0.6
    for ic, label in (("scan-outline", "Identified by Google"), ("shield-checkmark-outline", "Trust badges & filters"),
                      ("analytics-outline", "Why this match"), ("git-compare-outline", "Compare & price watch")):
        cw = 1.1 + text_cm(label, 19, "semibold") + 0.6
        box(slide, rx, cy, cw, 1.1, fill=WHITE, radius=0.55, shade={"blur": 0.6, "dist": 0.15, "alpha": 0.25})
        icon(slide, ic, "green", rx + 0.35, cy + 0.27, 0.56)
        text(slide, rx + 1.1, cy, cw - 1.1, label, pt=19, weight="semibold", color=FOREST, h=1.1, anchor="m")
        cy += 1.1 + 0.4
    fits("hero callouts", cy - 0.4, band_bottom - 0.2)
    lap_x, screen_w = 57.2, 22.8
    results_region = (0, 0, 2880, 1660)
    laptop(slide, lap_x, 10.0, screen_w, SCREENS / "results.png", results_region)
    phone_h = phone(slide, 51.0, 10.9, 7.2, SCREENS / "phone.png", (0, 0, 1170, 2330))
    fits("phone", 10.9 + phone_h, 25.6)

    # ---- four columns
    margin, gutter = 1.6, 1.2
    col_w = (W - 2 * margin - 3 * gutter) / 4
    cols = [margin + i * (col_w + gutter) for i in range(4)]
    top = 26.3
    pad = 0.8

    # 01 Problem statement
    x = cols[0]
    y = top + section_header(slide, x, top, "01", "Problem", "Problem Statement") + 0.25
    inner = col_w - 2 * pad - 2.6
    rows = [(len(wrap(h_, 25, "bold", inner)) * line_h(25), len(wrap(b_, 23, "regular", inner)) * line_h(23))
            for _, h_, b_ in PROBLEMS]
    row_gap = 0.55
    card_h = 2 * pad + sum(max(hh + bh, 2.1) for hh, bh in rows) + row_gap * (len(rows) - 1)
    card(slide, x, y, col_w, card_h)
    ry = y + pad
    for i, ((ic, head, body), (hh, bh)) in enumerate(zip(PROBLEMS, rows)):
        icon_tile(slide, x + pad, ry, 2.1, ic)
        text(slide, x + pad + 2.6, ry, inner, head, pt=25, weight="bold", color=FOREST)
        text(slide, x + pad + 2.6, ry + hh, inner, body, pt=23, color=MUTED)
        ry += max(hh + bh, 2.1)
        if i < len(rows) - 1:
            box(slide, x + pad + 2.6, ry + row_gap / 2, inner, 0.03, fill=HAIRLINE)
            ry += row_gap
    y += card_h + 0.6
    # survey: four proportion bars (one hue: the value is the part, the mint track the whole)
    survey_top = y
    value_w = 5.2
    label_w = col_w - 2 * pad - value_w
    label_hs = [len(wrap(label, 20, "medium", label_w)) * line_h(20) for _, label in SURVEY]
    natural = pad + line_h(26) + 0.5 + sum(lh + 1.01 for lh in label_hs) + line_h(18) + pad
    spare = (col_bottom - survey_top - natural) / len(SURVEY)
    fits("column 1", survey_top + natural, col_bottom)
    card(slide, x, survey_top, col_w, col_bottom - survey_top)
    sy = y + pad
    sy += card_title(slide, x + pad, sy, col_w - 2 * pad, "people-outline", "What 47 shoppers told us") + 0.5
    for (value, label), lh in zip(SURVEY, label_hs):
        sy += spare / 2
        text(slide, x + pad, sy - 0.1, value_w, f"{value:.1f}%", pt=38, weight="extrabold", color=DEEP, line=1.0)
        text(slide, x + pad + value_w, sy, label_w, label, pt=20, weight="medium", color=INK)
        bar_y = sy + lh + 0.15
        box(slide, x + pad + value_w, bar_y, label_w, 0.36, fill=MINT2, radius=0.18)
        box(slide, x + pad + value_w, bar_y, label_w * value / 100, 0.36, fill=EMERALD, radius=0.18)
        sy = bar_y + 0.36 + 0.5 + spare / 2
    text(slide, x + pad, sy, col_w - 2 * pad, "Source: Pricee user survey, 2026 (n = 47)", pt=18, color=MUTED)

    # 02 Project objectives
    x = cols[1]
    y = top + section_header(slide, x, top, "02", "Objectives", "Project Objectives") + 0.25
    inner = col_w - 2 * pad - 2.4
    heights = [max(len(wrap(t, 23, "regular", inner)) * line_h(23), 1.85) for _, t in OBJECTIVES]
    gap_o = 0.5
    card_h = 2 * pad + sum(heights) + gap_o * (len(heights) - 1)
    card(slide, x, y, col_w, card_h)
    oy = y + pad
    for (ic, obj), hgt in zip(OBJECTIVES, heights):
        icon_tile(slide, x + pad, oy, 1.85, ic)
        text(slide, x + pad + 2.4, oy + (hgt - len(wrap(obj, 23, "regular", inner)) * line_h(23)) / 2, inner, obj,
             pt=23, color=INK)
        oy += hgt + gap_o
    y += card_h + 0.6
    # the true-total receipt (figures in JetBrains Mono)
    r_top = y
    r_bottom = col_bottom - 0.43  # the torn edge's teeth end on col_bottom
    rx_, rw = x + pad + 0.2, col_w - 2 * pad - 0.4
    box(slide, x, r_top, col_w, r_bottom - r_top, fill=WHITE, radius=0.3)
    teeth = int(col_w / 0.7)
    for i in range(teeth):  # torn-off edge
        tooth = box(slide, x + i * col_w / teeth, r_bottom - 0.02, col_w / teeth, 0.45, fill=WHITE,
                    shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
        tooth.rotation = 180
    ry = r_top + pad
    ry += card_title(slide, rx_, ry, rw, "receipt-outline", "Worked example: the true total", pt=24) + 0.45
    for label, value, colour in RECEIPT:
        text(slide, rx_, ry, rw * 0.62, label, pt=22, color=MUTED)
        text(slide, rx_ + rw * 0.4, ry, rw * 0.6, value, pt=22, weight="mono", color=colour, align="r")
        ry += line_h(22) + 0.22
    ry += 0.1
    for i in range(int(rw / 0.45)):  # dashed rule
        box(slide, rx_ + i * 0.45, ry, 0.25, 0.05, fill="9CA3AF")
    ry += 0.4
    text(slide, rx_, ry, rw * 0.5, "True total", pt=28, weight="extrabold", color=FOREST, h=line_h(36, 1.1),
         anchor="m")
    text(slide, rx_ + rw * 0.3, ry, rw * 0.7, "RM421.44", pt=36, weight="monobold", color=EMERALD, align="r",
         line=1.1)
    ry += line_h(36, 1.1) + 0.2
    ry += text(slide, rx_, ry, rw, "Foreign prices are converted at a live exchange rate.", pt=18, color=MUTED)
    fits("column 2 receipt", ry + 0.3, r_bottom)

    # 03 System features
    x = cols[2]
    y = top + section_header(slide, x, top, "03", "Features", "System Features") + 0.25
    disc = 1.9
    step_tops = []
    for ic, head, body in STEPS:
        step_tops.append(y)
        hh = text(slide, x + disc + 0.55, y, col_w - disc - 0.55, head, pt=24, weight="bold", color=FOREST)
        bh = text(slide, x + disc + 0.55, y + hh, col_w - disc - 0.55, body, pt=20, color=MUTED)
        y += max(hh + bh, disc) + 0.25
    box(slide, x + disc / 2 - 0.05, step_tops[0] + disc / 2, 0.1, step_tops[-1] - step_tops[0], fill=LIGHT)
    for (ic, _, _), sy_ in zip(STEPS, step_tops):
        box(slide, x, sy_, disc, disc, fill=EMERALD, shape=MSO_SHAPE.OVAL, shade={"blur": 0.5, "dist": 0.12,
                                                                                   "alpha": 0.2})
        icon(slide, ic, "white", x + 0.43, sy_ + 0.43, disc - 0.86)
    y += 0.15
    text(slide, x, y, col_w, "ALSO IN PRICEE", pt=18, weight="bold", color=EMERALD, spacing=3)
    y += line_h(18) + 0.25
    tile_gap = 0.45
    tw = (col_w - tile_gap) / 2
    th = 2.0
    for i, (ic, label) in enumerate(FEATURES):
        tx, ty = x + (i % 2) * (tw + tile_gap), y + (i // 2) * (th + tile_gap)
        card(slide, tx, ty, tw, th, radius=0.45)
        icon_tile(slide, tx + 0.45, ty + (th - 1.45) / 2, 1.45, ic)
        text(slide, tx + 2.2, ty, tw - 2.55, label, pt=20, weight="semibold", color=FOREST, h=th, anchor="m",
             line=1.15)
    y += 3 * th + 2 * tile_gap + 0.6
    # how the AI decides: a tall segmented bar (one whole, four parts), legend names the parts
    ai_inner = col_w - 2 * pad
    gap_s, bar_h = 0.08, 1.25
    usable = ai_inner - gap_s * (len(WEIGHTS) - 1)
    labelled = [usable * share / 100 - 0.3 >= text_cm(f"{share}%", 21, "bold") + 0.1 for _, share in WEIGHTS]
    legend = [n if ok else f"{n} {s}%" for (n, s), ok in zip(WEIGHTS, labelled)]
    ai_h = pad + line_h(24) + 0.35 + bar_h + 0.35 + line_h(20) + 0.25 + line_h(19) + pad
    card(slide, x, y, col_w, ai_h)
    ay = y + pad
    ay += card_title(slide, x + pad, ay, ai_inner, "sparkles-outline", "How the AI decides it's a match", pt=24) + 0.35
    bx = x + pad
    for (name, share), colour, ok in zip(WEIGHTS, WEIGHT_COLOURS, labelled):
        seg = usable * share / 100
        box(slide, bx, ay, seg, bar_h, fill=colour, radius=0.15)
        if ok:
            text(slide, bx + 0.3, ay, seg - 0.3, f"{share}%", pt=21, weight="bold", color=WHITE, h=bar_h, anchor="m")
        bx += seg + gap_s
    ay += bar_h + 0.35
    lx = x + pad
    for name, colour in zip(legend, WEIGHT_COLOURS):
        box(slide, lx, ay + 0.2, 0.45, 0.45, fill=colour, radius=0.1)
        text(slide, lx + 0.65, ay, 6, name, pt=20, weight="medium", color=INK)
        lx += 0.65 + text_cm(name, 20, "medium") + 0.7
    fits("AI legend", lx - 0.7, x + col_w - pad)
    ay += line_h(20) + 0.25
    text(slide, x + pad, ay, ai_inner, "Plus model-code and size rules.", pt=19, color=MUTED)
    fits("column 3", y + ai_h, col_bottom)

    # 04 System strength
    x = cols[3]
    y = top + section_header(slide, x, top, "04", "Strength", "System Strength") + 0.25
    tile_gap = 0.5
    tw = (col_w - tile_gap) / 2
    lab_h = max(len(wrap(lbl, 19, "medium", tw - 0.9)) for _, _, lbl in STATS) * line_h(19)
    th = 0.45 + line_h(52, 1.0) + 0.2 + lab_h + 0.45
    for i, (value, ic, label) in enumerate(STATS):
        tx, ty = x + (i % 2) * (tw + tile_gap), y + (i // 2) * (th + tile_gap)
        box(slide, tx, ty, tw, th, grad=(FOREST, FOREST2), grad_angle=315, radius=0.55,
            shade={"blur": 1.0, "dist": 0.25, "alpha": 0.18})
        icon(slide, ic, "white", tx + tw - 1.45, ty + 0.5, 0.95)
        text(slide, tx + 0.45, ty + 0.45, tw - 1.9, value, pt=52, weight="extrabold", color=WHITE, line=1.0)
        text(slide, tx + 0.45, ty + 0.45 + line_h(52, 1.0) + 0.2, tw - 0.9, label, pt=19, weight="medium",
             color=ON_FOREST)
    y += 2 * th + tile_gap + 0.55
    for strength in STRENGTHS:
        icon(slide, "checkmark-circle", "green", x, y + 0.08, 0.9)
        y += text(slide, x + 1.25, y, col_w - 1.25, strength, pt=22, weight="semibold", color=INK) + 0.22
    y += 0.4
    y += card_title(slide, x, y, col_w, "heart-outline", "Acknowledgement") + 0.2
    y += text(slide, x, y, col_w, f"Thank you to my supervisor, {SUPERVISOR}, the FDSIT lecturers, and the 47 "
              "shoppers who answered the Pricee survey.", pt=22, color=INK) + 0.55
    row_h = 1.05
    s_h = pad + line_h(26) + 0.35 + len(STUDENT) * row_h + pad
    fits("column 4", y + s_h, col_bottom)
    s_top = col_bottom - s_h
    box(slide, x, s_top, col_w, s_h, grad=(FOREST, FOREST2), grad_angle=315, radius=0.55,
        shade={"blur": 1.0, "dist": 0.25, "alpha": 0.18})
    sy = s_top + pad
    text(slide, x + pad, sy, col_w - 2 * pad, "Student's Details", pt=26, weight="extrabold", color=WHITE)
    sy += line_h(26) + 0.35
    for ic, value, wgt in STUDENT:
        icon(slide, ic, "white", x + pad, sy + (row_h - 0.85) / 2, 0.85)
        text(slide, x + pad + 1.3, sy, col_w - 2 * pad - 1.3, value, pt=22, weight=wgt, color=ON_FOREST, h=row_h,
             anchor="m")
        sy += row_h
    
    # ---- footer: references
    box(slide, 0, page_bottom, W, H - page_bottom, fill=FOREST)
    label_w = text_cm("References", 20, "extrabold") + 0.8
    text(slide, margin, page_bottom, label_w, "References", pt=20, weight="extrabold", color=LIGHT, h=H - page_bottom,
         anchor="m")
    text(slide, margin + label_w, page_bottom, W - 2 * margin - label_w, REFERENCES, pt=18, color=ON_FOREST,
         h=H - page_bottom, anchor="m", line=1.15)
    refs_h = len(wrap(REFERENCES, 18, "regular", W - 2 * margin - label_w)) * line_h(18, 1.15)
    fits("references", page_bottom + refs_h + 0.2, H)

    if overflow:
        raise SystemExit("Layout overflow:\n  " + "\n  ".join(overflow))
    check_glyphs()
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    print(f"saved {out}")
    print("fonts:", ", ".join(sorted(set(FONT_NAMES.values()))))


if __name__ == "__main__":
    template = Path(sys.argv[1]) if len(sys.argv) > 1 else TEMPLATE
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    build(template, out)
