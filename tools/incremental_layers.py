"""Convert cumulative reveal PNGs into pixel-exact incremental Beamer overlay layers."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image

METROPOLIS_BG = np.array([255.0 * 0.98, 255.0 * 0.98, 255.0 * 0.98], dtype=np.float64)


def _save_png(arr: np.ndarray, path: Path, dpi) -> None:
    kwargs = {"optimize": True, "compress_level": 9}
    if dpi is not None:
        kwargs["dpi"] = dpi
    Image.fromarray(arr, "RGBA").save(path, **kwargs)


def make_incremental_sequence(paths: Sequence[Path]) -> None:
    """Rewrite ``paths[0]`` (base) and ``paths[1:]`` (incremental deltas) in place."""
    if not paths:
        return
    arrays = []
    dpis = []
    for p in paths:
        im = Image.open(p)
        dpis.append(im.info.get("dpi"))
        arrays.append(np.asarray(im.convert("RGBA")))

    base = arrays[0].copy()
    base[base[..., 3] == 0] = 0
    _save_png(base, paths[0], dpis[0])

    for k in range(1, len(paths)):
        prev = arrays[k - 1]
        cur = arrays[k]
        changed = (cur != prev).any(axis=-1)
        delta = np.zeros_like(cur)
        over_empty = changed & (prev[..., 3] == 0)
        delta[over_empty] = cur[over_empty]
        over_ink = changed & (prev[..., 3] > 0)
        if over_ink.any():
            af = (cur[over_ink, 3].astype(np.float64) / 255.0)[..., None]
            comp = np.clip(
                np.round(cur[over_ink, :3].astype(np.float64) * af + METROPOLIS_BG * (1.0 - af)),
                0,
                255,
            ).astype(np.uint8)
            delta[over_ink, :3] = comp
            delta[over_ink, 3] = 255
        _save_png(delta, paths[k], dpis[k])
