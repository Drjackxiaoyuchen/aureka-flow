# Apply a saved gate to a sample group

Use a reviewed, one-time snapshot to reuse one sample’s saved gate shapes on a named selection of other FCS sources. Create a group under **Compare samples → Save checked as group**, then return to **Explore & gate**.

1. Select the source sample and save its gate adjustments first. Unsaved drawings/editor drafts are not copied.
2. Choose **Saved populations → Apply gate to group…**. Select a geometric root and target group. **Include child populations** is checked by default, as with branch copying.
3. Choose **Keep existing adjustments** (default) or **Replace adjustments for selected gates**. Keep preserves each existing source/gate exception; gates without exceptions receive the snapshot. Replace writes the source’s effective geometry to the selected geometric gates on each target.
4. Choose **Review application**. Inspect the exact source hashes, full-event root counts before/after, and numbers of definitions to write, keep or leave unchanged. Changing any choice clears the review.
5. Choose **Apply reviewed geometry**. Every target must validate before anything is saved. **Undo gate** and **Redo gate** reverse/restore the entire application in one step. Cancel leaves all saved gates untouched.

The source stays unchanged even when it belongs to the target group. Sources outside the group stay unchanged. Empty groups, source-only groups, missing exact FCS files and incompatible targets are rejected. Reloading a target, changing groups or editing gates requires a new review. Same filenames cannot substitute for matching source hashes.

## What is copied

Aureka copies saved effective bounds/vertices for range, rectangle, axis-aligned ellipse and polygon gates. A freehand gate is a polygon. Children follow the shared hierarchy; Boolean definitions stay fixed and their membership is recalculated, along with all descendants and dependents. A Boolean node cannot be the template root.

Names, parents, axes, transformations and compensation keep the shared saved definition. A target’s parent outside the selected branch keeps its current geometry; counts can therefore differ across samples. Counts use all events, independently of display downsampling. Parent/total fractions retain their existing denominators. No extra compensation or preprocessing is introduced.

Application pins a snapshot as source-specific geometry, even when it currently equals the shared shape. Later shared edits do not move these exceptions. To return to the shared shape, use the sample-only editor’s reset action. This is a one-time copy, with no automatic group ownership or synchronization. Use **Copy** for a separately named branch or another parent.

## Saving and provenance

Save the project after applying. Schema 8 retains each override’s `template_source_sha256` with its geometry; schemas 1–7 remain readable. A later manual source-only save replaces the snapshot and removes its template-origin tag. The source hash identifies the immediate source FCS, not an immutable template library or a history of every earlier edit.

Comparison/population CSVs and experiment processing records include relevant `gate_template_sources`. Reports retain the effective gate chain, source hashes and original event-index ranges. GatingML contains each source’s resolved strategy and an informational origin comment; it does not preserve the shared/override relationship for reimport. Keep project JSON for that relationship. FCS events are not embedded in a project.

## Scope and evidence

The [5 December ledger](research/runs/2026-12-05-group-gate-templates.md) and [6 December independent acceptance](research/runs/2026-12-06-group-template-review.md) separate synthetic event-mask/API/export checks, browser actions and the still-failing public FlowJo count qualification. Run `PYTHONPATH=. python examples/verify_group_templates.py` for a deterministic 90,000-event keep/replace reference with independent masks, medians, project/GatingML replay and atomic missing-member rejection. This feature does not establish FlowJo event-level equivalence, authentic FACSMelody/FACSChorus compatibility, a live BD connection, automated gate fitting or full workspace interchange.
