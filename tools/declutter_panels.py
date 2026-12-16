#!/usr/bin/env python3
"""Declutter extracted paper panels for the talk (run after extract_slide_panels.py).

* Removes paper-only annotations that read as jargon on a slide (barrier pairs such as
  "(+4.4 / +1.8)", interval brackets such as "[16-25]"). Only the text is removed; drawings
  and renders stay. Running it twice is harmless: a string that is gone is skipped.
* Cuts the chirality close-ups (aurodox overview, generated vs 1HA3 stereocentre) out of
  eftu_aur_chiral_3d.pdf without its formula strip and tiny labels; the slide sets the labels.

    /scratch/mh7373/tps-cofolding/.pixi/envs/default/bin/python tools/declutter_panels.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf_layout", None)
import pymupdf  # noqa: E402

TALK = Path(__file__).resolve().parents[1]
OUT = TALK / "figures/paper_v2"
sys.path.insert(0, str(TALK / "tools"))

# Extracted text uses ':' for the decimal point (CMU glyph mapping), so search strings do too.
REDACT = {
    "mek1_states_b.pdf": ["(+4:4 / +1:8)"],
    "eftu_apo_states_stacked.pdf": ["(+10:7/+1:4)", "(+9:1/+1:6)", "[16–25]"],
}


def redact_text(name: str, needles: list[str]) -> None:
    path = OUT / name
    doc = pymupdf.open(path)
    page = doc[0]
    hits = 0
    for s in needles:
        for r in page.search_for(s):
            # search boxes span the font's full ascent/descent and reach into the line above; MuPDF removes any glyph
            # whose outline touches the box, so keep only the lower band of this line's own glyphs
            band = pymupdf.Rect(r.x0 + 0.4, r.y0 + 0.50 * r.height, r.x1 - 0.4, r.y1 - 0.12 * r.height)
            page.add_redact_annot(band)
            hits += 1
    if hits:
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                              text=pymupdf.PDF_REDACT_TEXT_REMOVE)
        tmp = path.with_suffix(".tmp.pdf")
        doc.save(tmp, garbage=4, deflate=True, clean=True)
        doc.close()
        tmp.replace(path)
    else:
        doc.close()
    print(f"  {name:34s} removed {hits} label(s)")


def chiral_left() -> None:
    import extract_slide_panels as esp

    esp.extract_panel(OUT / "eftu_aur_chiral_3d.pdf", (0.0, 15.5, 131.0, 64.5), "eftu_aur_chiral_left.pdf")


def fresh_panels() -> None:
    """Re-extract the panels this script edits from the paper PDFs, so repeated runs never compound."""
    import extract_slide_panels as esp

    paper = esp.PAPER_ROOT / "figures"
    esp.extract_panel(paper / "fig_cell_case_mek1.pdf", (177.5, 108.5, 357.35, 216.07), "mek1_states_b.pdf")
    apo = paper / "fig_cell_eftu_apo.pdf"
    sa = esp.extract_panel(apo, (0.0, 172.0, 258.5, 297.0), "eftu_apo_states_a.pdf")
    sb = esp.extract_panel(apo, (258.5, 172.0, 486.0, 297.0), "eftu_apo_states_b.pdf")
    esp.compose_atomic("eftu_apo_states_stacked.pdf", 250.0, 240.0, [(sa, (0, 0, 250, 117)), (sb, (8, 121, 242, 240))])


def main() -> None:
    fresh_panels()
    for name, needles in REDACT.items():
        redact_text(name, needles)
    chiral_left()


if __name__ == "__main__":
    main()
