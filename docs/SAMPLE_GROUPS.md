# Sample groups

Save frequently used sample selections in **Compare samples**. One source can belong to multiple groups, such as controls, staining panels or acquisition batches. Grouping does not establish biological replicate identity or compatibility between panels; review the existing report metadata and compensation diagnostics.

1. Check the samples to include, then choose **Save checked as group** and enter a unique name.
2. Select a saved group and choose **Apply group**. The overlay and population table use that group’s loaded sources. Selecting the name alone leaves the checked selection unchanged; the note shows whether it matches.
3. To revise membership, check the new samples and choose **Replace members**. The dialog states how many sources will replace the group. Cancel discards the proposed replacement.
4. **Delete group** removes its saved definition after confirmation. Source files, gates and current checkboxes remain. To use a different name, save the selection as a new group and delete the old definition.
5. **Save project** retains the groups. Keep the original FCS files and reload them in a new session; the JSON does not contain events.

## Source identity and missing members

Membership uses the exact FCS file SHA-256, not its filename or temporary browser sample ID. Reloading the same bytes with a different filename resolves the saved member. A same-named file with different bytes does not. Removing a loaded source retains its saved group reference and shows the missing count. Upload the exact missing FCS files before **Apply group** becomes available. An empty group may be saved for later replacement, but cannot be applied as an analysis selection.

Groups are manual selections. The app supports up to 32 uniquely named groups, 80 characters per name and 24 source hashes per group. All groups use shared gate defaults plus each source’s saved [geometry adjustments](SAMPLE_GATE_OVERRIDES.md). Shared edits update the default while preserving those adjustments; sample-only edits affect their exact FCS source in every group. Group changes do not enter gate undo/redo or invalidate numerical results. Automatic keyword groups and group-specific templates remain future work.

## Projects and exports

Projects containing groups without geometry overrides use schema **6**; source-specific overrides require schema **7**. Schema 6 adds `sample_groups` with `name` and `source_hashes`. Existing schemas 1–5 remain readable. Opening a project replaces current groups; opening an older project clears them after the existing replacement confirmation. Older Aureka versions that accept only schemas 1–5 cannot restore a schema-6 project. Projects without groups keep their existing schema selection.

When the selected group exactly matches the checked sources, analysis ZIP manifests include `analysis.sample_group`; the project records all saved group definitions. Experiment-report measurements retain `processing.sample_group`, alongside source hashes and event-index ranges. Custom checked selections that differ from the chosen group are exported as custom selections without that group label. Statistics CSVs also identify relevant sample gate adjustments; save the accompanying project or ZIP for group definitions.

The group-labelled comparison, table, manifest-template and report APIs reject missing or substituted members. Group settings have a separate revision to reject stale metadata writes. Full-event gates, source event indices, compensation, transformations and fraction denominators retain their existing semantics. Groups are neither serialized into GatingML nor imported as FlowJo `.wsp` groups by this feature.

Try `python examples/verify_sample_groups.py` in the installed development environment for a deterministic, explicitly synthetic full-event reference. It checks source rebinding after a project round trip, independent gate membership/statistics, display sampling and rejection of substituted group members.

See the [implementation record](research/runs/2026-12-03-sample-groups.md) and [independent review](research/runs/2026-12-04-sample-groups-review.md) for evidence and remaining instrument limits.

## Apply saved geometry to a group

The [group gate guide](GROUP_GATE_TEMPLATES.md) covers reviewed one-time application, children, keep/replace choices, undo/redo and source provenance. Groups remain named selections; no live synchronization is enabled.
