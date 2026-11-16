"""Check the built poster against the FDSIT template rules.

    python docs/poster/verify_poster.py [poster.pptx] [template.pptx]
"""

import re
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.util import Emu

HERE = Path(__file__).parent
FYP = HERE.parent.parent.parent
POSTER = FYP / "poster" / "Pricee_Poster_A1.pptx"
TEMPLATE = FYP / "FDSIT Poster Presentation Template.pptx"
HEADER = ("Title 3", "Picture 21")
SECTIONS = ["AI Cross-Platform Product Matching", "Problem Statement", "Project Objectives", "System Features",
            "System Strength", "SYSTEM SCREENSHOTS", "Acknowledgement", "Student's Details"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
CAPTION_MIN, BODY_MIN = 18, 24
SMALL_OK = ("Source:", "Search by photo", "Home", "References", "FINAL YEAR", "SYSTEM SCREENSHOTS")


def header_xml(prs):
    slide = prs.slides[-1]
    return {s.name: etree.tostring(s._element) for s in slide.shapes if s.name in HEADER}


def main() -> None:
    poster = Path(sys.argv[1]) if len(sys.argv) > 1 else POSTER
    template = Path(sys.argv[2]) if len(sys.argv) > 2 else TEMPLATE
    prs, tpl = Presentation(str(poster)), Presentation(str(template))
    problems = []

    if len(prs.slides) != 1:
        problems.append(f"expected 1 slide, found {len(prs.slides)}")
    if (prs.slide_width, prs.slide_height) != (tpl.slide_width, tpl.slide_height):
        problems.append("slide size changed")
    got, want = header_xml(prs), header_xml(tpl)
    for name in HEADER:
        if got.get(name) != want.get(name):
            problems.append(f"header shape {name!r} differs from the template")

    slide = prs.slides[0]
    all_text, small = [], []
    sw, sh = prs.slide_width, prs.slide_height
    for shp in slide.shapes:
        if shp.left < 0 or shp.top < 0 or shp.left + shp.width > sw + Emu(5) or shp.top + shp.height > sh + Emu(5):
            if shp.rotation == 0:
                problems.append(f"{shp.name} extends outside the slide")
        if not shp.has_text_frame or shp.name in HEADER:
            continue
        for p in shp.text_frame.paragraphs:
            line = "".join(r.text for r in p.runs)
            if not line.strip():
                continue
            all_text.append(line)
            sizes = [r.font.size.pt for r in p.runs if r.font.size]
            if sizes and min(sizes) < CAPTION_MIN:
                problems.append(f"text below {CAPTION_MIN} pt: {line[:40]!r}")
            elif sizes and min(sizes) < BODY_MIN:
                small.append(f"{min(sizes):.0f} pt  {line[:60]}")
    joined = "\n".join(all_text)
    for heading in SECTIONS:
        if heading not in joined:
            problems.append(f"missing section: {heading}")
    if EMOJI.search(joined):
        problems.append("emoji found in slide text")

    print(f"{len(all_text)} text paragraphs; {len(small)} captions between {CAPTION_MIN} and {BODY_MIN} pt:")
    for s in small:
        print("   ", s)
    print("PASS" if not problems else "FAIL:\n  " + "\n  ".join(problems))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
