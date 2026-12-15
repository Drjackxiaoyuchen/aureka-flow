# Reusable SVG and high-resolution PNG export

Choose **Export plot · SVG / PNG** below an Explore plot, or **Export overlay · SVG / PNG** in Compare samples. The dialog captures the currently rendered figure. Changing export settings does not change gates, channels, transforms, compensation, analytical counts or the on-screen display sample.

1. Choose **SVG** for vector marks, axes, labels and saved gate outlines, or **PNG** for a raster image.
2. Set width, height, font size and optional title/note. Blank title uses the sample/population. Source/processing and sampling captions remain automatic. PNG supports 1×, 1.5×, 2× and 3× pixel scales; the summary shows actual pixel dimensions.
3. Choose **Download figure · ZIP** and extract `plot.svg`/`plot.png` with `plot-record.json`.
4. Use **Save export preset** / **Load export preset** to reuse formatting across plots. Presets contain format, dimensions, font, title, note and the optional callout described below. They do not change axes, data, gates or source selection. Presets are JSON, limited to 8 KiB on import, with strict keys/version and text/dimension limits. New presets use version 4 and retain up to four annotation slots. Version-1 presets load with annotations off; version-2 retains its one text/position with arrows off; version-3 retains its one text/arrow without adding more notes.

## Position plot annotations

Expand **Position plot annotations**, choose an annotation in **Edit annotation**, enter text, and select **Include a movable annotation**. Drag the label in the preview or set its X/Y numerically. After clicking or focusing the label, arrow keys move it by 0.01; Shift+arrow moves it by 0.1. Positions stay between 0 and 1. Escape or pointer cancellation during a drag restores its starting position.

X=0 is the left of the plot area and X=1 the right. Y=0 is the bottom and Y=1 the top. These are relative plot positions, independent of the selected detector, scale and data values. Text anchors automatically face inward near an edge. Blank, nonfinite or out-of-range coordinates block download; they are not silently substituted. Text is literal Unicode, limited to one input line of 160 characters, and wraps in the exported figure.

This is a position preview: the final image dimensions, font metrics and wrapping can differ. Inspect the exported SVG/PNG before publication. The optional callout appears in the image and its text/position remain in the preset and figure record. The existing figure note stays in the footer. Moving text does not move saved gates, automatic captions or statistics. Disable the checkbox to omit the callout. Up to four callouts with independent optional arrows are supported per exported plot. **Add annotation** opens a new slot (or reuses the initial empty one); **Remove selected** deletes that slot, and removing the last slot resets it to an empty, disabled annotation. Disabled slots count toward the limit and remain in presets and figure records, including SVG metadata; remove a slot to discard its text before sharing. All callouts share the figure font size. Other notes stay fixed while editing the selected one; selecting it raises it in the position preview. In the final figure later labels draw over earlier labels, with every label above all arrows. Rich text, batch styling and dynamic statistical formulas remain future work. See [figure layouts](FIGURE_LAYOUTS.md) to combine up to four frozen plots.

If the wrapped annotation is too tall for its selected position, download stops with a message. Shorten the text, reduce its font, move Y toward the top/bottom, or increase image height; Aureka does not silently move or truncate the annotation. The check includes estimated line spacing, padding and border space. For example, 160 Chinese characters at font 24 in an 800×700 image do not fit at Y=0.5; with a short title and no footer note they fit at Y=1, or centered in an 800×1100 image.

## Point to a region with an arrow

Within **Position plot annotations**, select **Draw an arrow from this label** and set **Arrow target X/Y**. Both label and target use the plot area: X goes from 0 at the left to 1 at the right, Y from 0 at the bottom to 1 at the top. The purple arrow preview updates as you drag or nudge the text; the target stays fixed. Put the target outside the text box so the arrowhead remains visible. Label and target must be at least 0.02 apart in normalized plot coordinates.

These are picture positions, not detector values or a tracked population. Zooming/changing channels or moving gates does not retarget an arrow. Review it for each new plot. SVG/PNG records and version-4 presets retain the enabled flag and both positions; captured layout panels keep their own frozen settings. Uncheck **Draw an arrow** to keep the text alone, or disable the annotation to omit both. An arrow adds no event selection or statistical inference.

## Vector output and scope

The interactive scatter still uses WebGL for responsiveness. SVG export converts only its existing displayed trace to SVG scatter marks, including the original displayed coordinates/event indices; it does not select a new sample or expand to all events. Density coloring and saved gate shapes are retained. Backgate foreground/background layers retain their separately sampled indices. Unsaved drawings and editor drafts are not exported as saved gates.

Single-sample histograms and comparison overlays use full finite population values and existing bins. Area normalization divides each source’s bin counts by its finite population count; modal normalization divides by that source’s largest bin count. A display window clips the picture, not the analytical counts or histogram construction. Current manual/zoomed axis ranges are retained in the figure record; the preset intentionally does not transfer them onto unrelated coordinates.

Width is 800–2400, height 700–1800 and font size 10–24. PNG output is capped at 16 million pixels; the local ZIP is capped at 32 MB. Long titles/notes wrap within reserved space; captions stay below the axes and inside the image when dimensions change. Combinations leaving insufficient plot space are rejected. Pixel dimensions are explicit, without a promise of physical DPI metadata. Fonts remain text and depend on the receiving system; fonts are not embedded. Large point clouds can produce large SVGs, so PNG may be easier to use for dense plots.

## The figure record

Each ZIP has an image SHA-256 and a JSON record containing export settings, plot traces/coordinates, original displayed event indices where applicable, axis windows, source SHA-256 identities, full-event statistics, the calculation-time analysis specification/revision, effective gates (including source adjustments), template-origin mappings and any original XML workspace hash. Software versions and histogram bins/normalization are included. SVG also embeds the figure record in an XML metadata element; the sidecar adds the final image digest. Both files stay on your computer/browser download destination.

This record describes the rendered snapshot; it is not a project or a full membership/workspace export. Keep project JSON, original FCS and any referenced XML for analytical replay, compensation lineage and complete event selection. The JSON includes plotted event coordinates/indices and source identifiers, so treat the package as an analysis artifact when sharing it. There is no external image-rendering service, trained model, new compensation pass or automatic gate fitting.

## Validation and remaining work

The [6 December ledger](research/runs/2026-12-06-plot-export.md) and [7 December independent review](research/runs/2026-12-07-plot-export-review.md) record actual browser downloads, standard ZIP/XML/PNG verification, vector-coordinate checks, caption bounds and hashes. Run `PYTHONPATH=. python examples/verify_plot_records.py` for a 90,000-event reference separating display sampling from complete-event statistics, histograms and source/gate records. The [7 December annotation ledger](research/runs/2026-12-07-positioned-annotations.md) and [8 December independent acceptance](research/runs/2026-12-08-annotation-review.md) verify pointer/keyboard placement, versioned presets, complete long-text exports and unchanged event coordinates/statistics. Run `node tests/test_plot_export.mjs` for reproducible annotation-size rejection and edge/taller-image reference cases. The [10 December arrow review](research/runs/2026-12-10-callout-arrows.md) adds actual single/layout SVG/PNG, version-1/2/3 file import, fixed-target pointer/keyboard and independently measured SVG arrow-tip checks. These are synthetic validation results. Multiple editable objects, analytical report batching, PDF/TIFF export and exact FlowJo/BD compatibility remain separate work.

The [11 December multi-annotation review](research/runs/2026-12-11-multiple-annotations.md) covers independent slot editing/removal, legacy version-1/2/3 and version-4 file import, hidden-note retention, multiple SVG arrows and unchanged full-event statistics across scatter/histogram/overlay layout snapshots.


For one figure per comparison source using shared axes/bins, choose **Batch each sample · ZIP** in the overlay export dialog. Review counts and hashes before downloading. See [Per-sample histogram figures](HISTOGRAM_BATCH.md); this is separate from frozen multi-panel captures and formatting presets.


Comparison and batch exports now retain [source-specific parameter labels](HISTOGRAM_BATCH.md#source-specific-parameter-labels). Mixed stains are shown explicitly; no stain name is used to remap a detector or recalculate a gate.
