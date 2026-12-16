# Presentation Compilation & PDF Size

- Always strive to keep every compiled presentation PDF (`presentation.pdf`, `presentation-short.pdf`) strictly under **20 MB** (`20,000,000` bytes).
- Check and report the output file size after every full-deck compilation (`python tools/build.py` or `xelatex` / `tectonic`). If an edit pushes a compiled PDF near or above 20 MB, reduce asset weight before finishing.
- Prefer native LaTeX math, TikZ, and vector PDF figures over raster images whenever practical.
- Size raster figures and molecular renders to their actual on-slide box (roughly 200 to 300 DPI at rendered dimensions) and enable lossless or high-quality PNG/JPEG compression rather than embedding oversized bitmaps.
- Build multi-step Beamer reveals incrementally from shared assets instead of embedding separate full-panel composite PNGs for each click (`*_k00.png`, `*_k01.png`, ...).
- Avoid whole-PDF Ghostscript rewrites (`gs -sDEVICE=pdfwrite`) on decks that embed `media9` videos (`\Pmovie`, `\Pgif`), because Ghostscript strips interactive media streams; optimize the heaviest source images, duplicate reveal rasters, or H.264 video bitrates directly instead.
