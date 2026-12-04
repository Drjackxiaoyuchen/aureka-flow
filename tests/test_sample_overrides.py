"""Independent full-event references for source-bound geometric gate exceptions."""
import io
import json
import zipfile

import flowkit as fk
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import (AnalysisEngine, ComparisonSpec, GateCopySpec, GateEditSpec,
                                GateSpec, ProjectSpec, ViewSpec)
from aureka_flow.sessions import SessionStore
from test_analysis import fcs_bytes
from test_bd_workspace import imported


def interval(name="Cells", parent="root", lower=100, upper=900):
    return GateSpec(name=name, parent=parent, kind="range", x={"channel": "X"},
                    bounds=(lower, upper, None, None))


def make_engine():
    engine = AnalysisEngine()
    data = [fcs_bytes(np.column_stack([np.arange(1200) + offset, np.arange(1200) * 2]), ("X", "Y"))
            for offset in (0, 20)]
    ids = [engine.load(raw, "same-name.fcs")["id"] for raw in data]
    engine.add_gate(interval(), ids[0])
    engine.add_gate(interval("Child", "Cells", 200, 800), ids[0])
    return engine, ids, data


def edit_sample(engine, uid, name="Cells", **geometry):
    return engine.edit_gate(name, GateEditSpec(revision=engine.revision, scope="sample", name=name, **geometry), uid)


def test_source_only_full_event_masks_descendants_boolean_denominators_and_history():
    e, ids, _ = make_engine()
    e.add_gate(interval("Other", "root", 300, 1000), ids[0])
    e.add_gate(GateSpec(name="Either", kind="boolean", operation="or", operands=["Cells", "Other"]), ids[0])
    baseline = {uid: {g.name: e.mask(e.record(uid), g.name).copy() for g in e.gates} for uid in ids}
    shared = e.project()["gates"]
    edit_sample(e, ids[0], bounds=(650, 1000, None, None))
    assert e.project()["gates"] == shared
    for uid in ids:
        rec = e.record(uid); x = e.axis(rec, e.gates[0].x, "raw")
        parent = (x >= (650 if uid == ids[0] else 100)) & (x < (1000 if uid == ids[0] else 900))
        child = parent & (x >= 200) & (x < 800)
        either = parent | ((x >= 300) & (x < 1000))
        for name, mask in [("Cells", parent), ("Child", child), ("Either", either)]:
            np.testing.assert_array_equal(e.mask(rec, name), mask)
        if uid == ids[1]:
            for name, mask in baseline[uid].items():
                np.testing.assert_array_equal(e.mask(rec, name), mask)
        view = e.view(ViewSpec(sample_id=uid, population="Child", x={"channel": "X"}, y={"channel": "Y"}, max_points=100))
        assert view["population_count"] == child.sum() and view["display_count"] == 100
        assert set(view["event_indices"]).issubset(set(np.flatnonzero(child)))
        row = next(p for p in view["populations"] if p["name"] == "Child")
        assert row["percent_parent"] == pytest.approx(100 * child.sum() / parent.sum())
        assert e.population_override_names(rec, "Either") == (["Cells"] if uid == ids[0] else [])
    e.navigate_gate_history("undo", e.revision)
    assert not e.gate_overrides
    np.testing.assert_array_equal(e.mask(e.record(ids[0]), "Cells"), baseline[ids[0]]["Cells"])
    e.navigate_gate_history("redo", e.revision)
    assert e.mask(e.record(ids[0]), "Child").sum() == 150
    e.reset_gate_override("Cells", ids[0], e.revision)
    assert not e.gate_overrides
    e.navigate_gate_history("undo", e.revision)
    assert e.mask(e.record(ids[0]), "Child").sum() == 150


@pytest.mark.parametrize("kind", ["rectangle", "ellipse", "polygon"])
def test_geometry_replay_uses_independent_source_specific_reference(kind):
    e, ids, _ = make_engine()
    base = dict(name="Geometry", kind=kind, x={"channel": "X"}, y={"channel": "Y"})
    if kind == "polygon":
        base["vertices"] = [(0, 0), (1000, 0), (0, 2000)]
        changed = {"vertices": [(100.25, 100.25), (900.25, 100.25), (100.25, 1700.25)]}
    else:
        base["bounds"] = (0, 1000, 0, 2000)
        changed = {"bounds": (100, 900, 100, 1700)}
    e.add_gate(GateSpec(**base), ids[0]); before = e.mask(e.record(ids[1]), "Geometry").copy()
    edit_sample(e, ids[0], "Geometry", **changed)
    rec = e.record(ids[0]); x, y = rec.sample.get_events(source="raw").T
    if kind == "rectangle":
        expected = (x >= 100) & (x < 900) & (y >= 100) & (y < 1700)
    elif kind == "ellipse":
        expected = ((x - 500) / 400)**2 + ((y - 900) / 800)**2 <= 1
    else:
        expected = (x >= 100.25) & (y >= 100.25) & ((x - 100.25) / 800 + (y - 100.25) / 1600 <= 1)
        # Synthetic values do not lie on the polygon's sloped edge.
        assert not np.any(np.isclose((x - 100.25) / 800 + (y - 100.25) / 1600, 1))
    np.testing.assert_array_equal(e.mask(rec, "Geometry"), expected)
    np.testing.assert_array_equal(e.mask(e.record(ids[1]), "Geometry"), before)
    for uid in ids:
        rec = e.record(uid); xml, mapping = e.gatingml(rec)
        replay = fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample)
        np.testing.assert_array_equal(replay.get_gate_membership(mapping["Geometry"]), e.mask(rec, "Geometry"))
    effective = e.effective_gates(e.record(ids[0]))
    if kind == "polygon":
        effective[-1].vertices.clear()
        assert len(e.gate_overrides[0].vertices) == 3


def test_shared_rename_copy_delete_preserve_independent_source_exceptions():
    e, ids, _ = make_engine(); edit_sample(e, ids[0], bounds=(650, 1000, None, None))
    e.edit_gate("Cells", GateEditSpec(revision=e.revision, name="Reviewed", bounds=(300, 700, None, None)), ids[0])
    assert e.gate_overrides[0].gate_name == "Reviewed" and e.gates[1].parent == "Reviewed"
    assert e.mask(e.record(ids[0]), "Reviewed").sum() == 350
    assert e.mask(e.record(ids[1]), "Reviewed").sum() == 400
    copied = e.copy_gate("Reviewed", GateCopySpec(revision=e.revision, name="Copy"), ids[0])
    np.testing.assert_array_equal(e.mask(e.record(ids[0]), "Copy"), e.mask(e.record(ids[0]), "Reviewed"))
    edit_sample(e, ids[0], "Reviewed", bounds=(400, 500, None, None))
    assert e.mask(e.record(ids[0]), "Copy").sum() == 350
    e.delete_gate("Reviewed", e.revision)
    assert [o.gate_name for o in e.gate_overrides] == ["Copy"]
    e.navigate_gate_history("undo", e.revision)
    assert {o.gate_name for o in e.gate_overrides} == {"Reviewed", "Copy"}
    assert copied["copied"] == ["Copy", "Child copy"]


def test_transformed_xml_compensation_once_and_hash_bound_project_roundtrip():
    values = np.linspace(-200, 3000, 1000)
    e, rec, _ = imported(np.column_stack([values + 25, np.full(1000, 50)]), log_gate=True)
    original = e.gates[0].model_dump(); source = e.project()["workspace"]
    edit_sample(e, rec.uid, "Signal", bounds=(.3, .55, None, None))
    # W=0 Logicle has this independent inverse; XML fixture compensation is X - 0.5*Y.
    t, m = 262144, 4.5
    lo, hi = [t * np.sinh(m * np.log(10) * q) / np.sinh(m * np.log(10)) for q in (.3, .55)]
    expected = (values >= lo) & (values < hi)
    np.testing.assert_allclose(e.events(rec, "xml")[:, 0], values, atol=2e-4)
    np.testing.assert_array_equal(e.mask(rec, "Signal"), expected)
    assert e.gates[0].model_dump() == original and e.project()["workspace"] == source
    xml, mapping = e.gatingml(rec)
    np.testing.assert_array_equal(fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample).get_gate_membership(mapping["Signal"]), expected)
    saved = ProjectSpec.model_validate(e.project()); restored = AnalysisEngine()
    restored.restore_project(saved)
    from test_bd_workspace import fcs
    uid = restored.load(fcs(np.column_stack([values + 25, np.full(1000, 50)])), "renamed.fcs")["id"]
    np.testing.assert_array_equal(restored.mask(restored.record(uid), "Signal"), expected)


def test_override_noop_and_project_validation_are_atomic():
    e, ids, _ = make_engine()
    edit_sample(e, ids[0], bounds=(650, 1000, None, None))
    before = e.gate_history(); edit_sample(e, ids[0], bounds=(650, 1000, None, None))
    assert e.gate_history() == before
    saved = e.project(); override = saved["gate_overrides"][0]
    for bad in [[override, override], [override | {"gate_name": "Missing"}],
                [override | {"source_sha256": "A" * 64}], [override | {"bounds": [2, 1, None, None]}]]:
        with pytest.raises(ValueError):
            ProjectSpec.model_validate(saved | {"gate_overrides": bad})
    assert e.gate_history() == before and e.project()["gate_overrides"] == [override]


def test_gatingml_generated_identifier_cannot_receive_another_gates_override():
    e, ids, _ = make_engine()
    # The second human name intentionally equals the first gate's exported ID.
    e.add_gate(interval("g001_Cells", lower=0, upper=1100), ids[0])
    edit_sample(e, ids[0], "g001_Cells", bounds=(400, 500, None, None))
    rec = e.record(ids[0]); xml, mapping = e.gatingml(rec)
    result = fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample)
    for name in ["Cells", "Child", "g001_Cells"]:
        np.testing.assert_array_equal(result.get_gate_membership(mapping[name]), e.mask(rec, name))
    assert rec.digest.encode() in xml


def test_project_rebinds_missing_hashes_and_legacy_restore_clears_exceptions():
    e, ids, data = make_engine(); legacy = e.project()
    edit_sample(e, ids[0], bounds=(650, 1000, None, None)); saved = e.project()
    assert saved["schema_version"] == 7
    with pytest.raises(ValueError, match="schema 7"):
        ProjectSpec.model_validate(saved | {"schema_version": 6})
    fresh = AnalysisEngine(); fresh.restore_project(ProjectSpec.model_validate(saved))
    wrong = fresh.load(fcs_bytes([[999, 0], [100, 0]], ("X", "Y")), "same-name.fcs")["id"]
    assert not fresh.population_override_names(fresh.record(wrong), "Child")
    uid = fresh.load(data[0], "renamed.fcs")["id"]
    assert uid != ids[0] and fresh.mask(fresh.record(uid), "Child").sum() == 150
    fresh.remove_sample(uid); assert fresh.gate_overrides
    uid = fresh.load(data[0], "reloaded.fcs")["id"]
    assert fresh.mask(fresh.record(uid), "Child").sum() == 150
    fresh.restore_project(ProjectSpec.model_validate(legacy)); assert not fresh.gate_overrides


@pytest.mark.parametrize("changes", [
    {"name": "Rename", "bounds": [1, 2, None, None]}, {"bounds": [2, 1, None, None]},
    {"vertices": [(0, 0), (1, 0), (0, 1)]}, {"bounds": [0, 2, None, None], "operation": "or"}, {},
])
def test_invalid_or_stale_sample_edits_leave_history_and_definitions_atomic(changes):
    e, ids, _ = make_engine(); before = (e._gate_snapshot(e.gates, e.gate_overrides), e.gate_history())
    with pytest.raises(ValueError):
        e.edit_gate("Cells", GateEditSpec.model_validate({"revision": e.revision, "scope": "sample", "name": "Cells"} | changes), ids[0])
    assert (e._gate_snapshot(e.gates, e.gate_overrides), e.gate_history()) == before
    with pytest.raises(ValueError, match="changed"):
        e.edit_gate("Cells", GateEditSpec(revision=e.revision - 1, scope="sample", name="Cells", bounds=(1, 2, None, None)), ids[0])


def test_http_exports_effective_masks_geometry_provenance_and_session_isolation(monkeypatch):
    monkeypatch.setattr(server, "sessions", SessionStore())
    with TestClient(server.app) as a, TestClient(server.app) as other:
        samples = a.post('/api/demo').json()['samples']; uid = samples[0]['id']
        gate = {"name": "Scatter", "kind": "range", "x": {"channel": "FSC-A"}, "bounds": [0, 200000, None, None]}
        assert a.post('/api/gates', params={"sample_id": uid}, json=gate).status_code == 200
        revision = a.get('/api/state').json()['gate_history']['revision']
        edit = {"revision": revision, "scope": "sample", "name": "Scatter", "bounds": [60000, 100000, None, None]}
        assert a.put('/api/gates/Scatter', params={"sample_id": uid}, json=edit).status_code == 200
        assert other.get('/api/state').json()['gate_overrides'] == []
        assert a.put('/api/gates/Scatter', params={"sample_id": uid}, json=edit).status_code == 422
        spec = {"sample_ids": [s['id'] for s in samples], "population": "Scatter", "x": {"channel": "FSC-A"}}
        bundle = a.post('/api/export/bundle', json=spec); assert bundle.status_code == 200
        project = a.get('/api/project').json(); assert project['schema_version'] == 7
        with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
            assert json.loads(archive.read('project.json'))['gate_overrides'] == project['gate_overrides']
            manifest = json.loads(archive.read('manifest.json')); assert len(manifest['gatingml_files']) == 3
            assert 'gates.xml' not in archive.namelist()
            rows = pd.read_csv(io.BytesIO(archive.read('population-statistics.csv')))
            assert json.loads(rows.iloc[0]['sample_gate_overrides']) == ['Scatter']
            assert json.loads(rows.iloc[1]['sample_gate_overrides']) == []
            for i, source in enumerate(samples):
                entry = manifest['gatingml_files'][i]; assert entry['sample_sha256'] == source['sha256']
                xml = fk.parse_gating_xml(io.BytesIO(archive.read(entry['path'])))
                # Independently regenerate deterministic public synthetic bytes; never open private FCS.
                from aureka_flow.demo import demo_files
                raw = demo_files()[i][1]
                sample = fk.Sample(io.BytesIO(raw), sample_id=source['sha256'])
                values = sample.get_events(source='raw')[:, sample.get_channel_index('FSC-A')]
                lo, hi = (60000, 100000) if i == 0 else (0, 200000)
                expected = (values >= lo) & (values < hi)
                replay = xml.gate_sample(sample).get_gate_membership(manifest['gate_id_mapping']['Scatter'])
                np.testing.assert_array_equal(replay, expected)
                event_path = next(n for n in archive.namelist() if n.startswith(f'events/{i+1:02d}_'))
                indices = pd.read_csv(io.BytesIO(archive.read(event_path)))['event_index_zero_based'].to_numpy()
                np.testing.assert_array_equal(indices, np.flatnonzero(expected))
        report = a.post('/api/export/experiment', json={"analysis": spec}); assert report.status_code == 200
        with zipfile.ZipFile(io.BytesIO(report.content)) as archive:
            records = json.loads(archive.read('measurements.json'))['samples']
            assert records[0]['processing']['gates'][0]['bounds'] == edit['bounds']
            assert records[1]['processing']['gates'][0]['bounds'] == gate['bounds']
        assert a.post('/api/project', json=project).status_code == 200
        revision = a.get('/api/state').json()['gate_history']['revision']
        response = a.request('DELETE', '/api/gates/Scatter/override', params={"sample_id": uid}, json={"revision": revision})
        assert response.status_code == 200 and not a.get('/api/state').json()['gate_overrides']
        assert a.delete('/api/session').status_code == 200
