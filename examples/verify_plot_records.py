"""Synthetic full-event reference for calculation-time figure records.

Run: python examples/verify_plot_records.py
Checks 90,000 deterministic events; no private or instrument data are used.
"""
import hashlib
import json

import numpy as np

from aureka_flow.demo import demo_files
from aureka_flow.engine import (AnalysisEngine, ComparisonSpec, GateEditSpec,
                                GateSpec, ViewSpec)


def main():
    engine = AnalysisEngine()
    files = demo_files()
    ids = [engine.load(raw, name, "Synthetic plot reference")["id"] for name, raw in files]
    x_axis, y_axis = {"channel": "FSC-A"}, {"channel": "SSC-A"}
    for gate in [GateSpec(name="Cells", kind="rectangle", x=x_axis, y=y_axis,
                         bounds=(50000, 120000, 15000, 65000)),
                 GateSpec(name="Child", parent="Cells", kind="rectangle", x=x_axis,
                         y=y_axis, bounds=(65000, 100000, 25000, 50000))]:
        engine.add_gate(gate, ids[0])
    engine.edit_gate("Cells", GateEditSpec(revision=engine.revision, scope="sample",
                     name="Cells", bounds=(78000, 148000, 15000, 65000)), ids[0])
    before = engine.project()["gates"], engine.project()["gate_overrides"], engine.gate_history()
    rows, selected_values = [], []
    for i, uid in enumerate(ids):
        rec = engine.record(uid)
        x, y = rec.sample.get_events(source="raw")[:, :2].T
        lo, hi = (78000, 148000) if i == 0 else (50000, 120000)
        parent = (x >= lo) & (x < hi) & (y >= 15000) & (y < 65000)
        child = parent & (x >= 65000) & (x < 100000) & (y >= 25000) & (y < 50000)
        np.testing.assert_array_equal(engine.mask(rec, "Child"), child)
        spec = ViewSpec(sample_id=uid, population="Child", x=x_axis, y=y_axis,
                        max_points=100, context_population="Cells")
        view = engine.view(spec)
        record = view["plot_record"]
        assert record["analysis"] == spec.model_dump()
        assert record["event_identity"] == "zero_based_original_FCS_DATA_order"
        assert record["gate_revision"] == engine.revision
        source = record["sources"][0]
        assert source["source"]["sha256"] == hashlib.sha256(files[i][1]).hexdigest()
        assert source["effective_gates"][0]["bounds"] == (lo, hi, 15000, 65000)
        assert source["effective_gates"][1]["parent"] == "Cells"
        assert view["population_count"] == int(child.sum())
        assert view["median_x"] == float(np.median(x[child]))
        assert view["median_y"] == float(np.median(y[child]))
        population = next(p for p in view["populations"] if p["name"] == "Child")
        assert np.isclose(population["percent_parent"], 100 * child.sum() / parent.sum())
        for layer, mask in [(view, child), (view["context"], parent)]:
            indices = np.asarray(layer["event_indices"])
            assert layer["display_count"] == 100 and np.all(mask[indices])
            np.testing.assert_array_equal(layer["x"], x[indices])
            np.testing.assert_array_equal(layer["y"], y[indices])
        hist_spec = spec.model_copy(update={"plot_type": "histogram", "histogram_bins": 64})
        hist_view = engine.view(hist_spec)
        hist = hist_view["histogram"]
        edges = np.linspace(x[parent].min(), x[parent].max(), 65)
        counts, _ = np.histogram(x[child], bins=edges)
        parent_counts, _ = np.histogram(x[parent], bins=edges)
        np.testing.assert_array_equal(hist["edges"], edges)
        np.testing.assert_array_equal(hist["counts"], counts)
        np.testing.assert_array_equal(hist_view["context"]["histogram"]["counts"], parent_counts)
        assert hist["finite_count"] == child.sum() and hist["normalization_count"] == parent.sum()
        np.testing.assert_allclose(hist["percent"], 100 * counts / parent.sum())
        assert hist_view["plot_record"]["analysis"] == hist_spec.model_dump()
        selected_values.append(x[child])
        rows.append({"source_sha256": rec.digest, "parsed": len(x),
                     "finite_xy": int((np.isfinite(x) & np.isfinite(y)).sum()),
                     "parent": int(parent.sum()), "child": int(child.sum()),
                     "displayed_foreground": 100, "displayed_context": 100,
                     "child_indices_sha256": hashlib.sha256(
                         np.flatnonzero(child).astype("<i8").tobytes()).hexdigest()})
    spec = ComparisonSpec(sample_ids=ids, population="Child", x=x_axis, y=y_axis,
                          histogram_axis="x", histogram_bins=64)
    comparison = engine.compare(spec)
    assert comparison["plot_record"]["analysis"] == spec.model_dump()
    edges = np.linspace(min(v.min() for v in selected_values), max(v.max() for v in selected_values), 65)
    for row, histogram, values, reference in zip(comparison["rows"], comparison["histograms"], selected_values, rows):
        counts, _ = np.histogram(values, bins=edges)
        assert not row["error"] and row["count"] == reference["child"]
        assert histogram["finite_count"] == len(values)
        np.testing.assert_array_equal(histogram["counts"], counts)
        np.testing.assert_allclose(histogram["percent"], 100 * counts / len(values))
        np.testing.assert_allclose(histogram["modal"], 100 * counts / counts.max())
    assert before == (engine.project()["gates"], engine.project()["gate_overrides"], engine.gate_history())
    print(json.dumps({"evidence_kind": "synthetic", "rows": rows,
                      "full_event_histograms_and_medians": "passed",
                      "calculation_records_and_original_indices": "passed",
                      "gates_and_history_unchanged": True}, indent=2))


if __name__ == "__main__":
    main()
