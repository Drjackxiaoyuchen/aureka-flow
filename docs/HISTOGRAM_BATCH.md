# Per-sample histogram figures

Generate one SVG or PNG for every checked comparison sample, using the same full-event bins, normalization and visible axis limits. This is a reviewed snapshot of one comparison; it does not create gates or recalculate compensation.

1. Open **Compare samples**. Check the intended sources, or apply a fully loaded named group. Select the saved population, histogram axis, shared bins and count/area/modal normalization. Review source-specific gate adjustments first.
2. Set any display ranges. Every batch figure uses the current comparison's actual X/Y ranges, including automatic ranges; individual plots do not rescale themselves. A clipped picture still retains the complete histogram and full-event statistics.
3. Choose **Export overlay · SVG / PNG**. Select dimensions, format and formatting. Blank title uses each source filename. A custom title, note and all annotation slots are copied to every sample; check their meaning for the entire selection. Arrows keep picture positions, not population locations.
4. Choose **Batch each sample · ZIP**. Review the requested sources, full FCS hashes, population and finite counts, group/custom selection, gate revision and common axis ranges. Incompatible or missing requested samples block the whole batch; no partial download is produced.
5. Choose **Download reviewed batch · ZIP**. It contains numbered `sample-01.svg`/`.png` files and `batch-record.json`. Numbered names avoid collisions, Unicode/path problems and duplicate filenames; the record maps each image to its actual source. **Back to export settings** lets you revise formatting before reviewing again.

There must be 1–12 samples and at least one compatible nonempty finite histogram. An empty sample is retained as a flat zero histogram when another selected sample has finite events. All-empty comparisons cannot be exported through this workflow. To export more samples, explicitly select smaller batches. Limits are 8 MB for the prepared record, 32 MB total package contents, and the existing 16-million-pixel cap per PNG. Rendering is sequential; failure returns no download and does not skip a sample or downsample bins.

The review stays frozen if the server workspace changes elsewhere. Reopen the overlay export after changes to sources, populations, axes, groups or gates. The captured record identifies the calculation's original comparison selection and all source-specific effective gates, even though each image renders only its indicated source. Named groups are used only when the checked selection exactly matches their loaded, hash-bound members; otherwise the review explicitly says **Custom checked selection**. A selected but unapplied group is not silently substituted.

## Records and reproducibility

The version-1 batch record contains the original comparison analysis, source FCS hashes and import provenance, effective gates and template-source provenance, gate revision, referenced XML hash, compensation/transforms, normalization, exact common bin **edges** and centers, counts and finite denominators, population/parent/total statistics, per-image Plotly figure and formatting, shared axis ranges and SHA-256 hashes of the final images. The original source event order is identified; histogram aggregates do not include per-event memberships. SVG metadata contains its own panel record and that panel's source. The requested comparison analysis remains explicit; it is not relabeled as a new single-sample calculation. PNG provenance is in the sidecar. Disabled annotation text remains in records; remove slots before sharing if their text should be discarded.

Keep the ZIP, original FCS, project and any referenced XML together. This does not add a reusable analytical-template library, multi-panel sample iteration, PDF/TIFF, automatic gate application, live report refresh or FlowJo workspace round trips. Frozen figure layouts and formatting presets remain separate. Fonts depend on the receiving system; physical DPI is not promised. Fluorescence and sorting counts do not establish affinity or cellular potency.

## Synthetic demonstration

Run `PYTHONPATH=. python examples/verify_histogram_batch.py` from the repository with Node installed. It checks 90,000 generated events, independent rectangle masks and exact common bins through the actual preparation module. It does not pretend to render images.

For actual downloads, use **Try synthetic demo data**. Choose linear FSC-A/SSC-A, save a rectangle called **Review cells**, X `[50000,120000)`, Y `[15000,65000)`. Compare all three samples in that population, **Histogram axis X**, 64 bins; follow the steps above. Expected full counts are **27,189 / 27,250 / 27,229**, exceeding the scatter display cap. Check the downloaded SVG or PNG batch with:

```sh
PYTHONPATH=. python examples/verify_histogram_batch.py --package /path/to/downloaded-batch.zip
node tests/test_histogram_batch.mjs
```

The optional package check accepts the deterministic synthetic sources only and independently verifies source hashes, effective gates, full-event bin counts/denominators, shared axes, normalization, image hashes and vector SVG or PNG dimensions. See the [13 December evidence](research/runs/2026-12-13-histogram-batch.md). No authentic instrument compatibility is inferred.


## Source-specific parameter labels

Batch review shows each source’s exact detector, stain and transform label. Each individual figure resolves its X-axis title from that source, for either the analytical X or Y histogram selection; it does not copy the active sample’s stain label. Missing or ambiguous source parameter metadata blocks batching and asks for recalculation. Records retain a plain `histogram_parameter` per panel and `parameter_labels` for the comparison, alongside the unchanged original source metadata.

If checked sources have different literal stains, including a blank, the overlay uses a detector-only shared axis, shows per-source labels in its legend and displays a comparability notice. A single source or identical stains uses its combined label. Case differences and whitespace are retained rather than normalized. These are source annotations; matching labels do not establish matching biology, settings or units. The same numerical bins/axis ranges are retained, and users can deliberately compare differing labels. Custom titles/notes/arrows remain user-authored.

Run `PYTHONPATH=. python examples/verify_histogram_labels.py` for a 90,000-event synthetic reference. `--write-demo /new/directory` creates fresh synthetic FCS files. Upload all three, use linear FITC$-A/FITC-A axes, save an X histogram range named **Selected range** with `[0,29000)`, switch back to scatter, then compare that population with 64 shared bins. Try Histogram axis X and Y, add a **SYNTHETIC source-label reference** note, and export batches. Check a downloaded batch with `--package /path/to/batch.zip`. Three full-event counts are 28,999 each; the Y finite denominator remains distinct. See the [source-label review](research/runs/2026-12-15-source-labels.md).
