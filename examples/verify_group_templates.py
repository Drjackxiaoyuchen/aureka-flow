"""Independent synthetic reference for reviewed group geometry snapshots.

Run: python examples/verify_group_templates.py
Uses 90,000 deterministic demo events under both policies; no vendor/private data.
"""
import hashlib
import io
import json

import flowkit as fk
import numpy as np

from aureka_flow.demo import demo_files
from aureka_flow.engine import (AnalysisEngine, GateEditSpec, GateSpec,
                                GateTemplateApplySpec, GateTemplateSpec,
                                ProjectSpec, SampleGroupsSpec, ViewSpec)


def snapshot(engine):
    return {key: engine.project()[key] for key in ("gates", "gate_overrides")}


def run_policy(files, policy):
    engine = AnalysisEngine()
    ids = [engine.load(data, name)["id"] for name, data in files]
    axis = {"channel": "FSC-A"}
    y_axis = {"channel": "SSC-A"}
    for gate in [
        GateSpec(name="Cells", kind="rectangle", x=axis, y=y_axis,
                 bounds=(50000, 120000, 15000, 65000)),
        GateSpec(name="Child", parent="Cells", kind="rectangle", x=axis, y=y_axis,
                 bounds=(65000, 100000, 25000, 50000)),
        GateSpec(name="Not child", parent="Cells", kind="boolean",
                 operation="not", operands=["Child"]),
    ]:
        engine.add_gate(gate, ids[0])
    for uid, name, bounds in [
        (ids[0], "Cells", (78000, 148000, 15000, 65000)),
        (ids[0], "Child", (85000, 98000, 30000, 45000)),
        (ids[1], "Cells", (60000, 105000, 20000, 55000)),
    ]:
        engine.edit_gate(name, GateEditSpec(revision=engine.revision, scope="sample",
                         name=name, bounds=bounds), uid)
    hashes = [engine.record(uid).digest for uid in ids]
    engine.set_sample_groups(SampleGroupsSpec(revision=0, groups=[
        {"name": "Review · 组", "source_hashes": hashes}]))
    before, history = snapshot(engine), engine.gate_history()
    spec = GateTemplateSpec(revision=engine.revision, group_revision=engine.group_revision,
                            source_sample_id=ids[0], gate_name="Cells",
                            group_name="Review · 组", policy=policy)
    plan = engine.preview_gate_template(spec)
    assert snapshot(engine) == before and engine.gate_history() == history
    assert [r["sha256"] for r in plan["targets"]] == hashes[1:]
    assert plan["source_in_group_kept"]
    engine.apply_gate_template(GateTemplateApplySpec(**spec.model_dump(),
                              review_sha256=plan["review_sha256"]))
    after = snapshot(engine)
    assert after["gates"] == before["gates"]
    assert [o for o in after["gate_overrides"] if o["source_sha256"] == hashes[0]] == [
        o for o in before["gate_overrides"] if o["source_sha256"] == hashes[0]]
    assert engine.revision == history["revision"] + 1
    project = ProjectSpec.model_validate(json.loads(json.dumps(engine.project(), ensure_ascii=False)))
    assert project.schema_version == 8
    restored = AnalysisEngine()
    restored.restore_project(project)
    fresh_ids = [restored.load(data, "same-renamed-file.fcs")["id"] for _, data in files]
    assert set(fresh_ids).isdisjoint(ids)
    rows = []
    for i, (uid, fresh_uid) in enumerate(zip(ids, fresh_ids)):
        rec = engine.record(uid)
        x, y = rec.sample.get_events(source="raw")[:, :2].T
        if i == 1 and policy == "preserve":
            parent = (x >= 60000) & (x < 105000) & (y >= 20000) & (y < 55000)
        else:
            parent = (x >= 78000) & (x < 148000) & (y >= 15000) & (y < 65000)
        child = parent & (x >= 85000) & (x < 98000) & (y >= 30000) & (y < 45000)
        expected = {"Cells": parent, "Child": child, "Not child": parent & ~child}
        xml, mapping = engine.gatingml(rec)
        replay = fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample)
        for name, mask in expected.items():
            np.testing.assert_array_equal(engine.mask(rec, name), mask)
            np.testing.assert_array_equal(restored.mask(restored.record(fresh_uid), name), mask)
            np.testing.assert_array_equal(replay.get_gate_membership(mapping[name]), mask)
            if i:
                row = plan["targets"][i - 1]
                assert next(p for p in row["populations"] if p["name"] == name)["after_count"] == int(mask.sum())
        view = engine.view(ViewSpec(sample_id=uid, population="Child", x=axis,
                                   y=y_axis, max_points=100))
        assert view["display_count"] == 100 and view["population_count"] == int(child.sum())
        assert set(view["event_indices"]).issubset(set(np.flatnonzero(child)))
        assert view["median_x"] == float(np.median(x[child]))
        assert view["median_y"] == float(np.median(y[child]))
        fraction = next(p for p in view["populations"] if p["name"] == "Child")["percent_parent"]
        assert np.isclose(fraction, 100 * child.sum() / parent.sum())
        origins = {} if i == 0 else {"Child": hashes[0]}
        if i and (i == 2 or policy == "replace"):
            origins["Cells"] = hashes[0]
        assert engine.population_template_sources(rec, "Not child") == origins
        assert rec.digest == hashlib.sha256(files[i][1]).hexdigest()
        rows.append({"source_sha256": rec.digest, "parsed": len(x),
                     "finite_xy": int((np.isfinite(x) & np.isfinite(y)).sum()),
                     "parent": int(parent.sum()), "child": int(child.sum()),
                     "not_child": int((parent & ~child).sum()), "displayed": 100,
                     "template_sources": origins,
                     "child_indices_sha256": hashlib.sha256(
                         np.flatnonzero(child).astype("<i8").tobytes()).hexdigest()})
    engine.navigate_gate_history("undo", engine.revision)
    assert snapshot(engine) == before
    engine.navigate_gate_history("redo", engine.revision)
    assert snapshot(engine) == after
    # A removed target must invalidate its earlier review without partial writes.
    spec = spec.model_copy(update={"revision": engine.revision})
    plan = engine.preview_gate_template(spec)
    engine.remove_sample(ids[2])
    before_rejection, history = snapshot(engine), engine.gate_history()
    try:
        engine.apply_gate_template(GateTemplateApplySpec(**spec.model_dump(),
                                  review_sha256=plan["review_sha256"]))
    except ValueError as error:
        assert "exact FCS" in str(error)
    else:
        raise AssertionError("Missing exact group member was accepted")
    assert snapshot(engine) == before_rejection and engine.gate_history() == history
    return {"policy": policy, "rows": rows, "atomic_missing_member_rejection": True,
            "single_step_undo_redo": True, "shared_defaults_and_source_unchanged": True}


def main():
    files = demo_files()
    print(json.dumps({"evidence_kind": "synthetic", "schema": 8,
                      "policies": [run_policy(files, p) for p in ("preserve", "replace")]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
