"""Reviewed group snapshots: independent event masks, atomicity and provenance."""
import io
import json
import zipfile

import flowkit as fk
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import (AnalysisEngine, ComparisonSpec, GateSpec, GateTemplateSpec,
                                GateTemplateApplySpec, ProjectSpec, SampleGroupsSpec, ViewSpec)
from aureka_flow.sessions import SessionStore
from test_analysis import fcs_bytes
from test_sample_overrides import edit_sample, interval


def setup():
    e = AnalysisEngine()
    data = [fcs_bytes(np.column_stack([np.arange(1200) + shift, np.arange(1200) * 2]), ("X", "Y"))
            for shift in (0, 20, 40, 60)]
    ids = [e.load(raw, "same-name.fcs")["id"] for raw in data]
    e.add_gate(interval(), ids[0])
    e.add_gate(interval("Child", "Cells", 200, 800), ids[0])
    e.add_gate(GateSpec(name="Not child", parent="Cells", kind="boolean", operation="not",
                        operands=["Child"]), ids[0])
    e.set_sample_groups(SampleGroupsSpec(revision=0, groups=[
        {"name": "Treatment", "source_hashes": [e.record(uid).digest for uid in ids[:3]]}]))
    edit_sample(e, ids[0], bounds=(650, 1000, None, None))
    edit_sample(e, ids[1], bounds=(500, 900, None, None))
    return e, ids, data


def saved(e):
    return {k: v for k, v in e.project().items() if k != "created_at"}


def request(e, ids, **changes):
    return GateTemplateSpec.model_validate(dict(revision=e.revision, group_revision=e.group_revision,
        source_sample_id=ids[0], gate_name="Cells", group_name="Treatment") | changes)


def apply(e, spec):
    plan = e.preview_gate_template(spec)
    return e.apply_gate_template(GateTemplateApplySpec(**spec.model_dump(), review_sha256=plan["review_sha256"]))


@pytest.mark.parametrize("policy", ["preserve", "replace"])
def test_reviewed_snapshot_masks_scope_children_boolean_and_single_undo(policy):
    e, ids, _ = setup()
    before, history = saved(e), e.gate_history()
    spec = request(e, ids, policy=policy)
    preview = e.preview_gate_template(spec)
    assert saved(e) == before and e.gate_history() == history
    assert [r["sample_id"] for r in preview["targets"]] == ids[1:3]
    assert preview["source_in_group_kept"]
    assert [g["name"] for g in preview["definitions"]] == ["Cells", "Child"]
    assert preview["targets"][0]["preserved"] == (["Cells"] if policy == "preserve" else [])
    result = apply(e, spec)
    assert e.revision == history["revision"] + 1
    assert e.project()["gates"] == before["gates"]
    for i, uid in enumerate(ids):
        rec = e.record(uid); x = rec.sample.get_events(source="raw")[:, 0]
        lo, hi = (650, 1000) if i in (0, 2) or (i == 1 and policy == "replace") else (500, 900) if i == 1 else (100, 900)
        parent = (x >= lo) & (x < hi)
        child = parent & (x >= 200) & (x < 800)
        for name, expected in [("Cells", parent), ("Child", child), ("Not child", parent & ~child)]:
            np.testing.assert_array_equal(e.mask(rec, name), expected)
            if i in (1, 2):
                row = next(r for r in result["targets"] if r["sample_id"] == uid)
                assert next(p for p in row["populations"] if p["name"] == name)["after_count"] == expected.sum()
        view = e.view(ViewSpec(sample_id=uid, population="Child", x={"channel": "X"}, y={"channel": "Y"}, max_points=100))
        assert view["population_count"] == child.sum() and view["display_count"] == 100
        assert set(view["event_indices"]).issubset(set(np.flatnonzero(child)))
        assert next(p for p in view["populations"] if p["name"] == "Child")["percent_parent"] == pytest.approx(100 * child.sum() / parent.sum())
    after = saved(e)
    e.navigate_gate_history("undo", e.revision)
    assert saved(e) == before
    e.navigate_gate_history("redo", e.revision)
    assert saved(e) == after
    # Reapplying an identical replacement snapshot adds no history or revision.
    if policy == "replace":
        history = e.gate_history(); assert not any(r["written"] for r in apply(e, request(e, ids, policy=policy))["targets"])
        assert e.gate_history() == history


def test_root_only_preserves_child_geometry_and_source_can_be_outside_group():
    e, ids, _ = setup()
    edit_sample(e, ids[0], "Child", bounds=(700, 750, None, None))
    e.set_sample_groups(SampleGroupsSpec(revision=e.group_revision, groups=[
        {"name": "Treatment", "source_hashes": [e.record(ids[2]).digest]}]))
    plan = apply(e, request(e, ids, include_children=False))
    assert not plan["source_in_group_kept"] and len(plan["definitions"]) == 1
    assert not any(o.gate_name == "Child" and o.source_sha256 == e.record(ids[2]).digest for o in e.gate_overrides)
    assert e.mask(e.record(ids[0]), "Child").sum() == 50
    assert e.mask(e.record(ids[2]), "Child").sum() == 150


@pytest.mark.parametrize("changes", [{"revision": 0}, {"group_revision": 0}, {"gate_name": "Missing"},
    {"gate_name": "Not child"}, {"group_name": "Missing"}, {"policy": "duplicate"}])
def test_invalid_or_stale_requests_are_atomic(changes):
    e, ids, _ = setup(); before, history = saved(e), e.gate_history()
    with pytest.raises(ValueError):
        e.preview_gate_template(request(e, ids, **changes))
    assert saved(e) == before and e.gate_history() == history


@pytest.mark.parametrize("case", ["missing", "incompatible", "empty", "source-only", "tampered", "changed-settings", "reloaded"])
def test_all_targets_and_review_binding_validate_before_mutation(case):
    e, ids, data = setup(); spec = request(e, ids); plan = e.preview_gate_template(spec)
    token = plan["review_sha256"]
    if case == "missing":
        e.remove_sample(ids[2])
    elif case == "incompatible":
        # A second target fails after the first target has already been evaluated.
        bad = e.load(fcs_bytes([[1, 2]], ("A", "B")), "incompatible.fcs")["id"]
        e.set_sample_groups(SampleGroupsSpec(revision=e.group_revision, groups=[
            {"name": "Treatment", "source_hashes": [e.record(ids[1]).digest, e.record(bad).digest]}]))
        spec = request(e, ids)
    elif case in ("empty", "source-only"):
        e.set_sample_groups(SampleGroupsSpec(revision=e.group_revision, groups=[
            {"name": "Treatment", "source_hashes": [] if case == "empty" else [e.record(ids[0]).digest]}]))
        spec = request(e, ids)
    elif case == "tampered":
        token = "0" * 64
    elif case == "changed-settings":
        spec = request(e, ids, policy="replace")
    elif case == "reloaded":
        e.remove_sample(ids[2]); e.load(data[2], "same-name.fcs")
    before, history = saved(e), e.gate_history()
    with pytest.raises(ValueError):
        e.apply_gate_template(GateTemplateApplySpec(**spec.model_dump(), review_sha256=token))
    assert saved(e) == before and e.gate_history() == history


@pytest.mark.parametrize("kind", ["rectangle", "ellipse", "polygon"])
def test_template_shapes_project_and_gatingml_replay_against_independent_masks(kind):
    e, ids, data = setup()
    geometry = dict(name="Shape", kind=kind, x={"channel": "X"}, y={"channel": "Y"})
    if kind == "polygon":
        geometry["vertices"] = [(0, 0), (1000, 0), (0, 2000)]
        changed = {"vertices": [(100.25, 100.25), (900.25, 100.25), (100.25, 1700.25)]}
    else:
        geometry["bounds"] = (0, 1000, 0, 2000)
        changed = {"bounds": (100, 900, 100, 1700)}
    e.add_gate(GateSpec(**geometry), ids[0]); edit_sample(e, ids[0], "Shape", **changed)
    apply(e, request(e, ids, gate_name="Shape"))
    project = e.project(); assert project["schema_version"] == 8
    with pytest.raises(ValueError, match="schema 8"):
        ProjectSpec.model_validate(project | {"schema_version": 7})
    fresh = AnalysisEngine(); fresh.restore_project(ProjectSpec.model_validate(project))
    uid = fresh.load(data[2], "renamed.fcs")["id"]; rec = fresh.record(uid)
    x, y = rec.sample.get_events(source="raw").T
    if kind == "rectangle":
        expected = (x >= 100) & (x < 900) & (y >= 100) & (y < 1700)
    elif kind == "ellipse":
        expected = ((x - 500) / 400)**2 + ((y - 900) / 800)**2 <= 1
    else:
        expected = (x >= 100.25) & (y >= 100.25) & ((x - 100.25) / 800 + (y - 100.25) / 1600 <= 1)
    np.testing.assert_array_equal(fresh.mask(rec, "Shape"), expected)
    xml, mapping = fresh.gatingml(rec)
    assert e.record(ids[0]).digest.encode() in xml
    np.testing.assert_array_equal(fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample).get_gate_membership(mapping["Shape"]), expected)
    assert fresh.population_template_sources(rec, "Shape") == {"Shape": e.record(ids[0]).digest}


def test_http_review_apply_session_isolation_and_export_provenance(monkeypatch):
    monkeypatch.setattr(server, "sessions", SessionStore())
    with TestClient(server.app) as a, TestClient(server.app) as b:
        samples = a.post('/api/demo').json()['samples']; uid = samples[0]['id']
        gate = {"name": "Cells", "kind": "range", "x": {"channel": "FSC-A"}, "bounds": [0, 200000, None, None]}
        assert a.post('/api/gates', params={"sample_id": uid}, json=gate).status_code == 200
        assert a.put('/api/gates/Cells', params={"sample_id": uid}, json={"revision": 1, "scope": "sample", "name": "Cells", "bounds": [60000, 100000, None, None]}).status_code == 200
        assert a.put('/api/sample-groups', json={"revision": 0, "groups": [{"name": "Treatment", "source_hashes": [s['sha256'] for s in samples[:2]]}]}).status_code == 200
        spec = dict(revision=2, group_revision=1, source_sample_id=uid, gate_name="Cells", group_name="Treatment")
        preview = a.post('/api/gate-template/preview', json=spec)
        assert preview.status_code == 200
        assert len(a.get('/api/state').json()['gate_overrides']) == 1
        reviewed = spec | {"review_sha256": preview.json()['review_sha256']}
        assert a.post('/api/gate-template/apply', json=spec).status_code == 422
        assert b.post('/api/gate-template/apply', json=reviewed).status_code == 422
        assert a.post('/api/gate-template/apply', json=reviewed).status_code == 200
        assert a.post('/api/gate-template/apply', json=reviewed).status_code == 422
        assert b.get('/api/state').json()['gate_overrides'] == []
        project = a.get('/api/project').json()
        analysis = dict(sample_ids=[s['id'] for s in samples], population="Cells", x={"channel": "FSC-A"})
        response = a.post('/api/export/bundle', json=analysis); assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            assert json.loads(archive.read('project.json'))['gate_overrides'] == project['gate_overrides']
            rows = pd.read_csv(io.BytesIO(archive.read('population-statistics.csv')))
            assert json.loads(rows.iloc[1]['gate_template_sources']) == {"Cells": samples[0]['sha256']}
            assert json.loads(rows.iloc[2]['gate_template_sources']) == {}
            from aureka_flow.demo import demo_files
            for i, (_, raw) in enumerate(demo_files()):
                sample = fk.Sample(io.BytesIO(raw))
                x = sample.get_events(source='raw')[:, sample.get_channel_index('FSC-A')]
                lo, hi = (60000, 100000) if i < 2 else (0, 200000)
                expected = (x >= lo) & (x < hi)
                path = next(n for n in archive.namelist() if n.startswith(f'events/{i+1:02d}_'))
                np.testing.assert_array_equal(pd.read_csv(io.BytesIO(archive.read(path)))['event_index_zero_based'], np.flatnonzero(expected))
        report = a.post('/api/export/experiment', json={"analysis": analysis}); assert report.status_code == 200
        with zipfile.ZipFile(io.BytesIO(report.content)) as archive:
            rows = json.loads(archive.read('measurements.json'))['samples']
            assert rows[1]['processing']['gate_template_sources'] == {"Cells": samples[0]['sha256']}
            assert rows[1]['processing']['gates'][0]['bounds'] == [60000, 100000, None, None]
        assert a.post('/api/project', json=project).status_code == 200


def test_template_transformed_coordinates_apply_embedded_compensation_once():
    e = AnalysisEngine(); ids = []
    for shift in (0, 20):
        values = np.arange(1200, dtype=float) + shift
        # Mixed X = signal + .5 * Y; the independent compensated X is signal.
        raw = fcs_bytes(np.column_stack([values + 25, np.full(1200, 50)]), ("X", "Y"),
                        {"spillover": "2,X,Y,1,0,0.5,1"})
        ids.append(e.load(raw, "synthetic-matrix.fcs")["id"])
    transform = {"kind": "asinh", "t": 262144, "m": 4.5, "a": 0}
    # GatingML asinh uses sinh(M ln 10) / T, normalized by M ln 10.
    def coordinate(v):
        return np.arcsinh(v * np.sinh(4.5 * np.log(10)) / 262144) / (4.5 * np.log(10))
    e.add_gate(GateSpec(name="Signal", kind="range", x={"channel": "X", "transform": transform},
                       compensation="fcs", bounds=(coordinate(100), coordinate(900), None, None)), ids[0])
    edit_sample(e, ids[0], "Signal", bounds=(coordinate(300.25), coordinate(600.25), None, None))
    e.set_sample_groups(SampleGroupsSpec(revision=0, groups=[
        {"name": "Treatment", "source_hashes": [e.record(uid).digest for uid in ids]}]))
    shared = e.project()["gates"]
    apply(e, request(e, ids, gate_name="Signal"))
    for i, uid in enumerate(ids):
        rec = e.record(uid); signal = np.arange(1200) + i * 20
        np.testing.assert_allclose(e.events(rec, "fcs")[:, 0], signal, atol=1e-6)
        np.testing.assert_array_equal(e.mask(rec, "Signal"), (signal >= 300.25) & (signal < 600.25))
    assert e.project()["gates"] == shared


def test_manual_target_save_removes_template_origin_and_reset_restores_shared():
    e, ids, _ = setup(); apply(e, request(e, ids))
    target = e.record(ids[2]); origin = e.record(ids[0]).digest
    assert e.population_template_sources(target, "Not child") == {"Cells": origin, "Child": origin}
    edit_sample(e, ids[2], "Cells", bounds=(400, 500, None, None))
    assert e.population_template_sources(target, "Cells") == {}
    assert e.population_template_sources(target, "Child") == {"Child": origin}
    e.navigate_gate_history("undo", e.revision)
    assert e.population_template_sources(target, "Cells") == {"Cells": origin}
    e.reset_gate_override("Cells", ids[2], e.revision)
    assert e.population_template_sources(target, "Cells") == {}
