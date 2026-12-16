#!/usr/bin/env python3
"""Generate 1:1 slide-proportioned native `plotting-style-skill` redraws for `tps-cofolding-presentation`.

Every figure is drawn at its exact on-slide dimensions (in inches) with `fig.patch.set_alpha(0.0)` so there is NEVER an
outer `#FFFFFF` box floating on Metropolis `#FAFAFA` (`black!2`), while inner 2D/1D data axes keep crisp `#FFFFFF`
interiors and `CMU Serif` labels print at `9.8-11.5 pt` directly on the slide.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.modules.setdefault("pymupdf.layout", None)
sys.modules.setdefault("pymupdf_layout", None)

SKILL_SCRIPTS = Path("/home/mh7373/.gemini/config/plugins/plotting-style-skill/skills/plotting-style-skill/scripts")
TALK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TALK_ROOT.parents[1]
PAPER_ROOT = REPO_ROOT / "third_party/boltz-tps-paper"
OUT_DIR = TALK_ROOT / "figures/paper_v2"
TECTONIC = Path("/scratch/mh7373/.pixi/envs/tectonic/bin/tectonic")

for p in (SKILL_SCRIPTS, TALK_ROOT / "tools", REPO_ROOT, REPO_ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import audit_figure as af  # noqa: E402
import extract_slide_panels as esp  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.patheffects as pe  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import numpy as np  # noqa: E402
import plotting_style as ps  # noqa: E402
import pymupdf  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from PIL import Image  # noqa: E402


def setup_slide_mpl() -> None:
    _pg = ps.Page(width=2.0, height=1.8, mode="column")
    plt.close(_pg.fig)
    plt.rcParams.update(
        {
            "text.usetex": False,
            "font.family": "serif",
            "font.serif": ["CMU Serif"],
            "mathtext.fontset": "cm",
            "axes.unicode_minus": False,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "figure.facecolor": (1, 1, 1, 0),
            "savefig.facecolor": (1, 1, 1, 0),
            "axes.facecolor": "#ffffff",
            "axes.edgecolor": ps.INK,
            "axes.linewidth": 0.65,
        }
    )


def save_transparent_mpl(fig: plt.Figure, out_name: str, *, tighten: bool = True, pad_pt: float = 1.8) -> Path:
    import io

    out_path = OUT_DIR / out_name
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.patch.set_alpha(0.0)
    buf = io.BytesIO()
    fig.savefig(buf, format="pdf", bbox_inches="tight", pad_inches=0.04, transparent=False, facecolor=(1, 1, 1, 0), dpi=320)
    plt.close(fig)
    doc = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    esp.strip_outer_white_fill(doc)
    if tighten:
        esp.tighten_to_ink(doc, pad_pt=pad_pt)
    esp.optimize_rasters_on_metro(doc, max_dim=480, max_dim_rgba=400)
    doc.save(str(out_path), garbage=4, deflate=True, clean=True)
    rw, rh = doc[0].rect.width, doc[0].rect.height
    doc.close()
    af.fix_pdf_fonts(out_path)
    sz = out_path.stat().st_size
    print(f"  {out_name:34s} {sz:8,d} B ({sz/1024:6.1f} KB)  [{rw:.1f} x {rh:.1f} pt]")
    return out_path


def _trimmed_rgba(png_path: Path, max_px: int = 440) -> np.ndarray:
    im = Image.open(png_path).convert("RGBA")
    arr = np.array(im)
    nz = np.argwhere(arr[:, :, 3] > 10)
    if len(nz) > 0:
        y0, x0 = np.maximum(0, nz.min(axis=0) - 3)
        y1, x1 = np.minimum(np.array(arr.shape[:2]), nz.max(axis=0) + 4)
        arr = arr[y0:y1, x0:x1]
    im2 = Image.fromarray(arr, "RGBA")
    if max(im2.size) > max_px:
        sc = max_px / float(max(im2.size))
        im2 = im2.resize((max(1, int(round(im2.width * sc))), max(1, int(round(im2.height * sc)))), Image.Resampling.LANCZOS)
    return np.array(im2)


def build_cv_3col_cards() -> None:
    """Build 3 matched 1:1 slide-column cards (`2.04 x 2.04 in`) with >=9.6-10.4 pt CMU Serif labels."""
    setup_slide_mpl()
    renders = REPO_ROOT / "outputs/analysis/si_pedagogy_20261129/cv_definitions/renders"

    # --- Column 1: Protein CVs (Src loop RMSD after core alignment; chignolin backbone distances; EF-Tu R_g) ---
    from matplotlib.patches import Circle
    from scripts.paper.si_figures import cv_definitions as CD

    shots = json.loads((renders / "render.json").read_text())
    halo_w = [pe.withStroke(linewidth=2.4, foreground="white")]

    def _render_ax(ax, key):
        """Full render on pixel axes (so projected atoms land on it), cropped to its ink."""
        sh = shots[key]
        im = np.array(Image.open(sh["png"]).convert("RGBA"))
        Hp, Wp = im.shape[:2]
        ax.imshow(im, extent=(0, Wp, Hp, 0), interpolation="lanczos")
        nz = np.argwhere(im[:, :, 3] > 10)
        (y0, x0), (y1, x1) = nz.min(0), nz.max(0)
        ax.axis("off")
        return sh, (x0, x1, y0, y1)

    fig = plt.figure(figsize=(2.04, 2.42))
    ax_sup = fig.add_axes([0.00, 0.555, 0.47, 0.375])
    ax_zm = fig.add_axes([0.52, 0.555, 0.46, 0.375])
    ax_sup.axis("off")
    ax_sup.imshow(_trimmed_rgba(renders / "src_sup_full.png", 400))
    ax_zm.imshow(_trimmed_rgba(renders / "src_zoom_full.png", 400))
    ax_zm.set_xticks([])
    ax_zm.set_yticks([])
    for sp in ax_zm.spines.values():
        sp.set_linewidth(0.6)
        sp.set_edgecolor("#666666")
    fig.text(0.235, 0.955, "align core", fontsize=9.6, color="#3d6b4f", ha="center", va="bottom")
    fig.text(0.75, 0.955, r"loop RMSD $7.8$ Å", fontsize=9.6, color="#946c00", ha="center", va="bottom")

    # chignolin: the two backbone distances that are the CVs, dashed, atoms named.
    # The hairpin is tall and narrow, so it is turned on its side to fill the slot; labels go above and below.
    C = CD.calc_chignolin()["S1"]
    ax_ch = fig.add_axes([0.00, 0.075, 0.55, 0.445])
    sh = shots["chig_S1"]
    im = np.array(Image.open(sh["png"]).convert("RGBA"))
    Wp = im.shape[1]
    imr = np.rot90(im)  # counter-clockwise: (x, y) -> (y, Wp - 1 - x)
    Hr, Wr = imr.shape[:2]
    ax_ch.imshow(imr, extent=(0, Wr, Hr, 0), interpolation="lanczos")
    ax_ch.axis("off")
    nz = np.argwhere(imr[:, :, 3] > 10)
    (y0, x0), (y1, x1) = nz.min(0), nz.max(0)
    P0 = {n: CD.proj(sh, CD.moved(sh, C[n]))[0] for n in ("N3", "O7", "O8")}
    P = {n: np.array([v[1], Wp - 1 - v[0]]) for n, v in P0.items()}
    for n, col in (("O7", "#2f6f9f"), ("O8", "#b3401e")):
        ax_ch.plot([P["N3"][0], P[n][0]], [P["N3"][1], P[n][1]], color="white", lw=3.6, solid_capstyle="round", zorder=4)
        ax_ch.plot([P["N3"][0], P[n][0]], [P["N3"][1], P[n][1]], color=col, lw=1.6, ls=(0, (2.4, 1.6)), zorder=5)
    for n in P:
        ax_ch.plot(*P[n], "o", ms=3.6, mfc="white", mec=ps.INK, mew=0.9, zorder=6)
    padv = 0.62 * (y1 - y0)
    ax_ch.set_xlim(x0 - 10, x1 + 10)
    ax_ch.set_ylim(y1 + padv, y0 - padv)
    ax_ch.set_aspect("equal")
    lab = dict(fontsize=8.6, zorder=9, path_effects=halo_w, annotation_clip=False,
               arrowprops=dict(arrowstyle="-", color="0.45", lw=0.5, shrinkA=1.0, shrinkB=2.5))
    top, bot = y0 - 0.40 * padv, y1 + 0.40 * padv
    ax_ch.annotate("Asp3 N", xy=P["N3"], xytext=(P["N3"][0], bot), ha="center", va="center", color=ps.INK, **lab)
    ax_ch.annotate("Gly7 O", xy=P["O7"], xytext=(P["O7"][0] - 30, top), ha="center", va="center", color="#2f6f9f", **lab)
    ax_ch.annotate("Thr8 O", xy=P["O8"], xytext=(P["O8"][0] + 150, top), ha="center", va="center", color="#b3401e", **lab)
    fig.text(0.275, 0.005, r"distances $d_{ab}$", fontsize=9.6, color=ps.INK, ha="center", va="bottom")

    # EF-Tu: R_g as a dashed circle with a translucent grey disc on top of the structure
    E = CD.calc_eftu()["S1"]
    ax_ef = fig.add_axes([0.59, 0.075, 0.41, 0.445])
    sh, (x0, x1, y0, y1) = _render_ax(ax_ef, "eftu_S1")
    cen = CD.proj(sh, CD.moved(sh, E["centroid"]))[0]
    rad = E["rg"] * CD.scale_of(sh)
    ax_ef.add_patch(Circle(cen, rad, fc="0.55", ec="none", alpha=0.38, zorder=4))
    ax_ef.add_patch(Circle(cen, rad, fill=False, ec=ps.INK, lw=1.2, ls=(0, (3.2, 1.8)), zorder=5))
    ang = np.radians(-35.0)
    tip = (cen[0] + rad * np.cos(ang), cen[1] + rad * np.sin(ang))
    ax_ef.annotate("", xy=tip, xytext=cen, zorder=6,
                   arrowprops=dict(arrowstyle="-|>", color=ps.INK, lw=1.0, mutation_scale=7, shrinkA=0, shrinkB=0))
    ax_ef.plot(*cen, "o", ms=3.4, mfc="white", mec=ps.INK, mew=0.9, zorder=7)
    m = max(x1 - x0, y1 - y0) * 0.04
    lo_x, hi_x = min(x0, cen[0] - rad) - m, max(x1, cen[0] + rad) + m
    lo_y, hi_y = min(y0, cen[1] - rad) - m, max(y1, cen[1] + rad) + m
    ax_ef.set_xlim(lo_x, hi_x)
    ax_ef.set_ylim(hi_y, lo_y)
    ax_ef.set_aspect("equal")
    fig.text(0.795, 0.005, r"size $R_g$", fontsize=9.6, color=ps.INK, ha="center", va="bottom")
    save_transparent_mpl(fig, "cv_col1_protein.pdf", tighten=True)

    # --- Column 2: Ligand & Pocket CVs (MAP2K1-FZC pose & pocket distance + SB203580 soft-min & switching N_c) ---
    fig = plt.figure(figsize=(2.04, 2.04))
    ax_mk = fig.add_axes([0.02, 0.45, 0.47, 0.49])
    ax_p3 = fig.add_axes([0.52, 0.45, 0.46, 0.49])
    for a in (ax_mk, ax_p3):
        a.set_xticks([])
        a.set_yticks([])
        for sp in a.spines.values():
            sp.set_linewidth(0.6)
            sp.set_edgecolor("#666666")
    ax_mk.imshow(_trimmed_rgba(renders / "mek_zoom_full.png", 400))
    ax_mk.set_title("pose in pocket", fontsize=9.6, color="#2b4468", pad=2.5)
    ax_p3.imshow(_trimmed_rgba(renders / "sb2_full.png", 360))
    ax_p3.set_title("flips ignored", fontsize=9.6, color="#946c00", pad=2.5)

    ax_nc = fig.add_axes([0.23, 0.14, 0.72, 0.24])
    r = np.linspace(1.8, 5.5, 160)
    u = r / 3.5
    sw = np.where(np.abs(u - 1.0) < 1e-4, 0.5, (1.0 - u**6) / (1.0 - u**12))
    ax_nc.plot(r, sw, color="#3d6b4f", lw=1.55)
    ax_nc.axvline(3.5, color=ps.GREY, lw=0.75, ls=":")
    ax_nc.fill_between(r, 0, sw, color="#3d6b4f", alpha=0.13)
    ax_nc.set_xlim(1.8, 5.5)
    ax_nc.set_ylim(0, 1.08)
    ax_nc.set_xticks([2.0, 3.5, 5.0])
    ax_nc.set_yticks([0, 1])
    ps.tidy(ax_nc, "atom distance (Å)", "contact")
    ax_nc.xaxis.label.set_size(9.8)
    ax_nc.yaxis.label.set_size(9.8)
    ax_nc.tick_params(labelsize=9.2, pad=1.6)
    ax_nc.text(3.62, 0.62, "3.5 Å", fontsize=9.0, color=ps.NOTE_MUTED)
    save_transparent_mpl(fig, "cv_col2_ligand.pdf", tighten=True)

    # --- Column 3: Dynamic SuCOS(x) Schematic + Gaussian Pharmacophore Kernel ---
    fig = plt.figure(figsize=(2.04, 2.04))
    ax_s = fig.add_axes([0.02, 0.45, 0.96, 0.51])
    ax_s.set_xlim(-1.68, 1.88)
    ax_s.set_ylim(-1.08, 1.15)
    ax_s.axis("off")
    th = np.linspace(0, 2 * np.pi, 200)
    xk, yk = -0.24 + 1.00 * np.cos(th), 0.04 + 0.58 * np.sin(th)
    xx, yx = 0.26 + 0.96 * np.cos(th), -0.04 + 0.56 * np.sin(th)
    ax_s.fill(xk, yk, color="#2f6f9f", alpha=0.16, zorder=1)
    ax_s.plot(xk, yk, color="#2f6f9f", lw=1.45, ls="--", zorder=3)
    ax_s.fill(xx, yx, color="#ddb53b", alpha=0.25, zorder=2)
    ax_s.plot(xx, yx, color="#946c00", lw=1.55, zorder=4)
    feats_k = [(-0.55, 0.18), (0.10, -0.20), (0.46, 0.24)]
    feats_x = [(-0.30, 0.08), (0.28, -0.16), (0.84, 0.12)]
    for (kx, ky), (px, py) in zip(feats_k, feats_x):
        ax_s.plot([kx, px], [ky, py], color=ps.INK, lw=0.9, zorder=5)
        ax_s.scatter([kx], [ky], s=26, color="#2f6f9f", edgecolors="white", linewidths=0.55, zorder=6)
        ax_s.scatter([px], [py], s=26, color="#b57a00", edgecolors="white", linewidths=0.55, zorder=6)
    ax_s.text(-1.62, 0.84, "nearest training ligand", color="#2f6f9f", fontsize=9.4)
    ax_s.text(0.10, -0.96, "sampled pose", color="#946c00", fontsize=9.4)

    ax_k = fig.add_axes([0.23, 0.14, 0.72, 0.24])
    d = np.linspace(0, 3.0, 150)
    ax_k.plot(d, np.exp(-(d**2)), color="#5b2a86", lw=1.55)
    ax_k.axvline(2.5, color=ps.GREY, lw=0.75, ls=":")
    ax_k.fill_between(d[d <= 2.5], 0, np.exp(-(d[d <= 2.5] ** 2)), color="#5b2a86", alpha=0.13)
    ax_k.set_xlim(0, 3.0)
    ax_k.set_ylim(0, 1.08)
    ax_k.set_xticks([0, 1, 2, 3])
    ax_k.set_yticks([0, 1])
    ps.tidy(ax_k, "feature distance (Å)", "match")
    ax_k.xaxis.label.set_size(9.8)
    ax_k.yaxis.label.set_size(9.8)
    ax_k.tick_params(labelsize=9.2, pad=1.6)
    ax_k.text(2.40, 0.56, "2.5 Å", fontsize=9.0, color=ps.NOTE_MUTED, ha="right")
    save_transparent_mpl(fig, "cv_col3_sucos.pdf", tighten=True)


def build_pathway_3col_cards() -> None:
    """Redraw all 3 Pathway Validation cards NATIVELY at 1:1 slide column size (`2.04 x 2.04 in`, >=9.6-10.4 pt CMU Serif)!"""
    import pickle

    setup_slide_mpl()
    from scripts.paper import case_figure_draw as C
    from scripts.paper.si_figures import mapping_pedagogy as MP
    from scripts.paper.si_figures import states_and_paths as SAP

    cdir = REPO_ROOT / "outputs/analysis/si_pedagogy_20261129/states_and_paths/cache"
    RL = pickle.loads((cdir / "real.pkl").read_bytes())
    xcr, ycr, Fd, lims = SAP.real_view(RL, C)
    doc, Ri = RL["doc"], RL["iid"]
    halo = [pe.withStroke(linewidth=2.0, foreground="white")]

    # --- Col 1: Consensus Watershed Basins (MAP2K1 2D watershed minima + 1D flooding depth test) ---
    fig1 = plt.figure(figsize=(2.04, 2.08))
    ax_top = fig1.add_axes([0.23, 0.61, 0.65, 0.35])
    SAP.draw_surface(ax_top, xcr, ycr, Fd, C.CAP, 2.0)
    rj = sorted(Ri["rejected"], key=lambda r: r["F"])
    for r in rj:
        SAP.cross(ax_top, *r["xy"], C.TS_RED)
    for s in doc["states"]:
        C.glyph(ax_top, s["xy"][0], s["xy"][1], "state", str(s["id"]), size=9.2)
    ax_top.set_xlim(*lims[0])
    ax_top.set_ylim(*lims[1])
    ax_top.set_xticks([0.5, 1.0, 1.5])
    ax_top.set_yticks([0.7, 1.0])
    ps.tidy(ax_top, r"$s_1$ (Å)", r"$s_2$ (Å)")
    ax_top.xaxis.label.set_size(9.6)
    ax_top.yaxis.label.set_size(9.6)
    ax_top.tick_params(labelsize=9.0, pad=1.4)

    ax_bot = fig1.add_axes([0.23, 0.11, 0.72, 0.27])
    xl = np.linspace(-1.4, 1.65, 220)
    fl = 1.65 * (xl**2 - 1.0) ** 2 + 0.55 * (xl + 0.55) + 0.22 * np.exp(-((xl + 0.35) / 0.18) ** 2)
    fl = fl - fl.min()
    # Left deep well (1), shallow ripple (fail), right deep well (2, pass)
    mask_r = (xl >= 0.28) & (xl <= 1.33)
    lvl_r = float(fl[(xl > -0.2) & (xl < 0.4)].max())
    ax_bot.fill_between(xl, fl, lvl_r, where=mask_r & (fl < lvl_r), color="#9fc5d8", alpha=0.65, lw=0)
    ax_bot.plot([0.05, 1.32], [lvl_r, lvl_r], color="#2f6f9f", lw=0.8, ls="--")
    ax_bot.plot(xl, fl, color=ps.INK, lw=1.45)
    idx2 = int(np.argmin(fl[xl > 0.5]) + np.sum(xl <= 0.5))
    x2, f2 = float(xl[idx2]), float(fl[idx2])
    ax_bot.annotate("", xy=(x2, lvl_r), xytext=(x2, f2), arrowprops=dict(arrowstyle="<|-|>", color=ps.INK, lw=1.0, mutation_scale=7))
    ax_bot.text(x2 + 0.09, 0.5 * (f2 + lvl_r), r"$D$", fontsize=9.6, color=ps.INK, va="center", path_effects=halo)
    C.glyph(ax_bot, float(xl[np.argmin(fl)]), 0.45, "state", "1", size=8.8)
    C.glyph(ax_bot, x2 - 0.40, f2 + 0.10, "state", "2", size=8.8)
    ax_bot.set_xlim(-1.45, 1.68)
    ax_bot.set_ylim(-0.2, 4.2)
    ax_bot.set_xticks([])
    ax_bot.set_yticks([0, 2, 4])
    ps.tidy(ax_bot, "along the landscape", r"$F_\theta$")
    ax_bot.xaxis.label.set_size(9.6)
    ax_bot.yaxis.label.set_size(9.8)
    ax_bot.tick_params(labelsize=9.0, pad=1.5)
    save_transparent_mpl(fig1, "path_col1_watershed.pdf", tighten=True)

    # --- Col 2: Minimum-F_theta Strings (MAP2K1 2D string + 1D profile & saddle curvature test) ---
    fig2 = plt.figure(figsize=(2.04, 2.08))
    ax_g = fig2.add_axes([0.23, 0.61, 0.65, 0.35])
    SAP.draw_surface(ax_g, xcr, ycr, Fd, C.CAP, 2.0)
    er = doc["edges"][0]
    Er = RL["strings"]["edges"][(er["from"], er["to"])]
    tr_ = Er["cls"]["transition_states"][0]
    SAP.string_line(ax_g, np.array(er["string_xy"]), ps.INK, lw=1.45)
    sxy = np.array(er["string_xy"])
    for x in er["transition_states"]:
        k = int(np.argmin(np.linalg.norm(sxy - np.array(x["xy"]), axis=1)))
        t = sxy[min(k + 1, len(sxy) - 1)] - sxy[max(k - 1, 0)]
        t = t / np.linalg.norm(t)
        nrm = np.array([-t[1], t[0]]) * 0.055
        ax_g.plot([x["xy"][0] - nrm[0], x["xy"][0] + nrm[0]], [x["xy"][1] - nrm[1], x["xy"][1] + nrm[1]], color=C.TS_RED, lw=1.6, zorder=7, solid_capstyle="butt")
        ax_g.text(x["xy"][0] + 1.9 * nrm[0], x["xy"][1] + 1.9 * nrm[1], r"$\ddagger$", color=C.TS_RED, fontsize=9.6, ha="center", va="center", zorder=8, path_effects=halo)
    for st_ in doc["states"]:
        C.glyph(ax_g, st_["xy"][0], st_["xy"][1], "state", str(st_["id"]), size=9.2)
    ax_g.set_xlim(*lims[0])
    ax_g.set_ylim(*lims[1])
    ax_g.set_xticks([0.5, 1.0, 1.5])
    ax_g.set_yticks([0.7, 1.0])
    ps.tidy(ax_g, r"$s_1$ (Å)", r"$s_2$ (Å)")
    ax_g.xaxis.label.set_size(9.6)
    ax_g.yaxis.label.set_size(9.6)
    ax_g.tick_params(labelsize=9.0, pad=1.4)

    ax_h = fig2.add_axes([0.23, 0.12, 0.72, 0.27])
    sr, Fr = np.array(er["s"]), np.array(er["F"])
    ax_h.plot(sr, Fr, color=ps.INK, lw=1.5, zorder=3)
    C.glyph(ax_h, 0.0, Fr[0], "state", "1", size=8.8)
    C.glyph(ax_h, 1.0, Fr[-1], "state", "2", size=8.8)
    C.glyph(ax_h, tr_["s"], tr_["F_string"] + 0.78, "ts", size=9.0, box=False)
    ax_h.text(0.54, 0.85, "saddle", fontsize=9.0, color=C.TS_RED, ha="center", path_effects=halo)
    ax_h.set_xlim(-0.08, 1.08)
    ax_h.set_ylim(-0.8, 6.4)
    ax_h.set_xticks([0, 0.5, 1.0])
    ax_h.set_xticklabels(["0", "0.5", "1"])
    ax_h.set_yticks([0, 2, 4])
    ps.tidy(ax_h, "position along path", r"$F_\theta$")
    ax_h.xaxis.label.set_size(9.6)
    ax_h.yaxis.label.set_size(9.8)
    ax_h.tick_params(labelsize=9.0, pad=1.5)
    save_transparent_mpl(fig2, "path_col2_string.pdf", tighten=True)

    # --- Col 3: Adiabatic Mapping (exact 2D augmented-Lagrangian drag & lower-envelope sweeps from mapping_pedagogy.py) ---
    pts = np.linspace(-1.2, 1.2, 49)
    q_f, lam_f = MP.walk(pts, (-1.2, -1.1))
    q_b, lam_b = MP.walk(pts[::-1], (1.2, 1.1))
    q_b, lam_b = q_b[::-1], lam_b[::-1]
    Uf, Ub = np.array([MP.U(q) for q in q_f]), np.array([MP.U(q) for q in q_b])
    q_r, lam_r = MP.walk(pts[::-1], q_f[-1])
    q_r, lam_r = q_r[::-1], lam_r[::-1]
    Ur = np.array([MP.U(q) for q in q_r])
    keep = Ur < Uf
    q_k, lam_k = np.where(keep[:, None], q_r, q_f), np.where(keep, lam_r, lam_f)
    q_s, _, _ = MP.sweeps(pts, q_k, lam_k)
    Us = np.array([MP.U(q) for q in q_s])

    fig3 = plt.figure(figsize=(2.04, 2.22))
    ax_m1 = fig3.add_axes([0.23, 0.63, 0.72, 0.33])
    gx, gy = np.meshgrid(np.linspace(-1.55, 1.55, 161), np.linspace(-1.75, 1.75, 141))
    Z = (gy * gy - 1.0) ** 2 + 0.5 * (gy - gx) ** 2
    cf = ax_m1.contourf(gx, gy, Z, levels=np.linspace(0, 4, 15), cmap="Greys", alpha=0.50, extend="max")
    for coll in getattr(cf, "collections", [cf]):
        coll.set_rasterized(True)
    ax_m1.contour(gx, gy, Z, levels=np.linspace(0, 4, 9), colors="#777777", linewidths=0.45)
    for sk in (-1.0, 0.0, 1.0):
        ax_m1.axvline(sk, color=ps.INK, lw=0.6, ls=(0, (1.2, 1.6)))
    ax_m1.plot(q_f[:, 0], q_f[:, 1], color=MP.FWD, lw=1.45, zorder=4)
    ax_m1.plot(q_b[:, 0], q_b[:, 1], color=MP.BWD, lw=1.45, zorder=4)
    ax_m1.set_xlim(-1.55, 1.55)
    ax_m1.set_ylim(-1.75, 1.75)
    ax_m1.set_xticks([-1, 0, 1])
    ax_m1.set_yticks([-1, 0, 1])
    ps.tidy(ax_m1, "pulled coordinate", "other coords.")
    ax_m1.xaxis.label.set_size(9.4)
    ax_m1.yaxis.label.set_size(9.4)
    ax_m1.tick_params(labelsize=8.8, pad=1.3)

    ax_m2 = fig3.add_axes([0.23, 0.115, 0.72, 0.235])
    ax_m2.plot(pts, Uf - Uf[0], color=MP.FWD, lw=1.35, label="forward")
    ax_m2.plot(pts, Ub - Uf[0], color=MP.BWD, lw=1.35, label="backward")
    ax_m2.plot(pts, Us - Us[0], color=MP.LOW, lw=1.45, ls=(0, (3.5, 1.6)), label="lowest")
    ax_m2.set_xlim(-1.25, 1.25)
    ax_m2.set_ylim(-0.15, 1.85)
    ax_m2.set_xticks([-1, 0, 1])
    ax_m2.set_yticks([0, 1])
    ps.tidy(ax_m2, "position along path", r"$\Delta U$")
    ax_m2.xaxis.label.set_size(9.6)
    ax_m2.yaxis.label.set_size(9.8)
    ax_m2.tick_params(labelsize=9.0, pad=1.5)
    ax_m2.legend(loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3, frameon=False, fontsize=8.6, handlelength=1.1, columnspacing=0.55, handletextpad=0.3)
    save_transparent_mpl(fig3, "path_col3_adiabatic.pdf", tighten=True)


def build_tradeoff_3col() -> None:
    """Redraw Figure 3 (Exploration, Exploitation, Pareto front) natively at 1:1 slide column proportions (`11 pt` labels)."""
    import warnings

    setup_slide_mpl()
    from scripts.progress_report import paper_results as PR
    from scripts.progress_report.frontier_absolute import at

    D = {t: json.loads((PR.AGN / f"{t}.json").read_text()) for t in PR.AGN_TARGETS if (PR.AGN / f"{t}.json").is_file()}
    grid = np.geomspace(1, 3000, 100)
    th = PR._theory_curves(D, grid)
    halo = [pe.withStroke(linewidth=2.2, foreground="white")]

    # Shared top 5-method legend strip (`5.6 x 0.28 in`, transparent background)
    fig_leg = plt.figure(figsize=(5.60, 0.28))
    ax_l = fig_leg.add_axes([0, 0, 1, 1])
    ax_l.axis("off")
    handles = [plt.Line2D([0], [0], color=PR.MCOL[m], lw=1.9, label=PR.MNAME[m]) for m in PR.METHODS]
    ax_l.legend(handles=handles, loc="center", ncol=5, frameon=False, fontsize=9.8, handlelength=1.6, columnspacing=1.25, handletextpad=0.45)
    save_transparent_mpl(fig_leg, "tradeoff_legend.pdf", tighten=True, pad_pt=1.0)

    meds, errs = {}, {}
    iqrs: dict[str, dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]] = {"coverage": {}, "error": {}}
    for key, log in (("coverage", False), ("error", True)):
        for m in PR.METHODS:
            Y = np.array([PR._agn_at(d["cells"][m], key, grid, log) for d in D.values() if m in d["cells"]])
            ok = np.isfinite(Y).all(0)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                q1, med, q3 = (np.nanpercentile(Y, q, axis=0) for q in (25, 50, 75))
            iqrs[key][m] = (q1, med, q3, ok)
            (meds if key == "coverage" else errs)[m] = np.where(ok, med, np.nan)

    # --- Panel A: Exploration Coverage C(t) ---
    fig_a = plt.figure(figsize=(1.96, 1.66))
    ax = fig_a.add_axes([0.27, 0.23, 0.70, 0.73])
    for m in PR.METHODS:
        q1, med, q3, ok = iqrs["coverage"][m]
        ax.fill_between(grid[ok], q1[ok], q3[ok], color=PR.MCOL[m], alpha=0.13, lw=0)
        ax.plot(grid[ok], med[ok], color=PR.MCOL[m], lw=1.35)
        if m == "iid" and "iid" in th.get("coverage", {}):
            y_th = th["coverage"]["iid"]
            ax.plot(grid[ok], y_th[ok], color=PR.MCOL["iid"], lw=1.7, ls=(0, (3, 1.5)), zorder=6)
    xs_fit = grid[(grid >= 30) & (grid <= 300)]
    ys_f = np.array([np.interp(np.log(xs_fit), np.log(grid), meds[m]) for m in PR.METHODS if m != "iid"])
    keep = np.isfinite(ys_f).all(0)
    lx = np.tile(np.log(xs_fit[keep]), ys_f.shape[0])
    ly = np.log(ys_f[:, keep]).ravel()
    a_fit = float(np.exp(np.mean(ly - 0.5 * lx)))
    xs_draw = np.geomspace(20, 600, 60)
    ax.plot(xs_draw, a_fit * xs_draw**0.5, color="0.1", lw=1.7, ls=(0, (4, 2)), zorder=7)
    ax.axvline(PR.AGN_BUDGET, color="0.55", lw=0.65, ls=(0, (3, 2)), zorder=0)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(3, 2000)
    ax.set_ylim(0.025, 1.08)
    ax.set_yticks([0.05, 0.1, 0.2, 0.5, 1.0])
    ax.set_yticklabels(["0.05", "0.1", "0.2", "0.5", "1"])
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ps.tidy(ax, r"round equivalents $t$", r"coverage $C$")
    ax.xaxis.label.set_size(10.0)
    ax.yaxis.label.set_size(10.0)
    ax.tick_params(labelsize=8.8, pad=1.8)
    ax.text(56.0, 0.39, r"$\propto t^{d_s/4}$", fontsize=10.2, color="0.1", ha="right", va="bottom", zorder=8, path_effects=halo)
    ax.text(900.0, 0.048, r"$\propto (\ln t)^{d_s/2}$", fontsize=9.5, color=PR.MCOL["iid"], ha="right", va="top", zorder=8, path_effects=halo)
    save_transparent_mpl(fig_a, "tradeoff_colA.pdf", tighten=True)

    # --- Panel B: Exploitation Error eps(t) ---
    fig_b = plt.figure(figsize=(1.96, 1.66))
    ax = fig_b.add_axes([0.28, 0.23, 0.69, 0.73])
    for m in PR.METHODS:
        q1, med, q3, ok = iqrs["error"][m]
        ax.fill_between(grid[ok], q1[ok], q3[ok], color=PR.MCOL[m], alpha=0.13, lw=0)
        ax.plot(grid[ok], med[ok], color=PR.MCOL[m], lw=1.35)
    xs_fit_e = grid[(grid >= 30) & (grid <= 2000)]
    ys_e = np.array([np.interp(np.log(xs_fit_e), np.log(grid), errs[m]) for m in PR.METHODS])
    keep_e = np.isfinite(ys_e).all(0) & (ys_e > 0).all(0)
    b_fit = float(np.exp(np.mean(np.log(ys_e[:, keep_e]) + 0.5 * np.log(xs_fit_e[keep_e]))))
    xs_de = np.geomspace(5, 2000, 60)
    ax.plot(xs_de, b_fit / np.sqrt(xs_de), color="0.1", lw=1.7, ls=(0, (4, 2)), zorder=7)
    ax.axvline(PR.AGN_BUDGET, color="0.55", lw=0.65, ls=(0, (3, 2)), zorder=0)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(3, 2000)
    ax.set_ylim(0.003, 8.0)
    ps.tidy(ax, r"round equivalents $t$", r"exploitation error $\varepsilon$")
    ax.xaxis.label.set_size(10.0)
    ax.yaxis.label.set_size(10.0)
    ax.tick_params(labelsize=8.8, pad=1.8)
    ax.text(4.3, 0.030, r"$\propto t^{-1/2}$", fontsize=10.2, color="0.1", ha="left", va="top", zorder=8, path_effects=halo)
    save_transparent_mpl(fig_b, "tradeoff_colB.pdf", tighten=True)

    # --- Panel C: Pareto Front at t = 1,000 ---
    fig_c = plt.figure(figsize=(1.96, 1.66))
    ax = fig_c.add_axes([0.27, 0.23, 0.70, 0.73])
    X0_, X1_, Y0_, Y1_ = (0.0, 1.18, -0.012, 0.25)
    pts = {}
    for m in PR.MNAME:
        rows = [
            (at(d["cells"][m], "coverage", PR.AGN_BUDGET), at(d["cells"][m], "error", PR.AGN_BUDGET))
            for d in D.values()
            if m in d["cells"]
        ]
        rows = [r for r in rows if r[0] is not None and r[1] is not None and r[1] > 0]
        if rows:
            pts[m] = np.array(rows)
    med_c = {m: (float(np.median(P[:, 0])), float(np.median(P[:, 1]))) for m, P in pts.items()}
    front = sorted(
        (p for m, p in med_c.items() if not any(q[0] >= p[0] and q[1] <= p[1] and q != p for k, q in med_c.items() if k != m)),
        key=lambda p: p[0],
    )
    for m, P in pts.items():
        q25, q75 = np.percentile(P, 25, axis=0), np.percentile(P, 75, axis=0)
        mx, me = med_c[m]
        ax.scatter(P[:, 0], P[:, 1], s=32, color=PR.MCOL[m], alpha=0.36, lw=0, zorder=2)
        ax.errorbar(
            [mx],
            [me],
            xerr=[[mx - q25[0]], [q75[0] - mx]],
            yerr=[[me - q25[1]], [q75[1] - me]],
            fmt="none",
            ecolor=PR.MCOL[m],
            elinewidth=1.05,
            capsize=2.2,
            capthick=1.0,
            zorder=5,
        )
        ax.scatter([mx], [me], s=34, marker="D", color=PR.MCOL[m], edgecolor=ps.INK, lw=0.6, zorder=6)
    xs_f2, ys_f2 = [X0_], [front[0][1]]
    for i, (fx, _fy) in enumerate(front):
        xs_f2 += [fx, fx]
        ys_f2 += [ys_f2[-1], front[i + 1][1] if i + 1 < len(front) else Y1_]
    ax.fill_between(xs_f2, ys_f2, Y1_, color="#e9ebe6", lw=0, zorder=0)
    ax.plot(xs_f2, ys_f2, color=ps.INK, lw=1.1, ls=(0, (3, 1.5)), zorder=4.5)
    ax.set_xlim(X0_, X1_)
    ax.set_ylim(Y1_, Y0_)
    ax.set_xticks([0, 0.5, 1.0])
    ax.set_xticklabels(["0", "0.5", "1"])
    ax.set_yticks([0.0, 0.1, 0.2])
    ax.set_yticklabels(["0", "0.1", "0.2"])
    ps.tidy(ax, r"coverage $C$ at $t=1{,}000$", r"exploitation error $\varepsilon$")
    ax.xaxis.label.set_size(10.0)
    ax.yaxis.label.set_size(10.0)
    ax.tick_params(labelsize=8.8, pad=1.8)
    ax.annotate(
        "better",
        xy=(0.60, 0.94),
        xytext=(0.40, 0.83),
        xycoords="axes fraction",
        fontsize=8.6,
        color="0.35",
        ha="center",
        va="center",
        arrowprops=dict(arrowstyle="-|>", color="0.45", lw=0.8, shrinkA=1.5, shrinkB=0),
    )
    save_transparent_mpl(fig_c, "tradeoff_colC.pdf", tighten=True)


def build_eftu_accuracy_slide() -> None:
    """Redraw EF-Tu 5-complex RMSD accuracy bar chart at 1:1 half-slide proportions (`3.25 x 2.05 in`)."""
    setup_slide_mpl()
    acc = json.loads((REPO_ROOT / "outputs/analysis/eftu_expanded_20261101/accuracy_iid.json").read_text())
    order = [
        ("eftu_apo", "apo\n(1EXM)"),
        ("eftu_gnp", "GppNHp\n(1EXM)"),
        ("eftu_ternary", "+ tRNA\n(1TTT)"),
        ("eftu_gdp", "GDP\n(1TUI)"),
        ("eftu_aurodox", "GDP+aur.\n(1HA3)"),
    ]
    metric_defs = [
        ("fold of domain I", "dom. I", "#ddb53b"),
        ("fold of domain II", "dom. II", "#8ab88f"),
        ("fold of domain III", "dom. III", "#548c62"),
        ("switch I", "switch I", "#5b79a8"),
        ("domain arrangement", "I vs II-III", "#26332a"),
        ("nucleotide pose", "nucleotide", "#84589f"),
        ("tRNA pose", "tRNA", "#7c94cc"),
        ("aurodox pose", "aurodox", "#8a6116"),
    ]
    fig = plt.figure(figsize=(3.35, 2.45))
    ax = fig.add_axes([0.16, 0.19, 0.82, 0.59])
    ax.axhline(1.0, color=ps.GREY, lw=0.7, ls="--", zorder=1)

    used_handles = {}
    for gi, (key, _) in enumerate(order):
        m_dict = acc[key]["metrics"]
        present = [(mk, ml, mc) for mk, ml, mc in metric_defs if mk in m_dict]
        n_b = len(present)
        bw = min(0.115, 0.72 / max(n_b, 1))
        x_start = gi - 0.5 * (n_b - 1) * (bw + 0.012)
        for bi, (mk, ml, mc) in enumerate(present):
            q10, med, q90 = m_dict[mk]
            xb = x_start + bi * (bw + 0.012)
            alpha = 0.50 if key == "eftu_apo" else 0.94
            h_bar = ax.bar(xb, med, width=bw, bottom=0.0, color=mc, alpha=alpha, zorder=3)
            if ml not in used_handles and key != "eftu_apo":
                used_handles[ml] = h_bar[0]
            ax.plot([xb, xb], [q10, q90], color=ps.INK, lw=0.7, zorder=4)
            if key == "eftu_gdp" and mk == "domain arrangement":
                ax.text(xb, q90 * 1.18, f"{med:.1f}", ha="center", va="bottom", fontsize=8.8, color="#b3261e", fontweight="bold")
            elif key == "eftu_gdp" and mk == "switch I":
                ax.text(xb - 0.05, q90 * 1.15, f"{med:.1f}", ha="right", va="bottom", fontsize=8.4, color="#b3261e")
            elif key == "eftu_aurodox" and mk == "aurodox pose":
                ax.text(xb, q90 * 1.18, f"{med:.1f}", ha="center", va="bottom", fontsize=8.8, color="#b3261e", fontweight="bold")
            elif key == "eftu_ternary" and mk == "tRNA pose":
                ax.text(xb, q90 * 1.18, f"{med:.1f}", ha="center", va="bottom", fontsize=8.4, color="#b3261e")

    ax.set_yscale("log")
    ax.set_xlim(-0.58, len(order) - 0.42)
    ax.set_ylim(0.1, 420.0)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([lbl for _, lbl in order], fontsize=8.1)
    ax.set_yticks([0.1, 1, 10, 100])
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ps.tidy(ax, None, "RMSD to crystal (Å)")
    ax.yaxis.label.set_size(10.2)
    ax.tick_params(axis="y", labelsize=9.2, pad=1.6)
    ax.tick_params(axis="x", length=0, pad=3.2)
    ax.text(3.02, 185.0, "closed\ndom. I", ha="center", va="center", fontsize=8.6, color="#b3261e", style="italic", linespacing=0.95)
    ax.text(4.02, 145.0, "off-site\naurodox", ha="center", va="center", fontsize=8.6, color="#b3261e", style="italic", linespacing=0.95)

    ax_leg = fig.add_axes([0.03, 0.80, 0.95, 0.19])
    ax_leg.axis("off")
    ax_leg.legend(
        list(used_handles.values()),
        list(used_handles.keys()),
        loc="center",
        ncol=4,
        frameon=False,
        fontsize=8.6,
        handlelength=0.9,
        handletextpad=0.35,
        columnspacing=0.70,
    )
    save_transparent_mpl(fig, "eftu_accuracy_slide.pdf", tighten=True)


def build_aurodox_stereo_bars() -> None:
    """Redraw 11-stereocenter inversion bar chart & per-draw histogram at 1:1 half-slide width (`3.20 x 1.36 in`)."""
    setup_slide_mpl()
    st = json.loads((REPO_ROOT / "outputs/analysis/aurodox_stereo_20261122/stereo.json").read_text())
    centres = st["centres"]
    vals = [100.0 * float(st["centre_mirrored"][c]) for c in centres]
    counts = np.asarray(st["per_draw_centres"], dtype=float)
    pct_draws = 100.0 * counts / counts.sum()

    fig = plt.figure(figsize=(3.35, 1.48))
    ax1 = fig.add_axes([0.13, 0.28, 0.41, 0.66])
    ax1.bar(range(len(centres)), vals, width=0.68, color="#5b2a86", alpha=0.92)
    ax1.axhline(50.0, color=ps.GREY, lw=0.65, ls=":")
    ax1.set_xlim(-0.65, len(centres) - 0.35)
    ax1.set_ylim(0, 102)
    ax1.set_xticks(range(len(centres)))
    ax1.set_xticklabels(centres, rotation=90, fontsize=8.4)
    ax1.set_yticks([0, 50, 100])
    ps.tidy(ax1, None, "mirrored (%)")
    ax1.yaxis.label.set_size(9.8)
    ax1.tick_params(axis="y", labelsize=9.0, pad=1.5)
    ax1.tick_params(axis="x", length=1.5, pad=1.5)

    ax2 = fig.add_axes([0.66, 0.28, 0.32, 0.66])
    ks = np.arange(len(pct_draws))
    ax2.bar(ks[:11], pct_draws[:11], width=0.72, color="#b57a00", alpha=0.92)
    ax2.set_xlim(-0.7, 10.6)
    ax2.set_ylim(0, 42)
    ax2.set_xticks([0, 2, 4, 6, 8, 10])
    ax2.set_yticks([0, 20, 40])
    ps.tidy(ax2, "inverted / draw", "draws (%)")
    ax2.xaxis.label.set_size(9.6)
    ax2.yaxis.label.set_size(9.8)
    ax2.tick_params(labelsize=9.0, pad=1.5)
    ax2.annotate(
        "1HA3\n(0%)",
        xy=(0.05, 1.0),
        xytext=(0.85, 24.5),
        fontsize=8.6,
        color=ps.INK,
        ha="center",
        arrowprops=dict(arrowstyle="-|>", lw=0.75, color=ps.INK, mutation_scale=7),
    )
    save_transparent_mpl(fig, "eftu_aur_stereo_bars.pdf", tighten=True)


def build_rnp_pct_landscapes() -> None:
    """Extract the three Runs N' Poses landscapes with the paper's own axes ("SuCOS to training ligand", ligand RMSD).

    Only the panel tag ("A 8A3A-KYR") and everything outside the panel are removed; ticks, labels, states and
    saddles stay as printed in the paper, so the slide reads the same numbers as the figure.
    """
    rnp_pdf = PAPER_ROOT / "figures/fig_cell_eval_rnp.pdf"
    specs = [
        # (out_name, panel rect, panel-tag rect)
        ("rnp_8a3a_pct.pdf", (5.0, 1.5, 174.0, 109.0), (0.0, 0.0, 95.0, 13.5)),
        ("rnp_8cjg_pct.pdf", (40.0, 109.5, 204.0, 217.0), (0.0, 109.5, 105.0, 121.5)),
        ("rnp_8c3u_pct.pdf", (38.0, 294.5, 204.0, 402.0), (0.0, 294.5, 105.0, 306.5)),
    ]
    for out_name, rect, t_tag in specs:
        doc = pymupdf.open(str(rnp_pdf))
        esp.strip_outer_white_fill(doc)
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
            if not any(b.intersects(panel) for b in boxes):
                page.delete_image(xref)

        for r in outside + [t_tag]:
            rr = pymupdf.Rect(r)
            if not rr.is_empty:
                page.add_redact_annot(rr, fill=False)
        page.apply_redactions(
            images=pymupdf.PDF_REDACT_IMAGE_NONE,
            graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
            text=pymupdf.PDF_REDACT_TEXT_REMOVE,
        )
        page.set_mediabox(pymupdf.Rect(x0, H - y1, x1, H - y0))
        esp.tighten_to_ink(doc, pad_pt=1.8)
        out_p = OUT_DIR / out_name
        doc.save(str(out_p), garbage=4, deflate=True, clean=True)
        rw, rh = doc[0].rect.width, doc[0].rect.height
        doc.close()
        af.fix_pdf_fonts(out_p)
        sz = out_p.stat().st_size
        print(f"  {out_name:34s} {sz:8,d} B ({sz/1024:6.1f} KB)  [{rw:.1f} x {rh:.1f} pt]")


def build_gdp_3key_poses() -> None:
    """Compose the 3 key GDP states (1: closed helix, 2: compact hairpin 61%, 4: open 1TUI-like) cleanly with zero neighbor bleed."""
    gdp = PAPER_ROOT / "figures/fig_cell_eftu_gdp_branch.pdf"
    s1 = esp.extract_panel(gdp, (0.0, 195.0, 97.5, 431.0), "_gdp_k1.pdf", tags=[(88.0, 195.0, 486.0, 329.5)])
    s2 = esp.extract_panel(
        gdp,
        (88.0, 195.0, 194.5, 431.0),
        "_gdp_k2.pdf",
        tags=[(169.5, 195.0, 486.0, 329.5), (0.0, 298.0, 96.0, 431.0)],
    )
    s4 = esp.extract_panel(gdp, (361.0, 195.0, 486.0, 431.0), "_gdp_k4.pdf", tags=[(0.0, 298.0, 388.0, 431.0)])
    # Mask compound-path border bleed at column seams using exact Metropolis background (#FAFAFA)
    metro_fill = (250.0 / 255.0, 250.0 / 255.0, 250.0 / 255.0)
    for p_sub, masks in (
        (s1, [(85.0, 0.0, 98.0, 125.0)]),
        (s2, [(0.0, 108.0, 15.5, 225.0), (80.5, 0.0, 108.0, 118.0)]),
        (s4, [(0.0, 112.0, 32.0, 225.0)]),
    ):
        d_sub = pymupdf.open(str(p_sub))
        pg_sub = d_sub[0]
        for mx0, my0, mx1, my1 in masks:
            pg_sub.draw_rect(pymupdf.Rect(mx0, my0, mx1, my1), color=None, fill=metro_fill)
        buf_sub = d_sub.tobytes(garbage=3, deflate=True)
        d_sub.close()
        p_sub.write_bytes(buf_sub)
    esp.compose_atomic(
        "eftu_gdp_3poses_stage.pdf",
        266.0,
        198.0,
        [(s1, (0, 0, 82, 198)), (s2, (86, 0, 170, 198)), (s4, (174, 0, 266, 198))],
    )
    for tmp in ("_gdp_k1.pdf", "_gdp_k2.pdf", "_gdp_k4.pdf"):
        (OUT_DIR / tmp).unlink(missing_ok=True)


def build_multithermal_reconstruct_wide() -> None:
    """Compile SI Figs. S22 & S24 via Tectonic and strip outer `#FFFFFF` backgrounds for Backup B03."""
    tex_mt = (PAPER_ROOT / "anc/figures/fig_si_multithermal.tex").read_text()
    tex_rc = (PAPER_ROOT / "anc/figures/fig_si_reconstruct.tex").read_text()
    m_mt = re.search(r"(\\begin\{tikzpicture\}.*?\\end\{tikzpicture\})", tex_mt, re.S)
    m_rc = re.search(r"(\\begin\{tikzpicture\}.*?\\end\{tikzpicture\})", tex_rc, re.S)
    assert m_mt and m_rc
    tmpl = (
        "\\documentclass[border=2pt]{standalone}\n"
        "\\usepackage[T1]{fontenc}\n"
        "\\usepackage{lmodern,amsmath,amssymb,bm,tikz}\n"
        "\\usetikzlibrary{arrows.meta,calc,positioning}\n"
        "\\begin{document}\n%s\n\\end{document}\n"
    )
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        for stem, body in (("mt", m_mt.group(1)), ("rc", m_rc.group(1))):
            (tdp / f"{stem}.tex").write_text(tmpl % body)
            subprocess.run([str(TECTONIC), "-X", "compile", f"{stem}.tex"], cwd=str(tdp), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        p1 = esp.extract_panel(tdp / "mt.pdf", (0, 0, 600, 500), "bk_multithermal.pdf")
        p2 = esp.extract_panel(tdp / "rc.pdf", (0, 0, 600, 500), "bk_reconstruct.pdf")
        assert p1.is_file() and p2.is_file()


def build_mek1_amine_slide() -> None:
    """Redraw MAP2K1 training-amine forensic panels NATIVELY at 1:1 half-slide scale (`3.40 x 2.15 in`, 9.5-10.2 pt CMU Serif)!"""
    from matplotlib.lines import Line2D

    setup_slide_mpl()
    src_dir = REPO_ROOT / "outputs/analysis/si_onecolumn_20261122/fig_mek1_amine_sites_3d"
    doc = json.loads((src_dir / "render.json").read_text())
    cols = {"dsblue": "#3f6fb5", "o3red": "#c0503f", "amviolet": "#7a5cc0", "amine1": "#4d4d4d", "amine2": "#8a5a00", "st1grey": "#8f9892"}
    ims = {k: Image.open(p).convert("RGBA") for k, p in doc["panels"].items()}
    boxes = [np.array(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()) for im in ims.values()]
    l, t = max(min(b[0] for b in boxes) - 18, 0), max(min(b[1] for b in boxes) - 18, 0)
    r, b = min(max(bx[2] for bx in boxes) + 18, doc["size"][0]), min(max(bx[3] for bx in boxes) + 18, doc["size"][1])

    W_IN = 3.42
    side, gap, key_h, top = 0.56, 0.08, 0.56, 0.22
    w_ax = (W_IN - side - gap - 0.02) / 2.0
    h_ax = w_ax * (b - t) / (r - l)
    H_IN = top + h_ax + key_h
    fig = plt.figure(figsize=(W_IN, H_IN))
    titles = {"A": "MEK1 training ligands", "B": "Other kinase amines"}
    green, lead = "#3d6b4f", dict(color="0.35", lw=0.65)
    for i, k in enumerate(("A", "B")):
        x0 = side + i * (w_ax + gap)
        ax = fig.add_axes([x0 / W_IN, key_h / H_IN, w_ax / W_IN, h_ax / H_IN])
        bg = Image.new("RGBA", ims[k].size, "white")
        bg.alpha_composite(ims[k])
        ax.imshow(np.asarray(bg.convert("RGB").crop((l, t, r, b))), extent=(l, r, b, t), interpolation="lanczos")
        ax.set_xlim(l, r)
        ax.set_ylim(b, t)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_linewidth(0.65)
            sp.set_color("0.35")
        ax.set_title(titles[k], fontsize=9.6, color=ps.INK, pad=3.0)
        if i == 0:
            names = sorted([n for n in doc["anchors"] if not n.startswith("amine")], key=lambda n: doc["anchors"][n][1])
            for j, n in enumerate(names):
                px, py = doc["anchors"][n]
                ylab = t + (j + 0.5) * (b - t) / len(names)
                xlab = l - 0.06 * (r - l)
                ax.annotate("", xy=(px, py), xytext=(l, ylab), arrowprops=dict(arrowstyle="-", **lead), annotation_clip=False)
                ax.text(xlab, ylab, n, fontsize=9.2, color=green, ha="right", va="center", clip_on=False)
    hs = [
        Line2D([], [], color=cols["st1grey"], lw=3.8, solid_capstyle="round", label="FZC state 1"),
        Line2D([], [], color="#ddb53b", lw=3.8, solid_capstyle="round", label="FZC state 2"),
        Line2D([], [], color=cols["dsblue"], lw=2.8, solid_capstyle="round", label="7XNC ligand"),
        Line2D([], [], marker="o", ls="", ms=5.8, color=cols["o3red"], label=r"ribose O3$'$"),
        Line2D([], [], marker="o", ls="", ms=5.8, color=cols["amviolet"], label="409 kinase amines"),
        Line2D([], [], marker="o", ls="", ms=6.8, color=cols["amine2"], label="state 2 amine"),
    ]
    fig.legend(
        handles=hs,
        loc="lower center",
        bbox_to_anchor=(0.52, 0.0),
        ncol=3,
        fontsize=8.8,
        frameon=False,
        handlelength=1.1,
        columnspacing=0.85,
        handletextpad=0.4,
        labelspacing=0.28,
    )
    save_transparent_mpl(fig, "mek1_amine_stage.pdf", tighten=True)


def build_summary_ledger_slide() -> None:
    """Redraw the 3-row Equilibrium Over-Stabilization Ledger NATIVELY at 1:1 Summary left-column width (`2.22 x 1.38 in`, >=9.0 pt)!"""
    from matplotlib.lines import Line2D
    from scripts.paper import equilibrium_ledger as EL

    setup_slide_mpl()
    R = EL.rows()
    fig = plt.figure(figsize=(2.30, 1.70))
    ax = fig.add_axes([0.31, 0.215, 0.66, 0.60])
    ys = list(range(len(R)))[::-1]
    arrow = dict(arrowstyle="-|>", lw=0.85, mutation_scale=6)
    short_names = [r["name"] for r in R]
    for y, r in zip(ys, R):
        ax.axhline(y, color="#e4e6e2", lw=0.5, zorder=0)
        e = r["experiment"]
        if e[0] == "dot":
            ax.plot(e[1], y, "o", color="#2f6f9f", ms=4.5, zorder=4)
        elif e[0] == "bar":
            ax.plot([e[1], e[2]], [y, y], color="#2f6f9f", lw=1.7, solid_capstyle="round", zorder=4)
            ax.plot(e[1], y, "o", color="#2f6f9f", ms=3.5, zorder=4)
        elif e[0] == "ground":
            ax.plot(0, y, "o", color="#2f6f9f", ms=4.5, zorder=4)
        v, _n, _N, _what = r["region"]
        v2, _nm = r["own"]
        ax.plot(v, y, "s", mfc="white", mec="#b57a00", mew=1.1, ms=4.5, zorder=4)
        ax.annotate("", (v + 1.2, y), (v, y), arrowprops=dict(color="#b57a00", **arrow), zorder=4)
        if v2 is not None:
            ax.plot(v2, y, "D", color="#5b2a86", ms=4.0, zorder=5)
    ax.set_yticks(ys)
    ax.set_yticklabels(short_names, fontsize=9.0, linespacing=0.95)
    ax.set_xlim(-0.6, 14.5)
    ax.set_ylim(-0.48, len(R) - 0.42)
    ax.set_xticks([0, 5, 10, 14])
    ax.axvline(0, color=ps.GREY, lw=0.6, ls=":", zorder=1)
    ps.tidy(ax, r"penalty of the state ($k_{\mathrm{B}}T$)", None)
    ax.xaxis.label.set_size(9.6)
    ax.tick_params(axis="x", labelsize=9.0, pad=1.5)
    ax.tick_params(axis="y", length=0, pad=2.5)
    hs = [
        Line2D([], [], marker="o", color="#2f6f9f", ls="", ms=4.2, label="experiment"),
        Line2D([], [], marker="s", mfc="white", mec="#b57a00", color="#b57a00", ls="", ms=4.2, label="i.i.d. bound"),
        Line2D([], [], marker="D", color="#5b2a86", ls="", ms=3.8, label="TPS basin"),
    ]
    ax.legend(handles=hs, loc="lower center", bbox_to_anchor=(0.36, 1.03), ncol=3, frameon=False, fontsize=8.8, handletextpad=0.15, columnspacing=0.6)
    save_transparent_mpl(fig, "summary_ledger_slide.pdf", tighten=True)


def build_opes_rex_slide54() -> None:
    """Build publication-grade `plotting-style-skill` vector figures (`>=9.8 pt` CMU Serif) for Slide 54 (OPES & Replica Exchange)."""
    setup_slide_mpl()
    centers_all = np.array([-1.10, -1.00, -0.92, -1.04, -0.83, 0.90, 1.05, -1.20, -0.95, -0.78, 0.76, 0.88, 0.95, 1.00, 1.12, 1.22])
    sigma, kappa, eps = 0.23, 0.70, 0.008
    s = np.linspace(-1.52, 1.52, 241)
    base = 4.2 * (s * s - 1.0) ** 2 + 0.35
    halo = [pe.withStroke(linewidth=2.2, foreground="white")]

    c_teal = "#1B6B7A"
    c_crim = "#c0392b"
    c_gold = "#b57a00"
    c_green = "#4F9A6A"

    def _style_1d(ax, xlabel: str | None = None, ylim=(0.0, 5.6)) -> None:
        ax.set_xlim(-1.55, 1.55)
        ax.set_ylim(*ylim)
        ax.set_xticks([])
        ax.set_yticks([])
        ps.tidy(ax, xlabel, None)
        if xlabel:
            ax.xaxis.label.set_size(10.2)

    # 1. opes_s1.pdf: Clean terminal landscape f_0(s) = -ln p_0(s)
    fig = plt.figure(figsize=(2.75, 1.28))
    ax = fig.add_axes([0.05, 0.20, 0.90, 0.74])
    ax.fill_between(s, 0, base, color=c_teal, alpha=0.07, lw=0)
    ax.plot(s, base, color=c_teal, lw=1.75)
    _style_1d(ax, r"collective variable $s$")
    ax.text(-0.02, 4.75, r"model landscape $F_\theta(s)$", fontsize=10.0, color=c_teal, ha="center", path_effects=halo)
    save_transparent_mpl(fig, "opes_s1.pdf", tighten=False)

    # 2 & 3. opes_s2.pdf (few deposits) & opes_s3.pdf (both wells filled): stacked bias + accumulated Gaussian kernels
    prev_bias_plot = None
    final_bias = None
    for tag, count, note_lbl in (("opes_s2.pdf", 4, "few deposits"), ("opes_s3.pdf", 16, "accumulated kernels")):
        ctrs = centers_all[:count]
        kerns = np.exp(-0.5 * ((s[:, None] - ctrs[None, :]) / sigma) ** 2)
        cum = np.cumsum(kerns, axis=1)
        dens = cum[:, -1] / (len(centers_all) * sigma * np.sqrt(2 * np.pi))
        bias = kappa * np.log1p(dens / eps)
        bias_plot = 0.85 * bias
        if count == 16:
            final_bias = bias_plot.copy()

        fig = plt.figure(figsize=(2.75, 2.12))
        ax_t = fig.add_axes([0.05, 0.52, 0.90, 0.44])
        ax_t.plot(s, base, color=c_teal, lw=1.55)
        if prev_bias_plot is not None:
            ax_t.plot(s, prev_bias_plot, color=c_crim, lw=0.9, ls="--", alpha=0.45)
        ax_t.fill_between(s, 0, bias_plot, color=c_crim, alpha=0.11, lw=0)
        ax_t.plot(s, bias_plot, color=c_crim, lw=1.65)
        _style_1d(ax_t, None, ylim=(0.0, 5.6))
        ax_t.text(-0.78, 4.65, r"$F_\theta(s)$", fontsize=9.8, color=c_teal, ha="center", path_effects=halo)
        ax_t.text(0.82, 3.65, r"bias $b_n(s)$", fontsize=9.8, color=c_crim, ha="center", path_effects=halo)
        prev_bias_plot = bias_plot.copy()

        ax_b = fig.add_axes([0.05, 0.12, 0.90, 0.33])
        ax_b.fill_between(s, 0, cum[:, -1], color="#ddb53b", alpha=0.22, lw=0)
        for k in range(count - 1):
            ax_b.plot(s, cum[:, k], color=c_gold, lw=0.55, alpha=0.45)
        ax_b.plot(s, cum[:, -1], color=c_gold, lw=1.55)
        for c0 in ctrs:
            ax_b.plot([c0, c0], [0.0, 0.75], color=c_gold, lw=1.0)
        _style_1d(ax_b, r"collective variable $s$", ylim=(0.0, 7.8))
        ax_b.text(0.0, 6.45, note_lbl, fontsize=9.6, color=c_gold, ha="center", path_effects=halo)
        save_transparent_mpl(fig, tag, tighten=False)

    # 4. opes_s4.pdf: Flattened effective landscape f_0(s) + b(s) with shaded lift
    assert final_bias is not None
    eff = base + final_bias
    eff = eff - eff.min() + base.min() + 0.15
    fig = plt.figure(figsize=(2.75, 1.28))
    ax = fig.add_axes([0.05, 0.20, 0.90, 0.74])
    ax.fill_between(s, base, np.maximum(base, eff), color=c_crim, alpha=0.12, lw=0)
    ax.plot(s, base, color=c_teal, lw=1.45, alpha=0.75)
    ax.plot(s, eff, color=c_crim, lw=1.80)
    for sx in (-0.98, 0.98):
        y0_a = float(np.interp(sx, s, base)) + 0.15
        y1_a = float(np.interp(sx, s, eff)) - 0.12
        ax.annotate("", xy=(sx, y1_a), xytext=(sx, y0_a), arrowprops=dict(arrowstyle="-|>", color=c_crim, lw=1.1, mutation_scale=8))
    _style_1d(ax, r"collective variable $s$")
    ax.text(-0.92, 4.75, r"$F_\theta(s)$", fontsize=9.8, color=c_teal, ha="center", path_effects=halo)
    ax.text(0.80, 4.75, r"$F_\theta(s) + b(s)$", fontsize=10.0, color=c_crim, ha="center", path_effects=halo)
    save_transparent_mpl(fig, "opes_s4.pdf", tighten=False)

    # 5. rex_pair.pdf: Base -ln p_0(s) vs Tempered -ln p_r(s)
    fig = plt.figure(figsize=(2.75, 1.28))
    ax = fig.add_axes([0.05, 0.20, 0.90, 0.74])
    temp_curve = 1.35 * (s * s - 1.0) ** 2 + 0.55
    ax.fill_between(s, 0, base, color=c_teal, alpha=0.06, lw=0)
    ax.plot(s, base, color=c_teal, lw=1.65)
    ax.plot(s, temp_curve, color=c_gold, lw=1.75)
    _style_1d(ax, r"collective variable $s$")
    ax.text(-0.78, 4.75, r"model $F_\theta(s)$", fontsize=9.6, color=c_teal, ha="center", path_effects=halo)
    ax.text(0.80, 4.95, "tempered\nreplica", fontsize=9.6, color=c_gold, ha="center", va="top", linespacing=0.95, path_effects=halo)
    save_transparent_mpl(fig, "rex_pair.pdf", tighten=False)

    # 6. rex_ladder.pdf: 4-replica tempering ladder with rounded cards, walkers, and bidirectional swaps
    from matplotlib.patches import FancyBboxPatch

    fig = plt.figure(figsize=(2.75, 1.98))
    ax = fig.add_axes([0.02, 0.03, 0.96, 0.94])
    ax.set_xlim(0, 10.0)
    ax.set_ylim(0, 8.2)
    ax.axis("off")
    replicas = [
        (0.35, 1.25, c_teal, "#eef5f6", "model", -0.95),
        (2.35, 0.88, c_green, "#eff6f1", "replica 1", -0.55),
        (4.35, 0.52, c_gold, "#fbf5ea", "replica 2", 0.15),
        (6.35, 0.24, c_crim, "#fcefef", r"replica $R{-}1$", 0.80),
    ]
    sx = np.linspace(-1.35, 1.35, 101)
    for y0, amp, col, bg, lbl, wx in replicas:
        card = FancyBboxPatch((0.15, y0), 8.65, 1.55, boxstyle="round,pad=0.06,rounding_size=0.22", fc=bg, ec=col, lw=0.75, alpha=0.95)
        ax.add_patch(card)
        ax.text(0.55, y0 + 0.78, lbl, fontsize=9.8, color=col, fontweight="bold", va="center", ha="left")
        px = 6.05 + 1.65 * sx
        py = y0 + 0.30 + amp * (sx * sx - 1.0) ** 2 * 0.55
        ax.plot([3.75, 8.35], [y0 + 0.28, y0 + 0.28], color="0.72", lw=0.5)
        ax.plot(px, py, color=col, lw=1.55)
        wy = y0 + 0.30 + amp * (wx * wx - 1.0) ** 2 * 0.55
        ax.scatter([6.05 + 1.65 * wx], [wy + 0.10], s=30, color=col, edgecolors="white", linewidths=0.7, zorder=6)
    for y_gap in (1.72, 3.72, 5.72):
        ax.annotate(
            "",
            xy=(9.35, y_gap + 0.82),
            xytext=(9.35, y_gap - 0.12),
            arrowprops=dict(arrowstyle="<|-|>", color="0.32", lw=1.05, mutation_scale=8),
        )
    save_transparent_mpl(fig, "rex_ladder.pdf", tighten=True)


def build_eftu_cycle_reveals() -> None:
    """Build 9 progressive step-and-inset reveal PDFs (`eftu_cyc_01..09.pdf`) from `eftu_cycle.py` with locked canvas."""
    from matplotlib.patches import FancyArrowPatch, Rectangle
    from scripts.paper import case_figure_draw as C
    from scripts.paper import cell_figures as CF
    from scripts.paper import eftu_cycle_panel as P
    from scripts.paper.body_figures import eftu_cycle as EC

    C.set_label_size(True)
    meta = json.loads((P.OUT / "cycle.json").read_text())
    W, H = CF.W, EC.BAND_H + 0.08
    in_per_px = EC.IMG_W / meta["apo"]["size"][0]

    # Stages 1..9:
    # 1: apo
    # 2: + gnp (whole) + edge(apo->gnp)
    # 3: + gnp_zoom
    # 4: + ternary (whole) + edge(gnp_zoom->ternary)
    # 5: + ternary_zoom
    # 6: + gdp (whole) + edge(ternary->gdp) + edge(gdp->apo)
    # 7: + gdp_zoom
    # 8: + aurodox (whole) + edge(gdp->aurodox)
    # 9: + aurodox_zoom
    stages = [
        ({"apo"}, set(), []),
        ({"apo", "gnp"}, set(), ["apo_gnp"]),
        ({"apo", "gnp"}, {"gnp"}, ["apo_gnp"]),
        ({"apo", "gnp", "ternary"}, {"gnp"}, ["apo_gnp", "gnp_ter"]),
        ({"apo", "gnp", "ternary"}, {"gnp", "ternary"}, ["apo_gnp", "gnp_ter"]),
        ({"apo", "gnp", "ternary", "gdp"}, {"gnp", "ternary"}, ["apo_gnp", "gnp_ter", "ter_gdp", "gdp_apo"]),
        ({"apo", "gnp", "ternary", "gdp"}, {"gnp", "ternary", "gdp"}, ["apo_gnp", "gnp_ter", "ter_gdp", "gdp_apo"]),
        ({"apo", "gnp", "ternary", "gdp", "aurodox"}, {"gnp", "ternary", "gdp"}, ["apo_gnp", "gnp_ter", "ter_gdp", "gdp_apo", "gdp_aur"]),
        ({"apo", "gnp", "ternary", "gdp", "aurodox"}, {"gnp", "ternary", "gdp", "aurodox"}, ["apo_gnp", "gnp_ter", "ter_gdp", "gdp_apo", "gdp_aur"]),
    ]

    for idx, (vis_nodes, vis_zooms, vis_edges) in enumerate(stages, start=1):
        setup_slide_mpl()
        fig = plt.figure(figsize=(W, H))
        ax = fig.add_axes([0, 0, 1, EC.BAND_H / H])
        ax.set_xlim(0, W)
        ax.set_ylim(0, EC.BAND_H)
        ax.set_axis_off()
        fig.canvas.draw()

        extent = {}
        for key, _cif, label, role, frac in P.INPUTS:
            img = P._img(key)
            h_px, w_px = img.shape[:2]
            iw, ih = w_px * in_per_px, h_px * in_per_px
            x0, cy = EC.IMG_X0[key], EC.ROW[key]
            x1, yb, yt = x0 + iw, cy - ih / 2, cy + ih / 2
            extent[key] = (x0, x1, yb, yt)
            lx0, lx1 = x0, x1
            if "zoom" in meta[key]:
                zw, zh = EC.ZOOM_W, EC.ZOOM_W * meta[key]["zoom"]["size"][1] / meta[key]["zoom"]["size"][0]
                side = EC.ZOOM_SIDE[key]
                if side == "below":
                    zx0, zy0 = EC.ZOOM_BELOW_X0[key], EC.ROW2 - zh / 2
                else:
                    zx0, zy0 = (x1 + EC.GAP if side == "right" else x0 - EC.GAP - zw), cy - zh / 2
                extent[key + "_zoom"] = (zx0, zx0 + zw, zy0, zy0 + zh)
                if side != "below":
                    lx0, lx1 = min(x0, zx0), max(x1, zx0 + zw)
            if key not in vis_nodes:
                continue
            ax.imshow(img, extent=(x0, x1, yb, yt), zorder=3, interpolation="lanczos")
            if "zoom" in meta[key] and key in vis_zooms:
                zx0, zx1, zy0, zy1 = extent[key + "_zoom"]
                zw, zh = zx1 - zx0, zy1 - zy0
                side = EC.ZOOM_SIDE[key]
                zimg = plt.imread(P.OUT / meta[key]["zoom"]["png"])
                ax.imshow(zimg, extent=(zx0, zx1, zy0, zy1), zorder=3, interpolation="lanczos")
                ax.add_patch(Rectangle((zx0, zy0), zw, zh, fill=False, ec=C.INK, lw=0.6, zorder=4))
                l0, t0, l1, t1 = meta[key]["ligand_px"]
                pad = 0.03
                fx0, fx1 = x0 + l0 * in_per_px - pad, x0 + l1 * in_per_px + pad
                fy1, fy0 = yt - t0 * in_per_px + pad, yt - t1 * in_per_px - pad
                ax.add_patch(Rectangle((fx0, fy0), fx1 - fx0, fy1 - fy0, fill=False, ec=C.INK, lw=0.5, zorder=5))
                if side == "right":
                    leaders = [((fx1, fy1), (zx0, zy0 + zh)), ((fx1, fy0), (zx0, zy0))]
                elif side == "left":
                    leaders = [((fx0, fy1), (zx0 + zw, zy0 + zh)), ((fx0, fy0), (zx0 + zw, zy0))]
                else:
                    leaders = [((fx0, fy0), (zx0, zy0 + zh)), ((fx1, fy0), (zx0 + zw, zy0 + zh))]
                for (ax_, ay_), (bx_, by_) in leaders:
                    ax.plot([ax_, bx_], [ay_, by_], color=C.INK, lw=0.4, zorder=5)
                EC.annotate_zoom(fig, ax, meta[key]["zoom"], zx0, zy0, zw, zh)

            # Centre title over whole-only if zoom isn't revealed yet, or keep locked at final lx so nothing shifts!
            lx = (lx0 + lx1) / 2 if (key in vis_zooms) else (x0 + x1) / 2
            sub = P.WARN.get(key, role + (f", {frac}" if frac else ""))
            sub_col = P.WARN_INK if key in P.WARN else P.GREY_INK
            if key in EC.ABOVE:
                ax.text(lx, yt + 0.195, label, fontsize=C.FS["head"], ha="center", va="bottom", color=C.INK, zorder=5)
                ax.text(lx, yt + 0.02, sub, fontsize=C.FS["legend"], ha="center", va="bottom", color=sub_col, zorder=5)
            else:
                ax.text(lx, yb - 0.02, label, fontsize=C.FS["head"], ha="center", va="top", color=C.INK, zorder=5)
                ax.text(lx, yb - 0.21, sub, fontsize=C.FS["legend"], ha="center", va="top", color=sub_col, zorder=5)

        def _edge(a: str, b: str, label: str, at, rad: float = 0.0, dashed: bool = False, pad: float = 0.05, ha: str = "center", va: str = "center", a_side=None, b_side=None):
            ax0, ax1, ay0, ay1 = extent[a]
            bx0, bx1, by0, by1 = extent[b]
            ca, cb = np.array([(ax0 + ax1) / 2, (ay0 + ay1) / 2]), np.array([(bx0 + bx1) / 2, (by0 + by1) / 2])
            dd = cb - ca

            def exit_pt(c, x0_, x1_, yl_, yh_, d_):
                tx = (x1_ - c[0]) / d_[0] if d_[0] > 0 else (x0_ - c[0]) / d_[0] if d_[0] < 0 else np.inf
                ty = (yh_ - c[1]) / d_[1] if d_[1] > 0 else (yl_ - c[1]) / d_[1] if d_[1] < 0 else np.inf
                return c + d_ * min(tx, ty)

            p = np.array([ax0 + a_side[0] * (ax1 - ax0), ay0 + a_side[1] * (ay1 - ay0)]) if a_side else exit_pt(ca, ax0, ax1, ay0, ay1, dd)
            q = np.array([bx0 + b_side[0] * (bx1 - bx0), by0 + b_side[1] * (by1 - by0)]) if b_side else exit_pt(cb, bx0, bx1, by0, by1, -dd)
            u = (q - p) / np.linalg.norm(q - p)
            p, q = p + pad * u, q - pad * u
            ax.add_patch(
                FancyArrowPatch(
                    p,
                    q,
                    arrowstyle="-|>",
                    mutation_scale=8,
                    lw=1.0,
                    color=C.INK,
                    zorder=6,
                    connectionstyle=f"arc3,rad={rad}",
                    ls=(0, (3.0, 1.6)) if dashed else "-",
                    shrinkA=0,
                    shrinkB=0,
                )
            )
            ax.text(at[0], at[1], label, fontsize=C.FS["legend"], ha=ha, va=va, color=C.INK, style="italic", linespacing=1.1, zorder=7)

        gx = lambda a, b: (extent[a][1] + extent[b][0]) / 2
        if "apo_gnp" in vis_edges:
            _edge("apo", "gnp", "GTP\nbinding", (gx("apo", "gnp"), EC.ROW1 + 0.10), rad=-0.3, va="bottom")
        if "gnp_ter" in vis_edges:
            _edge("gnp_zoom", "ternary", "+ Phe-\ntRNA", (gx("gnp_zoom", "ternary"), EC.ROW1 + 0.10), rad=-0.25, va="bottom")
        if "ter_gdp" in vis_edges:
            _edge("ternary", "gdp", "GTP hydrolysis\non the ribosome", (3.52, 1.60), rad=-0.22, ha="center", va="center", a_side=(0.10, 0.0), b_side=(0.93, 1.0))
        if "gdp_apo" in vis_edges:
            _edge("gdp", "apo", "GDP release\nby EF-Ts", (0.62, 1.50), rad=0.12, ha="center", va="center", a_side=(0.06, 1.0), b_side=(0.5, 0.0))
        if "gdp_aur" in vis_edges:
            _edge("gdp", "aurodox", "+ aurodox", (gx("aurodox", "gdp"), EC.ROW2 - 0.09), dashed=True, va="top")

        # Save WITHOUT bbox_inches='tight' so every single reveal frame shares the exact 486 x 228 pt coordinate box!
        import io
        out_p = OUT_DIR / f"eftu_cyc_{idx:02d}.pdf"
        fig.patch.set_alpha(0.0)
        buf = io.BytesIO()
        fig.savefig(buf, format="pdf", transparent=False, facecolor=(1, 1, 1, 0), dpi=320)
        plt.close(fig)
        d_pdf = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
        esp.strip_outer_white_fill(d_pdf)
        esp.optimize_rasters_on_metro(d_pdf, max_dim=1500, max_dim_rgba=1500)
        d_pdf.save(str(out_p), garbage=4, deflate=True, clean=True)
        d_pdf.close()
        af.fix_pdf_fonts(out_p)
        print(f"  {out_p.name:34s} {out_p.stat().st_size:8,d} B")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("0. Building Slide 54 OPES/Replica-Exchange & 9-step EF-Tu Cycle Reveals...")
    build_opes_rex_slide54()
    build_eftu_cycle_reveals()
    print("1. Building 1:1 3-column Collective Variables cards...")
    build_cv_3col_cards()
    print("2. Building 1:1 3-column Pathway Validation cards...")
    build_pathway_3col_cards()
    print("3. Building 1:1 3-column Exploration/Exploitation/Pareto panels...")
    build_tradeoff_3col()
    print("4. Building 1:1 MAP2K1 Amine Sites, EF-Tu Accuracy Bar Chart & GDP 3-Pose Stage...")
    build_mek1_amine_slide()
    build_eftu_accuracy_slide()
    build_gdp_3key_poses()
    print("5. Building 1:1 Aurodox 11-Stereocenter Census & Summary Ledger...")
    build_aurodox_stereo_bars()
    build_summary_ledger_slide()
    print("6. Building 3-column Runs N' Poses `% SuCOS` landscapes...")
    build_rnp_pct_landscapes()
    print("7. Building Multithermal & Epoch-MBAR backup panels...")
    build_multithermal_reconstruct_wide()
    print("Done generating all 1:1 slide-proportioned native redraws!")


if __name__ == "__main__":
    main()
