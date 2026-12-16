#!/usr/bin/env python3
"""Atomic vector panel extractor for `tps-cofolding-presentation` (`figures/paper_v2/`).

Modeled directly on `/scratch/mh7373/caltech-presentation/figures/slides-src/extract_panels.py` and upgraded to:
1. Physically delete out-of-panel vector paths, text runs, unused images, and paper `A/B/C` panel tags.
2. Strip the full-page outer `#FFFFFF` Matplotlib background patch so only inner plot axes remain `#FFFFFF` while
   labels, colorbars, and 3D PyMOL renders sit natively on Metropolis `#FAFAFA` (`black!2`).
3. Composite non-overlapping PyMOL `RGBA` XObjects onto `#FAFAFA` (`RGB 250, 250, 250`) at crisp 1080p dimensions.
4. Tighten `set_mediabox` to the true visible ink bounding box (`+2 pt` pad) so zero outer dead whitespace remains.
"""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path
from typing import Sequence

sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf_layout", None)

SKILL_SCRIPTS = Path("/home/mh7373/.gemini/config/plugins/plotting-style-skill/skills/plotting-style-skill/scripts")
TALK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TALK_ROOT.parents[1]
PAPER_ROOT = REPO_ROOT / "third_party/boltz-tps-paper"
OUT_DIR = TALK_ROOT / "figures/paper_v2"

for p in (SKILL_SCRIPTS, REPO_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_figure as af  # noqa: E402
import numpy as np  # noqa: E402
import pymupdf  # noqa: E402
from PIL import Image  # noqa: E402

METRO_RGB = (250, 250, 250)


def strip_outer_white_fill(doc: pymupdf.Document) -> None:
    """Remove full-page `#FFFFFF` background fill commands (`0 0 W H re f` or `m l l l h f`) while keeping inner axes."""
    page = doc[0]
    pw, ph = page.rect.width, page.rect.height
    for xref in page.get_contents():
        s = doc.xref_stream(xref)

        def _re_rect(m: re.Match[bytes]) -> bytes:
            w, h = float(m.group(1)), float(m.group(2))
            if abs(w - pw) < 3.0 and abs(h - ph) < 3.0:
                return b""
            return m.group(0)

        s2 = re.sub(
            rb"(?:1(?:\.0+)?\s+1(?:\.0+)?\s+1(?:\.0+)?\s+rg|1(?:\.0+)?\s+g)\s+"
            rb"0(?:\.0+)?\s+0(?:\.0+)?\s+([0-9.]+)\s+([0-9.]+)\s+re\s+f\*?",
            _re_rect,
            s,
        )

        def _re_poly(m: re.Match[bytes]) -> bytes:
            vals = [float(m.group(i)) for i in range(1, 5)]
            if abs(vals[0] - pw) < 3.0 and abs(vals[1] - pw) < 3.0 and abs(vals[2] - ph) < 3.0 and abs(vals[3] - ph) < 3.0:
                return b""
            return m.group(0)

        s2 = re.sub(
            rb"(?:1(?:\.0+)?\s+1(?:\.0+)?\s+1(?:\.0+)?\s+rg\s+)?"
            rb"0(?:\.0+)?\s+0(?:\.0+)?\s+m\s+([0-9.]+)\s+0(?:\.0+)?\s+l\s+"
            rb"([0-9.]+)\s+([0-9.]+)\s+l\s+0(?:\.0+)?\s+([0-9.]+)\s+l\s+h?\s*f\*?",
            _re_poly,
            s2,
        )
        if s2 != s:
            doc.update_stream(xref, s2)


def optimize_rasters_on_metro(
    doc: pymupdf.Document,
    *,
    max_dim: int = 560,
    max_dim_rgba: int = 460,
    jpeg_quality: int = 88,
) -> None:
    """Blend non-overlapping PyMOL RGBA renders onto Metropolis `#FAFAFA` (or `#FFFFFF` inside framed zoom boxes)."""
    seen: set[int] = set()
    metro_bg = np.array([250.0, 250.0, 250.0], dtype=np.float64)
    white_bg = np.array([255.0, 255.0, 255.0], dtype=np.float64)

    for page in doc:
        infos = page.get_images(full=True)
        rects_map = {inf[0]: page.get_image_rects(inf[0]) for inf in infos if inf[2] >= 60 and inf[3] >= 60}
        # Render at 72 dpi with alpha=True: after outer-white removal, unframed canvas has alpha==0 while framed boxes have alpha==255
        pix_a = page.get_pixmap(dpi=72, alpha=True)
        pa = np.frombuffer(pix_a.samples, dtype=np.uint8).reshape(pix_a.height, pix_a.width, 4)
        pr = page.rect

        for info in infos:
            xref, smask, w, h, bpc, cs, *_ = info
            if xref in seen or w < 180 or h < 180:
                continue
            seen.add(xref)
            rlist = rects_map.get(xref, [])
            overlaps_other = any(
                x2 != xref and any((r1 & r2).get_area() > 4.0 for r1 in rlist for r2 in rlist2)
                for x2, rlist2 in rects_map.items()
            )
            target_dim = max_dim if smask == 0 else max_dim_rgba
            scale = min(1.0, target_dim / float(max(w, h)))
            nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))

            if smask == 0 and cs == "DeviceRGB" and bpc == 8:
                raw = doc.xref_stream(xref)
                if len(raw) != w * h * 3:
                    continue
                arr = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3).copy()
                # If an opaque RGB PyMOL render has pure white corners and sits on unframed canvas, recolor pure-white background to #FAFAFA
                corners_white = all((arr[cy, cx] >= 252).all() for cy in (0, h - 1) for cx in (0, w - 1))
                on_white_frame = False
                if rlist:
                    r0 = rlist[0]
                    px = int(np.clip(round(r0.x0 - pr.x0) + 2, 0, pa.shape[1] - 1))
                    py = int(np.clip(round(r0.y0 - pr.y0) + 2, 0, pa.shape[0] - 1))
                    # Check if enclosed by a drawn frame box
                    on_white_frame = any(
                        dr["color"] is not None
                        and dr["rect"].contains(r0 + (2, 2, -2, -2))
                        and dr["rect"].width < pr.width * 0.92
                        for dr in page.get_drawings()
                    )
                if corners_white and not on_white_frame:
                    mask_w = (arr[:, :, 0] >= 252) & (arr[:, :, 1] >= 252) & (arr[:, :, 2] >= 252)
                    arr[mask_w] = 250
                im = Image.fromarray(arr, "RGB")
                if (nw, nh) != (w, h):
                    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=jpeg_quality, subsampling=0, optimize=True)
                jpg = buf.getvalue()
                if len(jpg) < len(doc.xref_stream_raw(xref)) or (corners_white and not on_white_frame):
                    doc.update_stream(xref, jpg, compress=False)
                    doc.xref_set_key(xref, "Filter", "/DCTDecode")
                    doc.xref_set_key(xref, "DecodeParms", "null")
                    doc.xref_set_key(xref, "Width", str(nw))
                    doc.xref_set_key(xref, "Height", str(nh))
            elif smask != 0 and cs == "DeviceRGB" and bpc == 8:
                raw = doc.xref_stream(xref)
                sraw = doc.xref_stream(smask)
                try:
                    sw = int(doc.xref_get_key(smask, "Width")[1])
                    sh = int(doc.xref_get_key(smask, "Height")[1])
                except Exception:
                    continue
                if len(raw) != w * h * 3 or len(sraw) != sw * sh:
                    continue
                if not overlaps_other and sw == w and sh == h:
                    bg = metro_bg
                    if rlist:
                        r0 = rlist[0]
                        px = int(np.clip(round(r0.x0 - pr.x0) + 1, 0, pa.shape[1] - 1))
                        py = int(np.clip(round(r0.y0 - pr.y0) + 1, 0, pa.shape[0] - 1))
                        if pa[py, px, 3] == 255 and (pa[py, px, :3] >= 253).all():
                            bg = white_bg
                    rgb_f = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3).astype(np.float64)
                    af_f = (np.frombuffer(sraw, dtype=np.uint8).reshape(h, w, 1).astype(np.float64)) / 255.0
                    comp = np.clip(np.round(rgb_f * af_f + bg * (1.0 - af_f)), 0, 255).astype(np.uint8)
                    im = Image.fromarray(comp, "RGB")
                    if (nw, nh) != (w, h):
                        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    im.save(buf, format="JPEG", quality=jpeg_quality, subsampling=0, optimize=True)
                    doc.update_stream(xref, buf.getvalue(), compress=False)
                    doc.xref_set_key(xref, "Filter", "/DCTDecode")
                    doc.xref_set_key(xref, "DecodeParms", "null")
                    doc.xref_set_key(xref, "SMask", "null")
                    doc.xref_set_key(xref, "Width", str(nw))
                    doc.xref_set_key(xref, "Height", str(nh))
                    doc.update_stream(smask, b"")
                else:
                    im = Image.frombytes("RGB", (w, h), raw)
                    sim = Image.frombytes("L", (sw, sh), sraw)
                    if (nw, nh) != (w, h):
                        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
                        sim = sim.resize((nw, nh), Image.Resampling.LANCZOS)
                    rgb_arr = np.array(im)
                    a_arr = np.array(sim)
                    rgb_arr[a_arr == 0] = 0
                    doc.update_stream(xref, rgb_arr.tobytes())
                    doc.xref_set_key(xref, "DecodeParms", "null")
                    doc.xref_set_key(xref, "Width", str(nw))
                    doc.xref_set_key(xref, "Height", str(nh))
                    doc.update_stream(smask, a_arr.tobytes())
                    doc.xref_set_key(smask, "DecodeParms", "null")
                    doc.xref_set_key(smask, "Width", str(nw))
                    doc.xref_set_key(smask, "Height", str(nh))


def tighten_to_ink(doc: pymupdf.Document, pad_pt: float = 2.0) -> tuple[float, float]:
    """Render at 144 dpi with alpha=True to measure the exact non-transparent ink bounding box and tighten mediabox."""
    page = doc[0]
    W_full = page.rect.width
    H_full = page.rect.height
    mb = page.mediabox
    scale = 2.0  # 144 dpi = 2 px / pt
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=True)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 4)
    # Visible ink: alpha > 8 and not pure #FAFAFA background
    non_bg = (arr[:, :, 3] > 8) & ~((arr[:, :, 0] >= 249) & (arr[:, :, 1] >= 249) & (arr[:, :, 2] >= 249))
    ys, xs = np.nonzero(non_bg)
    if len(xs) == 0:
        return page.rect.width, page.rect.height
    dx0 = max(0.0, xs.min() / scale - pad_pt)
    dy0 = max(0.0, ys.min() / scale - pad_pt)
    dx1 = min(W_full, (xs.max() + 1) / scale + pad_pt)
    dy1 = min(H_full, (ys.max() + 1) / scale + pad_pt)
    # Convert from page.rect top-left coords to PDF mediabox bottom-left coords
    new_mb = pymupdf.Rect(mb.x0 + dx0, mb.y1 - dy1, mb.x0 + dx1, mb.y1 - dy0)
    page.set_mediabox(new_mb)
    return round(page.rect.width, 1), round(page.rect.height, 1)


def extract_panel(
    src_pdf: Path,
    rect: tuple[float, float, float, float],
    out_name: str,
    *,
    tags: Sequence[tuple[float, float, float, float]] = (),
    subs: Sequence[tuple[bytes, bytes]] = (),
    tighten: bool = True,
    pad_pt: float = 2.0,
    max_dim: int = 560,
) -> Path:
    """Extract a single vector panel, delete outside paths/text/tags, strip outer white rect, and crop tightly to ink."""
    doc = pymupdf.open(str(src_pdf))
    strip_outer_white_fill(doc)
    page = doc[0]
    W, H = page.rect.width, page.rect.height
    x0, y0, x1, y1 = rect
    outside = [(0, 0, W, y0), (0, y1, W, H), (0, y0, x0, y1), (x1, y0, W, y1)]
    panel = pymupdf.Rect(x0, y0, x1, y1)

    uses: dict[int, list[pymupdf.Rect]] = {}
    for info in page.get_image_info(xrefs=True):
        if info["xref"]:
            uses.setdefault(info["xref"], []).append(pymupdf.Rect(info["bbox"]))
    for xref, boxes in uses.items():
        keep = any(
            b.intersects(panel)
            and (
                (b & panel).get_area() >= 0.35 * max(b.get_area(), 1e-6)
                or (b & panel).get_area() >= 0.35 * max(panel.get_area(), 1e-6)
            )
            for b in boxes
        )
        if not keep:
            page.delete_image(xref)

    for r in outside + list(tags):
        rr = pymupdf.Rect(r)
        if not rr.is_empty and rr.width > 0 and rr.height > 0:
            page.add_redact_annot(rr, fill=False)
    page.apply_redactions(
        images=pymupdf.PDF_REDACT_IMAGE_NONE,
        graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
        text=pymupdf.PDF_REDACT_TEXT_REMOVE,
    )
    for old, new in subs:
        for x in page.get_contents():
            st = doc.xref_stream(x)
            if old in st:
                doc.update_stream(x, st.replace(old, new))

    page.set_mediabox(pymupdf.Rect(x0, H - y1, x1, H - y0))
    if tighten:
        tighten_to_ink(doc, pad_pt=pad_pt)
    optimize_rasters_on_metro(doc, max_dim=max_dim, max_dim_rgba=int(max_dim * 0.85))
    try:
        doc.subset_fonts()
    except Exception:
        pass
    out_path = OUT_DIR / out_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    rw, rh = doc[0].rect.width, doc[0].rect.height
    doc.close()
    af.fix_pdf_fonts(out_path)
    sz = out_path.stat().st_size
    print(f"  {out_name:34s} {sz:8,d} B ({sz/1024:6.1f} KB)  [{rw:.1f} x {rh:.1f} pt]")
    return out_path


def compose_atomic(
    out_name: str,
    width_pt: float,
    height_pt: float,
    placements: Sequence[tuple[Path, tuple[float, float, float, float]]],
    *,
    tighten: bool = True,
    max_dim: int = 560,
) -> Path:
    """Place already-extracted transparent atomic PDFs onto a transparent stage canvas and crop tightly to ink."""
    doc = pymupdf.open()
    page = doc.new_page(width=width_pt, height=height_pt)
    for p_pdf, dst_box in placements:
        sdoc = pymupdf.open(str(p_pdf))
        sr = sdoc[0].rect
        dr = pymupdf.Rect(dst_box)
        sc = min(dr.width / sr.width, dr.height / sr.height)
        fw, fh = sr.width * sc, sr.height * sc
        cx0 = dr.x0 + 0.5 * (dr.width - fw)
        cy0 = dr.y0 + 0.5 * (dr.height - fh)
        page.show_pdf_page(pymupdf.Rect(cx0, cy0, cx0 + fw, cy0 + fh), sdoc, 0)
        sdoc.close()
    if tighten:
        tighten_to_ink(doc, pad_pt=2.0)
    optimize_rasters_on_metro(doc, max_dim=max_dim, max_dim_rgba=int(max_dim * 0.85))
    out_path = OUT_DIR / out_name
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    rw, rh = doc[0].rect.width, doc[0].rect.height
    doc.close()
    af.fix_pdf_fonts(out_path)
    sz = out_path.stat().st_size
    print(f"  {out_name:34s} {sz:8,d} B ({sz/1024:6.1f} KB)  [{rw:.1f} x {rh:.1f} pt]")
    return out_path


def export_cropped_rnp_poses() -> None:
    """Export tight-cropped transparent pocket pose PNGs for 8A3A and 8CJG matching Deck v6's 8C3U pose crops."""
    rnp_pdf = PAPER_ROOT / "figures/fig_cell_eval_rnp.pdf"
    doc = pymupdf.open(str(rnp_pdf))
    # xref 16 = 8A3A state 1 pocket close-up; xref 21 = 8CJG state 1; xref 22 = 8CJG state 2; xref 26 = 8C3U state 1
    targets = [
        (16, "rnp_8a3a_pose1_crop.png"),
        (21, "rnp_8cjg_pose1_crop.png"),
        (22, "rnp_8cjg_pose2_crop.png"),
        (26, "rnp_8c3u_pose1_crop.png"),
    ]
    for xref, fname in targets:
        pix = pymupdf.Pixmap(doc, xref)
        if pix.alpha == 0:
            sm = doc.xref_get_key(xref, "SMask")
            if sm[0] == "xref":
                sm_xref = int(sm[1].split()[0])
                spix = pymupdf.Pixmap(doc, sm_xref)
                pix = pymupdf.Pixmap(pix, spix)
        mode = "RGBA" if pix.alpha else "RGB"
        im = Image.frombytes(mode, (pix.width, pix.height), pix.samples).convert("RGBA")
        arr = np.array(im)
        # If white background, convert near-white backdrop to transparent and trim tightly
        if (arr[0, 0, :3] >= 250).all() and arr[0, 0, 3] == 255:
            dist = np.max(255 - arr[:, :, :3].astype(np.int16), axis=2)
            arr[:, :, 3] = np.where(dist <= 4, 0, 255).astype(np.uint8)
        nz = np.argwhere(arr[:, :, 3] > 12)
        if len(nz) > 0:
            y0, x0 = np.maximum(0, nz.min(axis=0) - 3)
            y1, x1 = np.minimum(np.array(arr.shape[:2]), nz.max(axis=0) + 4)
            arr = arr[y0:y1, x0:x1]
        out_p = OUT_DIR / fname
        Image.fromarray(arr, "RGBA").save(out_p, optimize=True)
        print(f"  {fname:34s} {out_p.stat().st_size:8,d} B ({out_p.stat().st_size/1024:6.1f} KB)")
    doc.close()


def build_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("1. Extracting MAP2K1-FZC atomic panels...")
    mek = PAPER_ROOT / "figures/fig_cell_case_mek1.pdf"
    mek_am = PAPER_ROOT / "anc/figures/fig_mek1_amine_sites.pdf"

    extract_panel(mek, (0.0, 0.0, 143.0, 108.0), "mek1_landscape.pdf", tags=[(0.0, 0.0, 11.0, 12.5)])
    extract_panel(mek, (0.0, 108.5, 177.5, 216.07), "mek1_states_a.pdf", tags=[(0.0, 108.5, 11.0, 121.0)])
    extract_panel(
        mek,
        (177.5, 108.5, 357.35, 216.07),
        "mek1_states_b.pdf",
    )
    extract_panel(
        mek,
        (172.0, 0.0, 357.35, 104.0),
        "mek1_string_top.pdf",
        tags=[(143.0, 0.0, 153.0, 12.0), (193.0, 0.0, 230.0, 9.0), (150.0, 44.0, 357.35, 104.0), (170.0, 38.0, 186.5, 104.0)],
        tighten=False,
    )
    extract_panel(
        mek,
        (172.0, 0.0, 357.35, 104.0),
        "mek1_string_full.pdf",
        tags=[(143.0, 0.0, 153.0, 12.0), (193.0, 0.0, 230.0, 9.0)],
        tighten=False,
    )
    # MAP2K1 training-amine pocket forensic panels (single unsplit 1.96:1 panel with A/B tags removed and zero center seam)
    extract_panel(
        mek_am,
        (0.0, 0.0, 468.0, 239.0),
        "mek1_amine_stage.pdf",
        tags=[(52.0, 0.0, 66.0, 15.0), (263.0, 0.0, 276.5, 15.0)],
        max_dim=720,
    )

    print("2. Extracting EF-Tu Cycle & Apo atomic panels...")
    cyc = PAPER_ROOT / "figures/fig_cell_eftu_cycle.pdf"
    extract_panel(
        cyc,
        (0.0, 0.0, 486.0, 232.6),
        "eftu_cycle_clean.pdf",
        tags=[(0.0, 0.0, 13.0, 15.0), (0.0, 230.5, 13.0, 233.0)],
        max_dim=900,
    )

    apo = PAPER_ROOT / "figures/fig_cell_eftu_apo.pdf"
    extract_panel(apo, (0.0, 0.0, 268.0, 166.0), "eftu_apo_land_string.pdf", tags=[(0.0, 0.0, 13.0, 15.0)])
    apo_sa = extract_panel(apo, (0.0, 172.0, 258.5, 297.0), "eftu_apo_states_a.pdf")
    apo_sb = extract_panel(apo, (258.5, 172.0, 486.0, 297.0), "eftu_apo_states_b.pdf")
    compose_atomic("eftu_apo_states_stacked.pdf", 250.0, 240.0, [(apo_sa, (0, 0, 250, 117)), (apo_sb, (8, 121, 242, 240))])
    extract_panel(
        apo,
        (265.0, 0.0, 486.0, 173.5),
        "eftu_apo_disp_train.pdf",
        tags=[(273.0, 0.0, 286.0, 15.0), (273.0, 88.0, 286.0, 104.0)],
    )

    print("3. Extracting EF-Tu Nucleotides (GTP/Phe-tRNA & GDP) atomic panels...")
    gtp = PAPER_ROOT / "figures/fig_cell_eftu_gtp_branch.pdf"
    gdp = PAPER_ROOT / "figures/fig_cell_eftu_gdp_branch.pdf"
    # Phe-tRNA 2D landscape + adiabatic Delta U (side-by-side at ~328 pt width) stacked above Ternary clash/hinge structure!
    trna_2d = extract_panel(gtp, (3.0, 313.0, 173.0, 436.0), "_trna_2d.pdf")
    trna_du = extract_panel(gtp, (328.0, 333.0, 485.0, 447.0), "_trna_du.pdf")
    trna_3d = extract_panel(gtp, (15.0, 467.0, 480.0, 605.5), "_trna_3d.pdf")
    compose_atomic(
        "eftu_gtp_stage.pdf",
        330.0,
        255.0,
        [(trna_2d, (0, 0, 166, 120)), (trna_du, (172, 4, 330, 120)), (trna_3d, (0, 126, 330, 255))],
    )
    for tmp in ("_trna_2d.pdf", "_trna_du.pdf", "_trna_3d.pdf"):
        (OUT_DIR / tmp).unlink(missing_ok=True)

    # GDP landscape + string/Delta U (top-left) stacked above per-residue/training/DSSP (top-right)
    gdp_ls = extract_panel(gdp, (0.0, 0.0, 273.0, 178.0), "_gdp_ls.pdf", tags=[(0.0, 0.0, 14.0, 15.0)])
    gdp_bc = extract_panel(gdp, (273.0, 0.0, 486.0, 178.0), "_gdp_bc.pdf", tags=[(273.0, 0.0, 286.0, 15.0), (273.0, 88.0, 286.0, 104.0)])
    compose_atomic("eftu_gdp_land_dssp.pdf", 260.0, 255.0, [(gdp_ls, (0, 0, 260, 134)), (gdp_bc, (12, 138, 248, 255))])
    (OUT_DIR / "_gdp_ls.pdf").unlink(missing_ok=True)
    (OUT_DIR / "_gdp_bc.pdf").unlink(missing_ok=True)

    # GDP structures + pocket zoom-in boxes split into two large stacked columns (states 1, i, 2 on top; 3, 4 below)
    gdp_p1 = extract_panel(gdp, (0.0, 194.0, 253.0, 428.0), "_gdp_p1.pdf")
    gdp_p2 = extract_panel(gdp, (253.0, 194.0, 486.0, 428.0), "_gdp_p2.pdf")
    compose_atomic("eftu_gdp_poses_stacked.pdf", 260.0, 260.0, [(gdp_p1, (0, 0, 132, 260)), (gdp_p2, (135, 0, 260, 260))])
    (OUT_DIR / "_gdp_p1.pdf").unlink(missing_ok=True)
    (OUT_DIR / "_gdp_p2.pdf").unlink(missing_ok=True)

    print("4. Extracting EF-Tu + GDP + Aurodox atomic panels (1:1 full paper font scale!)...")
    aur = PAPER_ROOT / "figures/fig_cell_eftu_aurodox.pdf"
    aur_br = PAPER_ROOT / "figures/fig_cell_eftu_aurodox_branches.pdf"
    si_diag = PAPER_ROOT / "anc/figures/fig_si_diagnostics.pdf"

    # Split top row into 1:1 2D landscape (`215 x 183 pt`) and 1:1 Path 1 string (`236 x 183 pt`) so labels print at >=10 pt!
    extract_panel(aur, (0.0, 11.8, 222.0, 195.5), "eftu_aur_2d.pdf", tags=[(0.0, 0.0, 260.0, 11.6)])
    extract_panel(aur, (250.0, 11.8, 486.0, 195.5), "eftu_aur_1d.pdf", tags=[(245.0, 0.0, 300.0, 11.6)])
    # Key 2 decisive Path 1 hinge states (state 4: 148 deg cleft swing; state 8: 76 deg domains II-III wedged open) + Path 3 crystal pose 5 (1HA3) at 1.0x paper scale!
    aur_s4 = extract_panel(aur, (0.0, 327.0, 123.0, 439.0), "_aur_s4.pdf")
    aur_s8 = extract_panel(aur, (365.0, 327.0, 486.0, 439.0), "_aur_s8.pdf")
    aur_p3 = extract_panel(aur_br, (245.0, 0.0, 486.0, 124.0), "_aur_p3.pdf", tags=[(245.0, 0.0, 257.0, 15.0)])
    compose_atomic(
        "eftu_aur_hinge_stage.pdf",
        248.0,
        240.0,
        [(aur_s4, (0, 0, 121, 112)), (aur_s8, (127, 0, 248, 112)), (aur_p3, (12, 118, 236, 240))],
    )
    for tmp in ("_aur_s4.pdf", "_aur_s8.pdf", "_aur_p3.pdf"):
        (OUT_DIR / tmp).unlink(missing_ok=True)

    # 3D Chiral volume Xi and C37=C38 torsion phi (side-by-side clean without D/E tags)
    ch_d = extract_panel(si_diag, (0.0, 336.0, 224.0, 472.3), "_ch_d.pdf", tags=[(0.0, 336.0, 18.0, 353.0)])
    ch_e = extract_panel(si_diag, (224.0, 336.0, 468.0, 472.3), "_ch_e.pdf", tags=[(224.0, 336.0, 240.0, 353.0)])
    compose_atomic("eftu_aur_chiral_3d.pdf", 270.0, 92.0, [(ch_d, (0, 0, 132, 92)), (ch_e, (136, 0, 270, 92))])
    (OUT_DIR / "_ch_d.pdf").unlink(missing_ok=True)
    (OUT_DIR / "_ch_e.pdf").unlink(missing_ok=True)

    print("5. Extracting Backup Appendix atomic panels (Chignolin, Src, p38alpha, SI proofs)...")
    extract_panel(PAPER_ROOT / "figures/fig_cell_case_chignolin.pdf", (0, 0, 357.4, 215.3), "bk_chignolin.pdf", tags=[(0, 0, 12, 13)])
    extract_panel(PAPER_ROOT / "figures/fig_cell_case_src.pdf", (0, 0, 486.0, 221.0), "bk_src.pdf", tags=[(0, 0, 12, 13)])
    extract_panel(PAPER_ROOT / "anc/figures/fig_equilibrium_ledger.pdf", (0, 0, 345.6, 209.5), "bk_ledger.pdf")

    p38 = PAPER_ROOT / "figures/fig_cell_p38_two_site.pdf"
    p38_ab = extract_panel(p38, (0.0, 0.0, 357.4, 272.0), "bk_p38_ab.pdf")
    p38_c = extract_panel(p38, (108.0, 272.0, 357.4, 354.6), "bk_p38_c.pdf")
    p38_k = extract_panel(p38, (0.0, 272.0, 108.0, 354.6), "bk_p38_key.pdf")
    compose_atomic("bk_p38_right.pdf", 190.0, 190.0, [(p38_c, (0, 0, 190, 112)), (p38_k, (25, 118, 165, 190))])

    extract_panel(PAPER_ROOT / "anc/figures/fig_cell_p38_rmsf.pdf", (0, 0, 468.0, 249.1), "si_p38_rmsf.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_chignolin_ring.pdf", (0, 0, 468.0, 174.7), "si_chignolin_ring.pdf")
    extract_panel(PAPER_ROOT / "figures/fig_cell_sampling.pdf", (0, 0, 534.6, 410.6), "si_double_well.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_coverage_law.pdf", (0, 0, 468.0, 360.0), "bk_cov_law.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_height_diffusion.pdf", (0, 0, 468.0, 260.0), "bk_height_diff.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_error_walk.pdf", (0, 0, 468.0, 360.0), "bk_error_walk.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_si_state_identification.pdf", (0, 0, 468.0, 490.0), "bk_si_states.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_si_minimum_path.pdf", (0, 0, 468.0, 470.0), "bk_si_strings.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_drag_structures.pdf", (0, 0, 468.0, 340.0), "bk_si_drag.pdf")
    extract_panel(si_diag, (0.0, 6.0, 468.0, 306.0), "bk_diag_abc.pdf", max_dim=480)
    compose_atomic(
        "bk_diag_de_stacked.pdf",
        190.0,
        200.0,
        [
            (extract_panel(si_diag, (0.0, 336.0, 224.0, 472.3), "_bk_d.pdf", max_dim=440), (0, 0, 190, 96)),
            (extract_panel(si_diag, (224.0, 336.0, 468.0, 472.3), "_bk_e.pdf", max_dim=440), (0, 102, 190, 200)),
        ],
    )
    (OUT_DIR / "_bk_d.pdf").unlink(missing_ok=True)
    (OUT_DIR / "_bk_e.pdf").unlink(missing_ok=True)
    extract_panel(PAPER_ROOT / "anc/figures/fig_temperature.pdf", (0, 0, 468.0, 360.0), "bk_sampler_temp.pdf")
    extract_panel(PAPER_ROOT / "anc/figures/fig_equilibrium_column.pdf", (0, 0, 468.0, 240.0), "bk_amaro_temp.pdf")
    extract_panel(aur, (0.0, 195.0, 486.0, 553.0), "bk_aur_hinge9.pdf", max_dim=440)
    extract_panel(aur_br, (0.0, 0.0, 486.0, 417.0), "bk_aur_paths25.pdf", max_dim=440)

    s_prot = PAPER_ROOT / "anc/figures/fig_si_sampling_protocol.pdf"
    extract_panel(s_prot, (0.0, 0.0, 468.0, 380.0), "bk_prot_left.pdf")
    p_fghi = extract_panel(s_prot, (0.0, 412.0, 468.0, 536.0), "_bk_prot_fghi.pdf")
    p_lad = extract_panel(PAPER_ROOT / "anc/figures/fig_si_ladder.pdf", (0, 0, 468.0, 340.0), "_bk_lad.pdf")
    compose_atomic("bk_prot_right.pdf", 220.0, 205.0, [(p_fghi, (0, 0, 220, 66)), (p_lad, (0, 72, 220, 205))])
    (OUT_DIR / "_bk_prot_fghi.pdf").unlink(missing_ok=True)
    (OUT_DIR / "_bk_lad.pdf").unlink(missing_ok=True)

    print("6. Exporting tight-cropped transparent RnP pocket pose PNGs & #FAFAFA-blended segue PNGs...")
    export_cropped_rnp_poses()
    for s_stem in ("s07_16", "s08_8", "s08_5"):
        matches = sorted((TALK_ROOT / "figures/pptx").glob(f"{s_stem}.*"))
        src_im = Image.open(matches[0]).convert("RGB")
        arr = np.array(src_im)
        H_i, W_i, _ = arr.shape
        near_w = (arr[:, :, 0] >= 246) & (arr[:, :, 1] >= 246) & (arr[:, :, 2] >= 246)
        from collections import deque
        vis = np.zeros((H_i, W_i), dtype=bool)
        q: deque[tuple[int, int]] = deque()
        for x in range(W_i):
            for y in (0, H_i - 1):
                if near_w[y, x] and not vis[y, x]:
                    vis[y, x] = True
                    q.append((y, x))
        for y in range(H_i):
            for x in (0, W_i - 1):
                if near_w[y, x] and not vis[y, x]:
                    vis[y, x] = True
                    q.append((y, x))
        while q:
            cy, cx = q.popleft()
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < H_i and 0 <= nx < W_i and not vis[ny, nx] and near_w[ny, nx]:
                    vis[ny, nx] = True
                    q.append((ny, nx))
        arr[vis] = METRO_RGB
        out_im = OUT_DIR / f"{s_stem}_metro.png"
        Image.fromarray(arr, "RGB").save(out_im, optimize=True)
        print(f"  {out_im.name:34s} {out_im.stat().st_size:8,d} B")


if __name__ == "__main__":
    build_all()
