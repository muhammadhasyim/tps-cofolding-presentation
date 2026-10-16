#!/usr/bin/env python3
"""Isolate the original notebook's figure 1A without redrawing its data.

The neighbouring panel's rotated y label intrudes into the last 10 pixels
needed by panel A's final sample-count label. Clip that neighbouring label
above the tick-label area; retain all of A's axes, legend and sample counts.
The source PNG pixels remain unchanged inside the PDF.
"""
from pathlib import Path

import fitz


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "figures/intro/runs-n-poses"


def main() -> None:
    doc = fitz.open()
    page = doc.new_page(width=610, height=550)
    page.insert_image(fitz.Rect(0, 0, 1201, 1526), filename=str(ASSETS / "figure1.png"))
    page.draw_rect(fitz.Rect(600, 0, 610, 440), color=None, fill=(1, 1, 1), overlay=True)
    doc.set_metadata({"title": "Runs N' Poses — Figure 1A", "author": "Skrinjar et al."})
    doc.save(ASSETS / "figure1a.pdf", garbage=4, deflate=True)
    doc.close()


if __name__ == "__main__":
    main()
