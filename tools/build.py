#!/usr/bin/env python3
"""Build the deck, or single slides, and compare them with the pptx click states.

    python tools/build.py                 # full deck -> presentation.pdf
    python tools/build.py --slides 2 3    # build/slide-NN.pdf + side-by-side sheets

A single-slide build is ``slides/slide-NN.tex`` alone on the full preamble, so
its pages are exactly that slide's overlay steps. Each is rasterised and put
next to the matching ``reference/clicks/slide-NN-click-KK.png`` in
``build/compare-NN.png`` (left: PowerPoint, right: Beamer), and the step count
is checked against the pptx click count.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TECTONIC = Path("/scratch/mh7373/.pixi/envs/tectonic/bin/tectonic")
PDFTOPPM = Path("/scratch/mh7373/.pixi/envs/texlive-core/bin/pdftoppm")
BUILD = ROOT / "build"
REF = ROOT / "reference" / "clicks"
SPEC = ROOT / "reference" / "spec"
CLASS = r"\RequirePackage{fix-cm}\documentclass[9pt,t,aspectratio=169]{beamer}"


def tectonic(main: Path, outdir: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(TECTONIC), "-X", "compile", "--keep-logs", "--outdir", str(outdir), main.name],
        cwd=ROOT, capture_output=True, text=True,
    )


def compare_sheet(n: int, pages: list[Path]) -> Path:
    from PIL import Image, ImageDraw

    refs = sorted(REF.glob(f"slide-{n:02d}-click-*.png"))
    rows = max(len(refs), len(pages))
    w, h = 640, 360
    sheet = Image.new("RGB", (2 * w + 10, rows * (h + 8)), "white")
    draw = ImageDraw.Draw(sheet)
    for i in range(rows):
        y = i * (h + 8)
        for j, src in enumerate((refs, pages)):
            if i < len(src):
                im = Image.open(src[i]).convert("RGB").resize((w, h))
                sheet.paste(im, (j * (w + 10), y))
            draw.rectangle([j * (w + 10), y, j * (w + 10) + w - 1, y + h - 1], outline="gray")
        draw.text((4, y + 2), f"click {i}", fill="red")
    out = BUILD / f"compare-{n:02d}.png"
    sheet.save(out)
    return out


def build_slide(n: int, dpi: int) -> bool:
    BUILD.mkdir(exist_ok=True)
    driver = ROOT / f"_slide-{n:02d}.tex"
    driver.write_text(
        f"{CLASS}\n\\input{{theme/preamble.tex}}\n\\begin{{document}}\n\\input{{slides/slide-{n:02d}.tex}}\n\\end{{document}}\n"
    )
    try:
        res = tectonic(driver, BUILD)
    finally:
        driver.unlink(missing_ok=True)
    pdf = BUILD / f"_slide-{n:02d}.pdf"
    if res.returncode != 0 or not pdf.exists():
        log = BUILD / f"_slide-{n:02d}.log"
        tail = log.read_text(errors="replace").splitlines()[-40:] if log.exists() else res.stderr.splitlines()[-40:]
        print(f"slide {n}: BUILD FAILED\n" + "\n".join(tail))
        return False
    final = BUILD / f"slide-{n:02d}.pdf"
    shutil.move(pdf, final)
    for old in BUILD.glob(f"slide-{n:02d}-p-*.png"):
        old.unlink()
    subprocess.run([str(PDFTOPPM), "-r", str(dpi), "-png", str(final), str(BUILD / f"slide-{n:02d}-p")], check=True)
    pages = sorted(BUILD.glob(f"slide-{n:02d}-p-*.png"))
    spec_file = SPEC / f"slide-{n:02d}.json"
    if not spec_file.exists():  # a slide made for this talk (no pptx original): nothing to compare with
        print(f"slide {n}: {len(pages)} pages (no pptx reference)  -> build/slide-{n:02d}-p-*.png")
        return True
    spec = json.loads(spec_file.read_text())
    want = spec["visibility"]["n_clicks"] + 1
    sheet = compare_sheet(n, pages)
    warn = [l for l in res.stderr.splitlines() if "Overfull" in l or "warning: " in l.lower()][:5]
    status = "OK" if len(pages) == want else f"STEP MISMATCH (pptx {want})"
    print(f"slide {n}: {len(pages)} pages {status}  -> {sheet.relative_to(ROOT)}")
    for w in warn:
        print("   ", w[:160])
    return len(pages) == want


MAX_PDF_BYTES = 20_000_000


def audit_compiled_deck(pdf_path: Path, log_path: Path) -> bool:
    """Check TeX log for severe overfull boxes and audit compiled PDF pages via PyMuPDF."""
    ok = True
    if log_path.exists():
        overfull = []
        for ln in log_path.read_text(errors="replace").splitlines():
            if "Overfull \\hbox" in ln or "Overfull \\vbox" in ln:
                for tok in ln.split():
                    val = tok.replace("pt", "").strip("()")
                    try:
                        if tok.endswith("pt") and float(val) > 4.0:
                            overfull.append(ln.strip())
                            break
                    except ValueError:
                        pass
        if overfull:
            print(f"  [audit] {pdf_path.name}: {len(overfull)} overfull box warnings (>4pt):")
            for w in overfull[:8]:
                print("    ", w)
    sys.modules.setdefault("pymupdf.layout", None)
    sys.modules.setdefault("pymupdf_layout", None)
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    media_streams = sum(
        1 for xref in range(1, doc.xref_length()) if "mp4" in doc.xref_object(xref).lower() or "vplayer.swf" in doc.xref_object(xref).lower()
    )
    print(f"  [audit] {pdf_path.name}: {len(doc)} compiled pages, {media_streams} embedded media9/SWF references")
    doc.close()
    return ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slides", type=int, nargs="*")
    ap.add_argument("--dpi", type=int, default=80)
    ap.add_argument("--audit", action="store_true", help="Audit compiled PDFs for overfull boxes, page count, and media streams")
    ap.add_argument("--strict-size", action="store_true", help="Exit non-zero if any compiled PDF reaches or exceeds 20 MB")
    args = ap.parse_args(argv)
    if args.slides:
        ok = all([build_slide(n, args.dpi) for n in args.slides])
        return 0 if ok else 1
    BUILD.mkdir(exist_ok=True)
    size_ok = True
    for stem in ("presentation", "presentation-short", "presentation-handout"):
        res = tectonic(ROOT / f"{stem}.tex", BUILD)
        built = BUILD / f"{stem}.pdf"
        if res.returncode != 0 or not built.exists():
            print(res.stderr[-4000:])
            return 1
        dest = ROOT / f"{stem}.pdf"
        shutil.copy2(built, dest)
        nbytes = dest.stat().st_size
        if nbytes >= MAX_PDF_BYTES:
            size_ok = False
        note = " [WARNING: exceeds 20 MB target]" if nbytes >= MAX_PDF_BYTES else " [OK < 20 MB]"
        print(f"built {dest.name}: {nbytes:,} bytes ({nbytes / 1e6:.2f} MB){note}")
        if args.audit:
            audit_compiled_deck(dest, BUILD / f"{stem}.log")
    if args.strict_size and not size_ok:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
