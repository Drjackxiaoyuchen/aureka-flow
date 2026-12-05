"""Synthetic reference for one-source gate geometry, descendants and export replay.

Run in the installed development environment: python examples/verify_sample_overrides.py
No private data, instrument exports or external services are used.
"""
import hashlib
import io
import json

import flowkit as fk
import numpy as np

from aureka_flow.demo import demo_files
from aureka_flow.engine import (AnalysisEngine, GateEditSpec, GateSpec, ProjectSpec,
                                ViewSpec)


def main():
    engine = AnalysisEngine()
    files = demo_files()
    ids = [engine.load(data, name, "Synthetic override reference")["id"] for name, data in files]
    parent = GateSpec(name="Cells", kind="rectangle", x={"channel": "FSC-A"},
                      y={"channel": "SSC-A"}, bounds=(50000, 120000, 15000, 65000))
    child = GateSpec(name="Child", parent="Cells", kind="rectangle", x=parent.x,
                     y=parent.y, bounds=(65000, 100000, 25000, 50000))
    other = GateSpec(name="Other", kind="range", x=parent.x, bounds=(100000, 140000, None, None))
    either = GateSpec(name="Either", kind="boolean", operation="or", operands=["Cells", "Other"])
    for gate in [parent, child, other, either]:
        engine.add_gate(gate, ids[0])
    baseline = {uid: {g.name: engine.mask(engine.record(uid), g.name).copy()
                      for g in engine.gates} for uid in ids}
    shared = engine.project()["gates"]
    engine.edit_gate("Cells", GateEditSpec(revision=engine.revision, scope="sample",
                     name="Cells", bounds=(78000, 148000, 15000, 65000)), ids[0])
    assert engine.project()["gates"] == shared
    project = ProjectSpec.model_validate(json.loads(json.dumps(engine.project())))
    assert project.schema_version == 7
    restored = AnalysisEngine()
    restored.restore_project(project)
    new_ids = [restored.load(data, "renamed-source.fcs")["id"] for _, data in files]
    assert set(new_ids).isdisjoint(ids)
    rows = []
    for i, (uid, new_uid) in enumerate(zip(ids, new_ids)):
        rec = engine.record(uid)
        x, y = rec.sample.get_events(source="raw")[:, :2].T
        lo, hi = (78000, 148000) if i == 0 else (50000, 120000)
        p = (x >= lo) & (x < hi) & (y >= 15000) & (y < 65000)
        c = p & (x >= 65000) & (x < 100000) & (y >= 25000) & (y < 50000)
        o = (x >= 100000) & (x < 140000)
        expected = {"Cells": p, "Child": c, "Other": o, "Either": p | o}
        xml, mapping = engine.gatingml(rec)
        replay = fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample)
        for name, mask in expected.items():
            np.testing.assert_array_equal(engine.mask(rec, name), mask)
            np.testing.assert_array_equal(restored.mask(restored.record(new_uid), name), mask)
            np.testing.assert_array_equal(replay.get_gate_membership(mapping[name]), mask)
            if i != 0:
                np.testing.assert_array_equal(baseline[uid][name], mask)
        assert engine.population_override_names(rec, "Either") == (["Cells"] if i == 0 else [])
        view = engine.view(ViewSpec(sample_id=uid, population="Child", x=parent.x,
                                   y=parent.y, max_points=100))
        assert view["display_count"] == 100 and view["population_count"] == int(c.sum())
        assert set(view["event_indices"]).issubset(set(np.flatnonzero(c)))
        assert view["median_x"] == float(np.median(x[c]))
        assert view["median_y"] == float(np.median(y[c]))
        population = next(r for r in view["populations"] if r["name"] == "Child")
        assert np.isclose(population["percent_parent"], 100 * c.sum() / p.sum())
        assert rec.digest == hashlib.sha256(files[i][1]).hexdigest()
        rows.append({"source_sha256": rec.digest, "parsed": len(x),
                     "finite_xy": int((np.isfinite(x) & np.isfinite(y)).sum()),
                     "parent": int(p.sum()), "child": int(c.sum()), "either": int((p | o).sum()),
                     "displayed": 100, "child_indices_sha256": hashlib.sha256(
                         np.flatnonzero(c).astype("<i8").tobytes()).hexdigest()})
    engine.reset_gate_override("Cells", ids[0], engine.revision)
    np.testing.assert_array_equal(engine.mask(engine.record(ids[0]), "Child"), baseline[ids[0]]["Child"])
    engine.navigate_gate_history("undo", engine.revision)
    assert engine.gate_overrides
    assert int(engine.mask(engine.record(ids[0]), "Child").sum()) == rows[0]["child"]
    print(json.dumps({"evidence_kind": "synthetic", "schema": 7, "rows": rows,
                      "shared_defaults_unchanged": True, "reset_and_undo": "passed"}, indent=2))


if __name__ == "__main__":
    main()
