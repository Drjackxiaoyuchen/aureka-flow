# Multi-panel figure layouts

Capture up to four independent plots and arrange them into a figure. [Independent browser acceptance on 9 December](research/runs/2026-12-09-layout-review.md) covers capture/reorder/remove, formatting-file round trips, fresh vector SVG and browser Canvas PNG downloads with synthetic data. Capturing stops if a wrapped callout would be truncated; shorten it, change its position or increase the original plot height.

## Assemble a figure

1. Set the sample/population, plot type, channels, transforms, compensation and display window you want in a panel. Saved gates and full-event statistics use their existing analytical settings.
2. Open **Export plot · SVG / PNG**, or the overlay export dialog in Compare samples. Set the panel's title/note, font and up to four positioned callouts with optional arrows. Choose **Add plot to layout** to capture that rendered snapshot.
3. Close **Figure layout** to prepare another plot, then add it in the same way. The top-bar **Figure layout · n/4** button reopens your captured panels.
4. Use **Earlier**, **Later** and **Remove** to arrange up to four panels. Letters A–D follow the current order. Choose one/two columns and equal cell sizes; plots fit with their original aspect ratios preserved. Each plot keeps its own axes and labels. Cells do not imply shared axis limits or transform equivalence.
5. Choose SVG/vector or PNG, then **Download layout · ZIP**. The ZIP uses `plot.svg`/`plot.png` and `plot-record.json`. PNG scale applies to the whole layout; the summary shows the full output dimensions. The 16-million-pixel limit includes padding and panel headings.

Snapshots do not refresh when you change gates, samples or axes. To update a panel, remove it and capture the intended new plot. Capture times and gate revisions appear beside previews and in the record; panels may intentionally reflect different analysis revisions. Unsaved drawings are not saved gates.

The layout lives in this tab until reload; **Save project** excludes it. Reloading warns while panels remain. **Remove all panels** clears this tab's layout, and clearing the workspace clears its layout too. Download before leaving. There is no layout/project import or automatic analysis replay.

## Reuse formatting

**Save layout formatting** / **Load layout formatting** transfer the column count, cell size, image format and scale. These version-1 JSON files contain no panels, source identifiers, analytical axes or gate definitions, and are distinct from the single-plot export preset. Imports have strict keys/types/version and an 8-KiB limit.

Cell width is 800–1400 and height 700–1000. A plot's internal typography is captured using its own export settings, then scaled proportionally into its cell. Inspect output at its intended publication size. Font files are not embedded and physical DPI metadata is not promised. Independent aspect ratios can produce different visible plot heights within equal cells.

## Provenance and limits

Each sidecar panel retains its capture identity, position/cell, original plotted coordinates/event indices, calculation-time source hashes, gate revision, effective gates, compensation/transforms, statistics, histogram bins/normalization and panel export settings. Layout order and output settings are separate. Full-event statistics remain independent of scatter display downsampling.

The SVG embeds a **compact provenance manifest**, including per-panel calculation/statistics/settings and a pointer to the sidecar. Full plotted arrays remain in `plot-record.json`; keep the ZIP contents together. The sidecar includes the final image SHA-256. PNG provenance lives in its sidecar. These are rendered snapshots, not full memberships or complete analytical replay; retain the original FCS/project/XML.

SVG composition keeps the already exported vector marks and namespaces panel IDs/references, including duplicate captures of a graph. It does not remap detectors, merge populations, relink axes or rerun compensation. A 24-MB in-tab snapshot limit and the existing 32-MB ZIP limit can reject dense combinations. Remove a panel or capture a histogram to reduce snapshot size. PNG still retains all plotted arrays in its sidecar, so changing image format does not remove the record-size limit. Nothing is silently downsampled to fit.

The [8 December ledger](research/runs/2026-12-08-figure-layouts.md) and [9 December integration](research/runs/2026-12-09-layout-annotation-integration.md) distinguish automated/offline evidence from the blocked browser checks. This focused grid does not add FlowJo workspace/layout round trips, dynamic batching, linked axes, PDF/TIFF, multiple editable layout objects or a reusable analytical template library.


[Per-sample histogram batches](HISTOGRAM_BATCH.md) are available from the comparison overlay export dialog. They generate individually numbered figures with shared comparison axes/bins after source review; this frozen layout grid does not gain analytical replay or dynamic multi-panel batching.
