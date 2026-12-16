#!/usr/bin/env python3
"""Deterministically export Caltech `Deck v6` (`5eb242e`) bio-thrust assets into `figures/caltech_v6/`.

Reads directly from `/scratch/mh7373/caltech-presentation`'s git object store (`git show 5eb242e:<path>`) without
touching its working tree, strips outer `#FFFFFF` page-background fills from Matplotlib PDFs so axes sit directly on
Metropolis `#FAFAFA`, and right-sizes high-res PNG renders to crisp 1080p on-slide dimensions.
"""

from __future__ import annotations

import io
import re
import subprocess
import sys
from pathlib import Path

sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf_layout", None)

import numpy as np  # noqa: E402
import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402

CALTECH_REPO = Path("/scratch/mh7373/caltech-presentation")
COMMIT = "5eb242e"
TALK_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = TALK_ROOT / "figures/caltech_v6"

ASSETS: list[tuple[str, str, int | None]] = [
    # (git_path_in_5eb242e, rel_out_path, optional_max_px_for_png)
    ("figures/ensemble/aim2/states/protein_ligand.png", "states/protein_ligand.png", 680),
    ("figures/ensemble/aim2/states/cdr_loops.png", "states/cdr_loops.png", 680),
    ("figures/ensemble/aim2/states/idp.png", "states/idp.png", 680),
    ("figures/ensemble/aim2/states/trna.png", "states/trna.png", 680),
    ("figures/vision/bace1_2fdp_pymol.png", "bace1_2fdp_pymol.png", 640),
    ("figures/vision/alphafold3_header_crop.jpg", "logos/alphafold3_header_crop.jpg", None),
    ("figures/ensemble/logos/boltz2_wordmark.png", "logos/boltz2_wordmark.png", 420),
    ("figures/ensemble/logos/openfold_logo.png", "logos/openfold_logo.png", 420),
    ("figures/ensemble/logos/chai_discovery_logo.png", "logos/chai_discovery_logo.png", 420),
    ("figures/ensemble/logos/ipd_logo_uw_color_2025.png", "logos/ipd_logo_uw_color_2025.png", 420),
    ("figures/ensemble/logos/paddlehelix_logo.png", "logos/paddlehelix_logo.png", 420),
    ("figures/ensemble/logos/isomorphic_labs_wordmark.pdf", "logos/isomorphic_labs_wordmark.pdf", None),
    ("figures/ensemble/logos/iambic_logo.pdf", "logos/iambic_logo.pdf", None),
    ("figures/slides/tang2026_blobs.pdf", "tang2026_blobs.pdf", None),
    ("figures/slides/bace1_dG_pH.pdf", "bace1_dG_pH.pdf", None),
    ("figures/slides/rnp_overlay_v5.pdf", "rnp_overlay_v5.pdf", None),
    ("figures/slides/btp_rnp_b_pct_v5.pdf", "btp_rnp_b_pct_v5.pdf", None),
    ("figures/ensemble/btp/rnp_8c3u_state1_crop.png", "rnp/rnp_8c3u_state1_crop.png", 420),
    ("figures/ensemble/btp/rnp_8c3u_state2_crop.png", "rnp/rnp_8c3u_state2_crop.png", 420),
    ("figures/ensemble/btp/rnp_8a3a_state1.png", "rnp/rnp_8a3a_state1.png", 420),
    ("figures/ensemble/btp/rnp_8a3a_state3.png", "rnp/rnp_8a3a_state3.png", 420),
    ("figures/ensemble/aim2/tps_crutch/noise0.png", "tps_crutch/noise0.png", None),
    ("figures/ensemble/aim2/tps_crutch/noise1.png", "tps_crutch/noise1.png", None),
    ("figures/ensemble/aim2/tps_crutch/noise2.png", "tps_crutch/noise2.png", None),
    ("figures/ensemble/aim2/tps_crutch/noise3.png", "tps_crutch/noise3.png", None),
    ("figures/ensemble/aim2/tps_crutch/noise4.png", "tps_crutch/noise4.png", None),
    ("figures/ensemble/aim2/tps_crutch/b2c2.png", "tps_crutch/b2c2.png", None),
    ("figures/ensemble/aim2/tps_crutch/b2c3.png", "tps_crutch/b2c3.png", None),
    ("figures/ensemble/aim2/tps_crutch/b3c3.png", "tps_crutch/b3c3.png", None),
    ("figures/ensemble/aim2/tps_crutch/movie1.png", "tps_crutch/movie1.png", None),
    ("figures/ensemble/aim2/tps_crutch/movie2.png", "tps_crutch/movie2.png", None),
    ("figures/ensemble/aim2/tps_crutch/movie3.png", "tps_crutch/movie3.png", None),
]


def strip_outer_white_rect_pdf(pdf_bytes: bytes) -> bytes:
    """Remove full-page outer `#FFFFFF` background fill rectangles from single-page Matplotlib/standalone PDFs."""
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    page = doc[0]
    pw, ph = page.rect.width, page.rect.height
    for xref in page.get_contents():
        stream = doc.xref_stream(xref)
        # Match Matplotlib full-page white rectangle fill: `0 0 W H re f` or `0 0 W H re f*` after `1 1 1 rg` / `1 g`
        def _repl(m: re.Match[bytes]) -> bytes:
            w_val = float(m.group(1))
            h_val = float(m.group(2))
            if abs(w_val - pw) < 2.5 and abs(h_val - ph) < 2.5:
                return b""
            return m.group(0)

        new_stream = re.sub(
            rb"(?:1(?:\.0+)?\s+1(?:\.0+)?\s+1(?:\.0+)?\s+rg|1(?:\.0+)?\s+g)\s+"
            rb"0(?:\.0+)?\s+0(?:\.0+)?\s+([0-9.]+)\s+([0-9.]+)\s+re\s+f\*?",
            _repl,
            stream,
        )
        # Also handle Matplotlib `M 0 0 L W 0 L W H L 0 H z f` outer patch
        def _poly_repl(m: re.Match[bytes]) -> bytes:
            vals = [float(m.group(i)) for i in range(1, 5)]
            if abs(vals[0] - pw) < 2.5 and abs(vals[1] - pw) < 2.5 and abs(vals[2] - ph) < 2.5 and abs(vals[3] - ph) < 2.5:
                return b""
            return m.group(0)

        new_stream = re.sub(
            rb"0(?:\.0+)?\s+0(?:\.0+)?\s+m\s+([0-9.]+)\s+0(?:\.0+)?\s+l\s+([0-9.]+)\s+([0-9.]+)\s+l\s+"
            rb"0(?:\.0+)?\s+([0-9.]+)\s+l\s+(?:h\s+)?f\*?",
            _poly_repl,
            new_stream,
        )
        if new_stream != stream:
            doc.update_stream(xref, new_stream)
    out = doc.tobytes(garbage=4, deflate=True)
    doc.close()
    return out


def process_png(raw: bytes, max_px: int | None, trim_white_bg: bool = False) -> bytes:
    im = Image.open(io.BytesIO(raw))
    if trim_white_bg and im.mode in ("RGB", "RGBA"):
        rgba = im.convert("RGBA")
        arr = np.array(rgba)
        # If image is opaque white-background PyMOL render, turn pure white background pixels transparent
        if im.mode == "RGB":
            corners = [arr[0, 0, :3], arr[0, -1, :3], arr[-1, 0, :3], arr[-1, -1, :3]]
            if all((c >= 250).all() for c in corners):
                dist = np.max(255 - arr[:, :, :3].astype(np.int16), axis=2)
                alpha = np.clip(dist * 12, 0, 255).astype(np.uint8)
                arr[:, :, 3] = alpha
        # Tight trim to non-transparent bounding box with 4-px pad
        nz = np.argwhere(arr[:, :, 3] > 8)
        if len(nz) > 0:
            y0, x0 = np.maximum(0, nz.min(axis=0) - 4)
            y1, x1 = np.minimum(np.array(arr.shape[:2]), nz.max(axis=0) + 5)
            arr = arr[y0:y1, x0:x1]
        im = Image.fromarray(arr, "RGBA")
    if max_px is not None and max(im.size) > max_px:
        scale = max_px / float(max(im.size))
        nw, nh = max(1, int(round(im.width * scale))), max(1, int(round(im.height * scale)))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    total = 0
    for git_path, rel_out, max_px in ASSETS:
        raw = subprocess.check_output(["git", "-C", str(CALTECH_REPO), "show", f"{COMMIT}:{git_path}"])
        dst = OUT_DIR / rel_out
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel_out.endswith(".pdf") and rel_out not in ("tang2026_blobs.pdf", "logos/isomorphic_labs_wordmark.pdf", "logos/iambic_logo.pdf"):
            data = strip_outer_white_rect_pdf(raw)
        elif rel_out.endswith(".png") and (max_px is not None or rel_out.startswith(("states/", "rnp/", "bace1"))):
            trim = rel_out.startswith(("states/", "rnp/", "bace1"))
            data = process_png(raw, max_px, trim_white_bg=trim)
        else:
            data = raw
        dst.write_bytes(data)
        total += len(data)
        print(f"  {rel_out:42s} {len(data):8,d} B ({len(data)/1024:6.1f} KB)")
    print(f"\nExported {len(ASSETS)} Caltech Deck v6 assets to {OUT_DIR}: {total:,} B ({total/1e6:.2f} MB)")


if __name__ == "__main__":
    main()
