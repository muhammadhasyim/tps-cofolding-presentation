# Porting a slide from jobtalk_allostery.pptx to Beamer

The deck keeps the **Metropolis** theme (fonts, colours, bullets, frame title
bar) and **native LaTeX math**. What must match the PowerPoint is
(1) **where** every bullet block, figure and group box sits and how big it is,
with figures at their true aspect ratio, and (2) **the reveal order**: which
object appears, disappears or changes on which click.

`slides/slide-16.tex` (MAP2K1 basins) is a good worked example. (The original
worked example, About Me `slide-02.tex`, was cut; see the 2026-09-30 notes.)

## Inputs (numbered by *presented* slide; the pptx hides slides 4, 5, 10)

| file | what |
|---|---|
| `reference/spec/slide-NN.md` | every shape: id, kind, box `x0 y0 x1 y1` as page fractions, group ids, visible range (`first..last` click), text with pptx point size, image file; then the click script |
| `reference/spec/slide-NN.json` | same, full detail (runs with bold/italic/superscript, colours) |
| `reference/clicks/slide-NN-click-KK.png` | the PowerPoint render of every click state (KK = 0 is before any click) |
| `reference/full/s-NN.png` | final state of each presented slide |
| `figures/pptx/sNN_<id>.png/.jpg` | the shape's picture, PowerPoint crop already applied |
| `figures/pptx/sNN_<id>.pdf` | shapes that were EMF in the pptx: these are **LaTeX-rendered equations** (or, for `s10_7`, the TPS schematic). Re-typeset equations natively; use the PDF only to read off the exact math |
| `figures/pptx/sNN_<id>_video.mp4` | embedded videos (the picture `sNN_<id>.png` of the same shape is its poster frame) |

## Conventions

* One frame per presented slide in `slides/slide-NN.tex`:
  `\begin{frame}[t]{<pptx title text>} ... \end{frame}`. The pptx title shape
  becomes the Metropolis frame title; do not place it again.
* **Overlay n = PowerPoint click n-1.** A shape entering on click 3 is `<4->`;
  one visible from click 2 until it exits on click 5 is `<3-5>`. The number of
  pages must equal clicks + 1 (the build checks this).
* Placement macros (`theme/preamble.tex`), coordinates are page fractions
  straight from the spec box:
  * `\Pbox<ov>{x0}{y0}{x1}{y1}[l|c|r]{text}` — text/bullets in the pptx box.
  * `\Pimg<ov>{x0}{y0}{x1}{y1}[graphicx keys]{file}` — picture fitted inside the
    box, aspect kept (never stretched), centred.
  * `\Prect<ov>{x0}{y0}{x1}{y1}[tikz style]` — group box; default style
    `pptgroup` (rounded, Metropolis dark teal). `pptcallout` = white takeaway
    box with shadow.
  * `\Pdraw<ov>{tikz}` — TikZ with (0,0) top-left and (1,1) bottom-right of the
    page (arrows, L-shaped group outlines, bars, highlight boxes).
  * `\Pfade<ov>[opacity]` — white wash over the slide (the pptx fades a
    finished slide under a takeaway callout; see the pattern below).
  * `\pptpt{<pptx pt>}` — font size matching the pptx size at this page scale
    (use the sizes in the spec); `\Pref` for 10 pt footnote references;
    `\me` for the bold **Hasyim** in references.
* The Metropolis title bar ends at about y = 0.105. PowerPoint content that sits
  in y < 0.13 (right under the pptx title) moves just below 0.105; everything
  else keeps its pptx box. If the Metropolis font makes a text box overflow,
  shrink `\pptpt` slightly or widen the box within the free space, but keep the
  box's anchor and the layout.
* Text stays Metropolis-styled: bullets are `itemize` inside a `\Pbox`,
  bold/italic/colour runs as in the pptx. Paragraph-level reveals
  (`[p0 3..]` in the spec) become `\item<4->` (or `\onslide<4->` for plain
  paragraphs) inside the same box, so hidden lines keep their space as in
  PowerPoint.
* **Math is native LaTeX.** Anything that is an equation in the pptx
  (EMF-derived PDFs, small pictures of formulas, runs in a math font) is
  typeset with `$...$`/`\[...\]`, sized with `\pptpt`, at the same place.
  Keep plots, diagrams and molecular renders as images.
* References / footnotes: `\Pref` text at the pptx position, revealed on the
  click where the pptx reveals it (usually with the item that cites it).
* Exit effects: give the object a closed range (`<2-4>`). Emphasis effects
  (colour change, grow, dim) use `\alert<n>`, `\only`/`\alt`, or a `\Pdraw`
  highlight, whichever reproduces what the click state PNGs show.
* Takeaway-callout pattern (a slide that repeats the previous one faded, with a
  boxed message): repeat the placements unconditionally, then
  `\Pfade` and a `\Prect[pptcallout]` + `\Pbox[c]` with the message.
* Videos: `\includemedia[width=..,height=..,activate=pageopen/onclick,...]{\includegraphics[...]{poster}}{figures/pptx/sNN_<id>_video.mp4}`
  (media9, already loaded) at the pptx box. Animated GIFs: use the exported
  first frame (static).
* Do not edit `theme/preamble.tex`, `presentation.tex` or other slides' files.
  A helper only one slide needs goes in that slide's file.

## Loop

```bash
cd talks/jobtalk_allostery
/scratch/mh7373/tps-cofolding/.pixi/envs/default/bin/python tools/build.py --slides NN
```

Then read `build/compare-NN.png`: left = PowerPoint click state, right = the
Beamer page for the same step, one row per click. Iterate until every row
matches in placement, size, aspect and what is visible. For a closer look,
render one page: `/scratch/mh7373/.pixi/envs/texlive-core/bin/pdftoppm -r 150 -png -f K -l K build/slide-NN.pdf /tmp/.../x`.

## Notes on the port (2026-09-29)

* The pptx hides slides 4, 5 and 10; the deck is the 26 presented slides (155
  click states = 155 pages). `reference/spec/index.json` lists both.
* The pptx's EMF pictures are PowerPoint-for-Mac wrappers around the original
  PDF (in an EMF comment record). `tools/pptx_spec.py` exports the EMF; the
  PDFs were recovered from them into `figures/pptx/sNN_<id>.pdf`. All but
  `s10_7` (TPS schematic) are LaTeX-rendered equations and are retyped natively.
  LibreOffice cannot draw these EMFs, so the reference click PNGs show them
  blank — the Beamer pages show what PowerPoint shows.
* Videos (slides 6, 10): embedded in the PDF with media9 (`\Pmovie` in the
  preamble: `\includemedia` + `VPlayer.swf`, each mp4 embedded once). The
  poster frame shows until the movie is clicked; the player is Flash, so it
  plays only in viewers that still run it.
* Animated GIFs (slides 7, 8: SUMO-1, Villin): converted to H.264 mp4 with
  the pptx's crop (`s07_8_video.mp4`, `s08_6_video.mp4`, from
  `figures/s09_sumo1_flexibility.gif` and `figures/s11_villin_md.gif`) and
  embedded with `\Pgif`, which starts on page open and loops with no control
  bar. Their posters are the GIFs' first frames.
* Tools: `tools/pptx_spec.py` (spec + cropped figures), `tools/render_click_states.py`
  (reference PNGs via the LibreOffice AppImage in /scratch/mh7373/tools/libreoffice,
  CMU fonts in ~/.local/share/fonts), `tools/build.py` (tectonic build + compare).
* The previous port (per-section folders 02-… to 18-…, old figures) is no longer
  built; a full copy of the old tree is in `../_backup_jobtalk_allostery_20260929/`.

## Edits after the port (2026-09-30)

The deck is now a talk on the work only (16 frames, 79 pages):

* Cut: About Me (presented 2-3), the two outline slides (4-5, 20) and the
  future-directions block (21-25); the files are gone from `slides/` (recover
  them from git). Slide files keep their pptx-presented numbers.
* Bullet blocks no longer sit in boxes: the pptx callout/frame behind a bullet
  list is dropped (slides 6, 8, 9, 14, 15, 18) and the bullets keep their
  places as plain Metropolis bullets. Clicks that only revealed an empty box
  are gone (slides 6, 8). Takeaway/question callouts and equation frames stay.
* Slide 10: the diffusion schematic leaves when "Transition Path Sampling"
  comes in (it used to sit over the TPS schematic until a later click); the
  two clicks that changed nothing are gone.
* Slide 19 (tempering results) now shows EF-Tu (cryptic pocket), i.i.d. vs
  TPS-OPES-PT, instead of chignolin. Figures: `tools/make_tempering_fes.py`
  -> `figures/results/`.
* Slide 26 (summary) is a bullet summary of the work instead of the
  two-column outline.

## Layout and content pass (2026-09-30, later)

* Every slide re-spaced so no label, figure, caption or bullet overlaps
  another or runs into the title bar, the page edge or the page number
  (content kept between ~0.12 and ~0.92 of the page height, 0.03-0.97 wide).
  Slides 10 and 16/17 are affine rescales of the pptx groups; 16/17 now share
  one computed layout, with the cyan connectors drawn under the free-energy
  picture so they never cross its axis labels.
* `figures/pptx/s15_5_fixed.png`, `s16_5_fixed.png`: the MAP2K1 pictures with
  their raw-LaTeX "(\AA)" axis labels redrawn as "(Å)" (`tools/fix_axis_labels.py`).
* Slides 11-13: Algorithms 1-3 typeset natively (`Palgo` + algpseudocode in the
  preamble, same look as the pictures), corrected against the code: samples
  are recorded every round (not only on acceptance), there is no physical
  energy U, the pCN move is listed, ShootMove has no Reactive/InBasin test,
  and the OPES update states the Explore differences.
* New `slides/slide-18b.tex`: Algorithm 4, the replica exchange behind
  TPS-OPES-PT. Slide 18's maths now uses thermal rungs T_i = T0/beta_i (the
  pptx scaled the whole score by gamma, which is T0/(2 gamma - 1)); the
  swap ratio and the unbiasing weight share Phi_r = V_r/kT0 + log W_r.
* New `slides/slide-19b.tex`: OF3p-ConforNet transferability (PF0708).

## Postdoctoral symposium (2026-10-16)

`presentation-short.tex` builds the main talk only, including its reveals,
and omits the backup divider and all appendix slides. It shares the full
deck's source through `\MainTalkOnly`. Build it twice with the XeLaTeX command
below, substituting `presentation-short.tex`, then copy
`build/presentation-short.pdf` to `presentation-short.pdf`.

* Title, event name and fixed date match the
  [Simons Center symposium program](https://wp.nyu.edu/sccpc/event/simons-center-postdoctoral-research-symposium/).
* Recent Trends (slide 7) starts with SUMO-1, adds ConforNets, then replaces
  SUMO-1 with the Runs N' Poses success-versus-training-similarity plot on
  the following click. ConforNets remains visible. The benchmark is the
  original figure 1A from the authors' notebook, clipped in PDF with its
  legend, axes and uncertainty bands intact; provenance is saved in
  `figures/intro/runs-n-poses/source.json`. Recreate the panel crop with
  `python3 tools/extract_runs_n_poses_panel.py`. The main question follows:
  how to sample the underlying ensemble and understand what the models learn.
* Slide 54 explains both methods in the cofolding sampler, with native TikZ
  schematics and equations checked against the TPS repository. States 1-7
  show a double-well terminal landscape, three successive kernel-density
  estimates and their updated OPES biases, the resulting flatter landscape,
  cancellation of model/proposal factors, and bias-only acceptance.
  Reproduce the native TikZ learning curves with
  `python3 tools/make_opes_buildup.py`; the illustrative deposits and
  parameters are saved in `figures/intro/opes/buildup.json`.
  States 8-11 show the same base double well, a schematic
  tempered landscape from noise/score changes, whole-path exchange, and
  acceptance using path probabilities under both replicas. Each step has
  a compact equation: the Gaussian noise law with noise/score scales,
  the whole-path swap map, then the path-probability acceptance ratio.
  The full log-weight expansion remains in the implementation reference
  and backup algorithm.
  State 12 replaces the pair and prose with a four-rung tempering ladder,
  with progressively flatter terminal landscapes and neighbouring swaps.
  Its colors and bottom-to-top ordering match the next composite slide;
  the acceptance rule stays visible as the ladder is introduced.
  The completed OPES column stays visible throughout the replica-exchange
  reveals. The old toy introductions (51 and 52) remain unused sources.
* Slide 53 combines the terms as `Phi_r = b_r + log(P_0/P_r)`; rungs are
  described by their sampling laws rather than a physical temperature.
  The backup exchange algorithm uses the same notation and all four path
  statistics `(E,L,Q,D)`. Implementation references, derivation, and numeric
  checks are in `reference/spec/cofolding-acceptance.md`.
* EF-Tu (slide 43) is back in the main talk, after the MAP2K1 results.
  The MAP2K1 and EF-Tu target slides (41 and 43) first show the initial
  structure, then add the FES, then reveal the remaining basin views.
  Structures stay in place throughout the four overlays on each slide.
* The closing summary (slide 26) retains its figures-left / bullets-right
  layout, with the MAP2K1 basin map and EF-Tu ribbon image on the left.
  Three big-picture bullets cover probing cofolding models like molecular
  simulations, evaluation through SuCOS landscapes (linked to Runs N'
  Poses), and post-training toward a Boltzmann generator. MLFF + Boltz-2
  is explicitly labeled ongoing. The summary is a single static slide.
* Acknowledgements sit beneath the summary bullets in both versions;
  there is no separate acknowledgement slide. Official Simons Foundation,
  Mirror/Axon and Lambda logos accompany the Simons Center affiliation,
  Axon access to draft the initial code, and the Lambda Compute Grant.
  Original SVGs, vector PDF conversions and source hashes are saved under
  `figures/intro/acknowledgements/`; the logos retain their original colors
  and aspect ratios.
* All four algorithm listings (11, 12, 13, 18b) are together in backup.
* Slide 10's four-step shooting illustration is now native TikZ in
  `slides/tps-shooting.tex`. Its four rows reveal at the same clicks as before;
  the movie and takeaway follow them. Teal is the retained history, gold the
  proposed future, and dashed grey the discarded future. Step 4 states the
  acceptance decision generally: the cofolding sampler has no A/B reactivity
  restriction (see the backup algorithms).
* The new green/gold/blue ribbons match the EF-Tu figure's palette and use
  experimental ubiquitin NMR models 1 and 7 from
  [PDB 1D3Z](https://www.rcsb.org/structure/1D3Z). These are illustrations,
  not Boltz-2 outputs or a simulated TPS trajectory. Reproduce them with
  `python tools/render_tps_ubiquitin.py` (open-source PyMOL and Pillow).
  The downloaded PDB, source hash, camera and model numbers are saved in
  `figures/intro/tps/`; no coordinates are deformed or interpolated.
* On hosts without the legacy `/scratch` executables in `tools/build.py`,
  build with `mkdir -p build`, then run
  `xelatex -interaction=nonstopmode -halt-on-error -output-directory=build presentation.tex`
  twice and copy `build/presentation.pdf` to `presentation.pdf`.

## Final manuscript, Caltech Deck v6 style, and 27-figure SI update (2026-12-16)

The deck is synchronized with the completed Boltz-2 manuscript
(*What Do Co-Folding Models Learn? Insights from Enhanced Transition Path Sampling*)
and its 27-figure Supplementary Information, adopting the visual pedagogy and
whitespace discipline of `caltech-presentation` (`Deck v6`):

* Submodule location renamed from `talks/jobtalk_allostery` to
  `talks/tps-cofolding-presentation`.
* Shared 15-frame main talk (`presentation.tex` and `presentation-short.tex` via
  `\MainTalkOnly`), opening with the `Deck v6` bio-thrust motivation straight into
  the Runs N' Poses generalization puzzle (`slide-02-motivation.tex`), a full-size
  Molecular Dynamics segue (`slide-03-why-tps.tex`), and inline native-TikZ
  step-by-step diffusion shooting with the noise-space tube proposal
  (`slide-04-tps-shooting.tex`, `tps-crutch.tex`), followed by enhanced TPS theory,
  3-column `1:1` slide-redrawn CVs, pathways, and scaling laws, progressive 2-column
  stage reveals for MAP2K1--FZC and the EF-Tu 5-state cycle plus three zoom-ins
  (Apo, Nucleotides, Aurodox), the 3-axis Interpretability and Evaluations triad with
  Runs N' Poses `% SuCOS` landscapes (`slide-67-rnp-sucos.tex`), and a single combined
  Summary, Outlook, and Acknowledgements slide (`slide-26.tex`).
* Backup appendix slides (`slide-11` through `slide-b13-aurodox-branches`) are kept on
  disk in `slides/` and commented out at the bottom of `presentation.tex` so the
  compiled deck stays lean and focused on the 15-frame main talk.
* Slide-proportioned figures with transparent outer canvases (blended to Metropolis
  `#FAFAFA` with zero floating `#FFFFFF` cards) are generated deterministically by:
  1. `/scratch/mh7373/tps-cofolding/.pixi/envs/default/bin/python tools/import_caltech_v6_assets.py`
  2. `/scratch/mh7373/tps-cofolding/.pixi/envs/default/bin/python tools/extract_slide_panels.py`
  3. `/scratch/mh7373/tps-cofolding/.pixi/envs/default/bin/python tools/make_paper_slide_figures.py`
* Both compiled PDFs follow the `< 20 MB` (`20,000,000` bytes) compilation rule
  in `AGENTS.md`. Build and verify both decks with:
  `/scratch/mh7373/tps-cofolding/.pixi/envs/default/bin/python tools/build.py --audit --strict-size`.
