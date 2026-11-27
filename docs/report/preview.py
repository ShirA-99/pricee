"""Render report PDF pages to PNG for review.  Usage: preview.py OUTDIR [page ...]  (1-based; 'find:TEXT' allowed)"""

import sys
from pathlib import Path

import pymupdf

PDF = Path(__file__).parents[3] / "report" / "Pricee_Final_Report.pdf"


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(PDF)
    pages: list[int] = []
    for arg in sys.argv[2:]:
        if arg.startswith("find:"):
            needle = arg[5:]
            pages += [i + 1 for i, p in enumerate(doc) if needle in p.get_text()][:1]
        else:
            pages.append(int(arg))
    for n in pages:
        pix = doc[n - 1].get_pixmap(dpi=70)
        path = out / f"p{n:03d}.png"
        pix.save(path)
        print(path)
    print("pages:", doc.page_count)


if __name__ == "__main__":
    main()
