"""Synthetic full-event reference: groups select sources, not gate definitions.

Run from the repository with PYTHONPATH=. python examples/verify_sample_groups.py.
No instrument exports, private data or external services are used.
"""
import hashlib
import json

import numpy as np

from aureka_flow.demo import demo_files
from aureka_flow.engine import (AnalysisEngine, ComparisonSpec, GateSpec,
                                ProjectSpec, SampleGroupsSpec, ViewSpec)


def main():
    engine = AnalysisEngine()
    files = demo_files()
    ids = [engine.load(data, name, "Synthetic group reference")["id"] for name, data in files]
    gate = GateSpec(name="Cells", kind="rectangle", x={"channel": "FSC-A"},
                    y={"channel": "SSC-A"}, bounds=(50000, 120000, 15000, 65000))
    engine.add_gate(gate, ids[0])
    masks = {uid: engine.mask(engine.record(uid), "Cells").copy() for uid in ids}
    history = engine.gate_history()
    hashes = [engine.record(uid).digest for uid in ids]
    engine.set_sample_groups(SampleGroupsSpec(revision=0, groups=[
        {"name": "Controls", "source_hashes": [hashes[0], hashes[2]]},
        {"name": "Shared control", "source_hashes": [hashes[0]]},
    ]))
    assert engine.gate_history() == history
    assert engine.gates == [gate]
    project = json.loads(json.dumps(engine.project(), ensure_ascii=False))
    assert project["schema_version"] == 6

    fresh = AnalysisEngine()
    fresh.restore_project(ProjectSpec.model_validate(project))
    new_ids = [fresh.load(data, "renamed-source.fcs")["id"] for _, data in files]
    assert set(new_ids).isdisjoint(ids)
    assert fresh.project()["sample_groups"] == project["sample_groups"]
    rows = []
    for old_id, new_id in zip(ids, new_ids):
        rec = fresh.record(new_id)
        events = rec.sample.get_events(source="raw")
        assert rec.sample.pnn_labels[:2] == ["FSC-A", "SSC-A"]
        x, y = events[:, 0], events[:, 1]
        expected = (x >= 50000) & (x < 120000) & (y >= 15000) & (y < 65000)
        np.testing.assert_array_equal(engine.mask(engine.record(old_id), "Cells"), masks[old_id])
        np.testing.assert_array_equal(fresh.mask(rec, "Cells"), expected)
        np.testing.assert_array_equal(masks[old_id], expected)
        view = fresh.view(ViewSpec(sample_id=new_id, population="Cells", x=gate.x,
                                   y=gate.y, max_points=100))
        assert view["display_count"] == 100
        assert view["population_count"] == int(expected.sum())
        assert view["median_x"] == float(np.median(x[expected]))
        assert view["median_y"] == float(np.median(y[expected]))
        assert rec.digest == hashlib.sha256(files[ids.index(old_id)][1]).hexdigest()
        rows.append({"source_sha256": rec.digest, "parsed": len(x),
                     "finite_xy": int((np.isfinite(x) & np.isfinite(y)).sum()),
                     "selected": int(expected.sum()), "displayed": view["display_count"],
                     "indices_sha256": hashlib.sha256(
                         np.flatnonzero(expected).astype("<i8").tobytes()).hexdigest()})

    spec = ComparisonSpec(sample_ids=[new_ids[0], new_ids[2]], sample_group="Controls",
                          x=gate.x, y=gate.y, population="Cells")
    assert [r["count"] for r in fresh.compare(spec)["rows"]] == [rows[0]["selected"], rows[2]["selected"]]
    fresh.remove_sample(new_ids[2])
    try:
        fresh.compare(spec.model_copy(update={"sample_ids": [new_ids[0], new_ids[1]]}))
    except ValueError as exc:
        assert "do not match" in str(exc)
    else:
        raise AssertionError("A different source must not replace a missing group member")
    print(json.dumps({"evidence_kind": "synthetic", "sample_groups": project["sample_groups"],
                      "rows": rows, "substituted_member_rejected": True}, indent=2))


if __name__ == "__main__":
    main()
