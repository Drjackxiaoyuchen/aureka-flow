# Adjust a saved gate on its plot

1. Choose a compatible sample, then **Edit** beside a saved population. Choose **Edit scope** (Shared default or This sample only), then **Adjust on plot**.
2. The editor loads that gate's **parent population**, using the gate's saved channels, transforms and compensation. These coordinates can differ from the main plot; the saved settings are shown above the preview.
3. Drag inside the outline to move it. Drag a corner handle to resize a rectangle or axis-aligned ellipse, a polygon handle to move one vertex, or an endpoint to adjust a histogram range. The numeric fields update without saving.
4. Click **Save gate changes** to recalculate the selected scope and its dependent populations. Shared edits preserve existing sample adjustments. One save is one undoable change, regardless of how many gestures you made. **Cancel** discards the draft. Escape during an active drag restores that gesture's starting draft.

The preview's event count describes the **parent**, rather than an unsaved draft's membership. Counts and exports change only after saving. Scatter previews display up to 25,000 events; histogram previews use all finite parent events in 128 bins. Analytical counts always use full-event gate membership. Moving a parent does not translate child geometry: children keep their own saved coordinates and are intersected with the new parent.

The plot and numeric fields are shown side by side on wider screens. Numeric editing remains available for every supported geometric gate, including unbounded ranges/rectangles. A graphical draft requires finite, ordered bounds or a non-collinear polygon. If numeric input becomes unbounded/invalid, the graphical outline clears rather than showing an older draft. Fix the fields to resume a finite preview, or save a valid unbounded gate numerically.

The original gate's kind, parent, channels, transforms and compensation stay fixed. Shared name changes use the existing rename handling; sample-only edits keep the common name. Independent copied gates stay independent. Stale saves are refused by the existing strategy revision check; review a fresh editor after another strategy change.

This release supports whole-gate movement, rectangle/ellipse corner resizing, polygon vertex movement and range endpoints. Vertex insertion/deletion, rotated ellipses, automatic fitting and group ownership remain future extensions. [Source-specific geometry](SAMPLE_GATE_OVERRIDES.md) is now available for the supported geometric gates. Boolean gates use their logical operand editor. Imported instrument XML remains preserved separately from the edited Aureka definitions.

Project JSON and supported GatingML exports preserve the final analytical definition and source hashes. The editor window and unsaved gestures are not serialized. See the [2 December evidence record](research/runs/2026-12-02-graphical-gate-editing.md).
