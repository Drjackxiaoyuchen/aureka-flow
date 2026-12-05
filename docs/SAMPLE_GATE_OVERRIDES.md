# Adjust a gate for one FCS source

Use a sample-specific geometry when a saved range, rectangle, axis-aligned ellipse or polygon needs different boundaries on one acquisition.

1. Select the sample and choose **Edit** beside its saved population.
2. Choose **Edit scope → This sample only**. The context identifies the filename and source hash. The common population name is read-only.
3. Enter boundaries/vertices or choose **Adjust on plot** and move the outline/handles. Click **Save gate changes**; Cancel leaves the saved strategy unchanged. Switching scope loads that version and discards unsaved geometry.
4. **Sample adjustment** marks that population on this source. Comparison tables show **Adjusted:** with the relevant geometric gates, including adjusted ancestors or Boolean operands.
5. To remove the exception, reopen it and choose **Use shared gate for this sample**. Undo/Redo covers saves and resets, along with ordinary gate operations.

The first edit of an unadjusted gate opens **Shared default**, preserving the earlier editing behavior. An already-adjusted gate opens **This sample only**. Shared saves update defaults while retaining all saved sample adjustments. Choose the scope deliberately; selecting a group does not change gate ownership.

## Numerical scope and history

Overrides replace geometry only. Gate kind, parent, name, channels, transforms and compensation stay fixed. Sample-specific names, Boolean definitions and compensation changes are not supported by this feature. Boolean populations still recalculate from the effective membership of their saved inputs. A parent edit clips children in their existing coordinates; it does not move child geometry.

All calculations, event CSVs and reports use the full-event effective strategy for each FCS source. The plot preview shows up to 25,000 parent events and does not invent draft counts. Fractions retain their stated parent/total denominators. Display sampling, axis ranges and plot transformations retain their existing behavior. Compensation is applied once through the existing path.

Gate changes and resets share the existing revision check and bounded history (20 changes / 2 MiB, definitions only). Shared renames move override references to the new name. Deletion removes exceptions for removed gates/dependents; Undo restores them. A gate-branch copy includes independent copies of all its source-specific geometries. Project/XML replacement clears old exceptions unless the new project explicitly contains them.

## Identity, persistence and exports

Exceptions use exact source FCS SHA-256, never a filename or temporary browser ID. Removing a source retains its definitions; the population panel reports missing source files. Loading identical bytes, including under another filename/new session ID, reactivates the same adjustment. A same-named file with different bytes uses shared defaults. An exception follows the same acquisition across every named selection group; groups do not create biological replicate identities.

Projects with exceptions use **schema 7** and `gate_overrides` entries with `source_sha256`, `gate_name`, and bounds or vertices. Schemas 1–6 remain readable and projects without exceptions retain their existing schema choice. Older Aureka versions cannot load schema 7. Up to 2,400 source/gate exceptions are supported, alongside the existing 100-gate / 24-loaded-sample limits. Missing sources may remain referenced. FCS events are not embedded; keep the original files.

Analysis ZIPs contain a separate effective GatingML strategy for each selected source whenever exceptions exist. Match `gatingml_files[].sample_sha256` in the manifest to the FCS bytes. Standalone GatingML exports the selected source’s resolved geometry and an informational source-hash comment. GatingML does not encode the shared/default relationship; keep `project.json` to recover it. CSVs identify relevant adjusted gate names, while experiment measurements retain the effective gate chain and original selected-event ranges. The preserved vendor XML remains the original document, separate from edited Aureka definitions.

Try `python examples/verify_sample_overrides.py` in the installed development environment for a deterministic 90,000-event reference covering full-event parent/child/Boolean masks, unchanged defaults, project/GatingML replay, display sampling and reset/undo.

These are Aureka project exceptions; they do not implement FlowJo `.wsp` customization import/export, synchronized group gates, automatic fitting or instrument/live control. Synthetic tests are documented in the [implementation ledger](research/runs/2026-12-04-sample-gate-overrides.md) and [independent review](research/runs/2026-12-05-sample-overrides-review.md), without claiming BD hardware or FlowJo event-level equivalence.

## Apply saved geometry to a group

The [group gate guide](GROUP_GATE_TEMPLATES.md) covers reviewed one-time application, children, keep/replace choices, undo/redo and source provenance. Groups remain named selections; no live synchronization is enabled.
