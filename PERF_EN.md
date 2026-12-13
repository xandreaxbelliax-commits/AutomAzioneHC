# Performance work — English overview

[Italiano: complete chronological engineering log](PERF.md)

The detailed performance record is kept in Italian to preserve the original measurements and notes. This page summarizes its scope for English-speaking contributors; it is not a substitute for the dated measurements in PERF.md.

## Areas covered

- Canvas rendering: zoom/pan previews, visible-region compositing, cached layers, partial redraws, dense selection outlines and pixel-grid rendering.
- Editing tools: lasso rasterization and closure, magic-wand flood fill, brush/eraser strokes, clone stamps, transform previews, Puppet Warp rendering and contextual fill.
- Layers and video: cached visibility and selection indexes, frame removal, playback, video import/export and progress reporting.
- UI responsiveness: asynchronous image opening and compositing, panel docking, toolbar movement and drag/drop behavior.

## How to read the measurements

Each dated entry describes the input, environment and measurement when available. Results are specific to those workloads and hardware, not a general speed guarantee. Some entries document a discarded approach or a responsiveness tradeoff where total work increased but the UI stayed interactive.

PhotoCraft comparisons are used as design references. AutomAzioneHC uses a Tk/Pillow rendering path, so a PhotoCraft GPU technique is not necessarily a direct implementation match.

For current release notes and user-facing behavior, see the English [README](README.md), [user guide](GUIDE_EN.md) and [release verification notes](INSTALLER-REQUIREMENTS_EN.md).
