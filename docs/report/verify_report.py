"""Checks on the built report (docx + PDF): captions, cross-references, citations, header/footer, fonts, markers.

    .venv\\Scripts\\python.exe verify_report.py      (exit code 1 if any check fails)
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

import docx
import pymupdf
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

OUT = Path(__file__).parents[3] / "report"
DOCX, PDF = OUT / "Pricee_Final_Report.docx", OUT / "Pricee_Final_Report.pdf"
KINDS = ("Figure", "Diagram", "Table", "Code")
problems: list[str] = []


def fail(msg: str) -> None:
    problems.append(msg)
    print("FAIL", msg)


def paragraphs(doc) -> list[Paragraph]:
    return [Paragraph(p, doc) for p in doc.element.body.iter(qn("w:p"))]


def chapter_of(label: str) -> str:
    return label.split(".")[0]


def main() -> None:
    doc = docx.Document(DOCX)
    paras = paragraphs(doc)
    texts = [p.text for p in paras]

    # --- captions: numbered in sequence per kind and chapter/appendix
    captions: dict[str, list[str]] = defaultdict(list)
    caption_set = set()
    for p in paras:
        if p.style.name.startswith("Caption") and p.text.strip():
            m = re.match(r"(Figure|Diagram|Table|Code) ([0-9A-H]+)\.(\d+)", p.text.strip())
            if not m:
                fail(f"caption without a number: {p.text[:60]!r}")
                continue
            kind, chap, num = m.groups()
            captions[f"{kind} {chap}"].append(num)
            label = f"{kind} {chap}.{num}"
            if label in caption_set:
                fail(f"duplicate caption {label}")
            caption_set.add(label)
    for key, nums in captions.items():
        expected = [str(i) for i in range(1, len(nums) + 1)]
        if nums != expected:
            fail(f"{key}: numbered {nums}, expected {expected}")
    print(f"captions: {len(caption_set)} ({', '.join(f'{k} {sum(1 for c in caption_set if c.startswith(k))}' for k in KINDS)})")

    # --- cross-references point at existing captions
    body = "\n".join(t for p, t in zip(paras, texts, strict=True) if not p.style.name.startswith(("Caption", "toc")))
    refs = set(re.findall(r"\b(Figure|Diagram|Table|Code)s? ([0-9A-H]+\.\d+)", body))
    ranges = re.findall(r"\b(Figure|Diagram|Table|Code)s? ([0-9A-H]+)\.(\d+) (?:to|and) (?:\1s? )?\2\.(\d+)", body)
    for kind, chap, a, b in ranges:
        for n in range(int(a), int(b) + 1):
            refs.add((kind, f"{chap}.{n}"))
    missing = sorted(f"{k} {n}" for k, n in refs if f"{k} {n}" not in caption_set)
    for m in missing:
        fail(f"reference to missing {m}")
    print(f"cross-references: {len(refs)} checked")

    # --- citations against the reference list
    i_ref = next(i for i, t in enumerate(texts) if t.strip() == "REFERENCES" and paras[i].style.name == "Heading 1")
    i_end = next(i for i, t in enumerate(texts) if i > i_ref and paras[i].style.name == "Heading 1")
    entries = [t for t in texts[i_ref + 1:i_end] if t.strip()]
    keys = []
    for e in entries:
        m = re.match(r"(.+?) \((\d{4}[a-c]?)\)", e)
        if not m:
            fail(f"reference without (year): {e[:60]!r}")
            continue
        keys.append((m.group(1).split(",")[0].split(" and ")[0].strip(), m.group(2), e))
    main_text = "\n".join(texts[:i_ref])
    cited_keys = set()
    for surname, year, entry in keys:
        first = surname.split()[0] if surname else surname
        pattern = re.escape(first) + r"[^\n]{0,70}?" + re.escape(year) + r"(?![0-9a-c])"
        if re.search(pattern, main_text):
            cited_keys.add((surname, year))
        else:
            print(f"  note: not cited in the text: {entry[:80]}")
    # in-text citations whose (name, year) has no entry
    years_by_name = defaultdict(set)
    for surname, year, _ in keys:
        years_by_name[surname.split()[0]].add(year)
    # "Name (2019)", "(Name, 2019)", "Name et al. (2021)", "(Name and Other, 2000)": a known author with an unknown year
    for m in re.finditer(r"\b([A-Z][A-Za-zé\-]+)(?: et al\.| and [A-Z][A-Za-zé]+)?,? \(?(\d{4}[a-c]?)\)?", main_text):
        name, year = m.groups()
        if name in years_by_name and year not in years_by_name[name]:
            fail(f"citation {name} {year} has no reference entry (have {sorted(years_by_name[name])})")
    print(f"references: {len(entries)} entries, {len(cited_keys)} matched to the text")

    # --- fonts in the body (cover excluded): only the report's fonts
    allowed = {None, "Times New Roman", "Consolas", "Arial", "Arial MT", "Calibri", "Cambria", "Segoe UI Symbol",
               "MS Gothic", "Wingdings", "Symbol"}
    odd = defaultdict(int)
    start = next(i for i, t in enumerate(texts) if t.strip() == "ACKNOWLEDGEMENT")
    for p in paras[start:]:
        for r in p.runs:
            if r.font.name not in allowed:
                odd[r.font.name] += 1
    if odd:
        print("  note: other fonts used in runs:", dict(odd))

    # --- markers and TikTok mentions in the new chapters
    ch4 = next(i for i, t in enumerate(texts) if t.startswith("CHAPTER 4:") and paras[i].style.name == "Heading 1")
    section = ""
    for p, t in zip(paras[ch4:], texts[ch4:], strict=True):
        if p.style.name.startswith("Heading"):
            section = t[:60]
        if "TikTok" in t and t.startswith("|") is False:
            print(f"  TikTok mention under [{section}]: {t[:90]}")
    todo = [(i, t) for i, t in enumerate(texts) if "[TO FILL" in t]
    print(f"[TO FILL] markers: {len(todo)} paragraphs/cells")
    counts: dict[str, int] = defaultdict(int)
    for _, t in todo:
        counts[re.search(r"\[TO FILL[^\]]*\]", t).group(0)[:110]] += 1
    for marker, n in counts.items():
        print(f"   - {marker}" + (f"  (x{n})" if n > 1 else ""))

    # --- PDF: header and footer on every page after the cover; page counts
    pdf = pymupdf.open(PDF)
    for n, page in enumerate(pdf, start=1):
        if n == 1:
            continue
        text = page.get_text()
        if "Project Title: Pricee" not in text or "FYP4202 Project II" not in text:
            fail(f"page {n}: header/footer missing")
    pages = [p.get_text() for p in pdf]
    body_start = next(n for n, t in enumerate(pages, start=1) if "Page 1 of" in t)
    references = next(n for n, t in enumerate(pages, start=1) if n > body_start and "REFERENCES" in t and "Akerlof" in t)
    print(f"PDF: {pdf.page_count} pages; cover + front matter {body_start - 1}; "
          f"Chapters 1-7 {references - body_start} pages; references + appendices {pdf.page_count - references + 1}")

    print("\nRESULT:", "OK" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
