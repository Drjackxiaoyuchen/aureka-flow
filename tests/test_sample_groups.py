"""Source-bound grouping must not change analytical definitions or membership."""
import io
import json
import zipfile

import numpy as np
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import AnalysisEngine, ComparisonSpec, GateSpec, ProjectSpec, SampleGroupsSpec
from aureka_flow.sessions import SessionStore
from test_analysis import fcs_bytes


def sources(engine):
    data = [fcs_bytes([[i, i * 2] for i in range(start, start + 3)], ("X", "Y")) for start in (0, 1)]
    ids = [engine.load(raw, "same-name.fcs")["id"] for raw in data]
    return data, ids


def selection(ids, name="Controls"):
    return ComparisonSpec(sample_ids=ids, sample_group=name, x={"channel": "X"}, y={"channel": "Y"})


def test_groups_preserve_membership_history_identity_and_allow_overlap():
    e = AnalysisEngine(); _, ids = sources(e)
    e.add_gate(GateSpec(name="Cells", kind="range", x={"channel": "X"}, bounds=(1, 3, None, None)), ids[0])
    hashes = [e.record(uid).digest for uid in ids]
    masks = [e.mask(e.record(uid), "Cells").copy() for uid in ids]
    history, project = e.gate_history(), e.project()
    spec = SampleGroupsSpec(revision=0, groups=[{"name": " Controls ", "source_hashes": hashes},
                                              {"name": "Shared control", "source_hashes": hashes[:1]}])
    e.set_sample_groups(spec)
    assert e.group_revision == 1 and e.sample_groups[0].name == "Controls"
    spec.groups[0].source_hashes.clear()  # engine owns a defensive copy
    assert e.sample_groups[0].source_hashes == hashes
    assert e.gate_history() == history and e.project()["gates"] == project["gates"]
    for uid, expected in zip(ids, masks):
        np.testing.assert_array_equal(e.mask(e.record(uid), "Cells"), expected)
    selected = selection(ids).model_copy(update={"population": "Cells"})
    assert [r["count"] for r in e.compare(selected)["rows"]] == [2, 2]
    assert len(e.population_table(selected)["rows"]) == 4
    e.set_sample_groups(SampleGroupsSpec(revision=1, groups=e.sample_groups))
    assert e.group_revision == 1  # no-op does not invalidate another metadata editor


def test_project_hash_rebinding_missing_sources_and_same_filename_replacement():
    e = AnalysisEngine(); data, ids = sources(e)
    hashes = [e.record(uid).digest for uid in ids]
    e.set_sample_groups(SampleGroupsSpec(revision=0, groups=[{"name": "Controls", "source_hashes": hashes}]))
    project = e.project(); assert project["schema_version"] == 6
    fresh = AnalysisEngine(); fresh.restore_project(ProjectSpec.model_validate(project))
    new = [fresh.load(data[0], "renamed-source.fcs")["id"]]
    with pytest.raises(ValueError, match="do not match"):
        fresh.compare(selection(new))
    new.append(fresh.load(data[1], "same-name.fcs")["id"])
    assert new != ids and len(fresh.compare(selection(new))["rows"]) == 2
    fresh.remove_sample(new[0])
    wrong = fresh.load(fcs_bytes([[9, 9], [8, 8]], ("X", "Y")), "renamed-source.fcs")["id"]
    assert fresh.sample_groups[0].source_hashes == hashes
    with pytest.raises(ValueError, match="do not match"):
        fresh.population_table(selection([wrong, new[1]]))
    reloaded = fresh.load(data[0], "another-name.fcs")["id"]
    assert len(fresh.compare(selection([reloaded, new[1]]))["rows"]) == 2
    with pytest.raises(ValueError, match="do not match"):
        fresh.compare(selection([reloaded, reloaded, new[1]]))


@pytest.mark.parametrize("groups", [
    [{"name": " ", "source_hashes": []}], [{"name": "bad\nname", "source_hashes": []}],
    [{"name": "Controls", "source_hashes": ["A" * 64]}],
    [{"name": "Controls", "source_hashes": ["a" * 64, "a" * 64]}],
    [{"name": "Same", "source_hashes": []}, {"name": " Same ", "source_hashes": []}],
    [{"name": str(i), "source_hashes": []} for i in range(33)],
])
def test_invalid_group_definitions_are_rejected(groups):
    with pytest.raises(ValueError):
        SampleGroupsSpec(revision=0, groups=groups)


def test_stale_groups_and_legacy_project_replacement_are_explicit():
    e = AnalysisEngine(); _, ids = sources(e)
    legacy = e.project(); hashes = [e.record(ids[0]).digest]
    spec = SampleGroupsSpec(revision=0, groups=[{"name": "Controls", "source_hashes": hashes}])
    e.set_sample_groups(spec); before = e.project()["sample_groups"]
    with pytest.raises(ValueError, match="changed"):
        e.set_sample_groups(SampleGroupsSpec(revision=0, groups=[]))
    assert e.project()["sample_groups"] == before
    with pytest.raises(ValueError, match="schema 6"):
        ProjectSpec.model_validate(e.project() | {"schema_version": 5})
    e.restore_project(ProjectSpec.model_validate(legacy))
    assert not e.sample_groups and e.project()["schema_version"] == 1


def test_http_groups_session_isolation_exports_and_clear(monkeypatch):
    monkeypatch.setattr(server, "sessions", SessionStore())
    with TestClient(server.app) as a, TestClient(server.app) as b:
        loaded = a.post('/api/demo').json()['samples']; hashes = [s['sha256'] for s in loaded[:2]]
        group = {"name": "Controls", "source_hashes": hashes}
        result = a.put('/api/sample-groups', json={"revision": 0, "groups": [group]})
        assert result.status_code == 200 and result.json()['revision'] == 1
        assert b.get('/api/state').json()['sample_groups'] == []
        assert a.put('/api/sample-groups', json={"revision": 0, "groups": []}).status_code == 422
        comparison = {"sample_ids": [s['id'] for s in loaded[:2]], "sample_group": "Controls",
                      "x": {"channel": "Expression-A"}, "y": {"channel": "Binding-A"}}
        assert len(a.post('/api/compare', json=comparison).json()['rows']) == 2
        bad = comparison | {"sample_ids": [loaded[0]['id']]}
        assert a.post('/api/compare', json=bad).status_code == 422
        assert a.post('/api/export/population-table', json=bad).status_code == 422
        assert a.post('/api/experiment-template', json=bad).status_code == 422
        assert a.post('/api/export/experiment', json={'analysis': bad}).status_code == 422
        project = a.get('/api/project').json()
        assert project['schema_version'] == 6 and project['sample_groups'] == [group]
        response = a.post('/api/export/bundle', json=comparison)
        assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            assert json.loads(archive.read('project.json'))['sample_groups'] == [group]
            assert json.loads(archive.read('manifest.json'))['analysis']['sample_group'] == 'Controls'
        report = a.post('/api/export/experiment', json={'analysis': comparison})
        assert report.status_code == 200
        with zipfile.ZipFile(io.BytesIO(report.content)) as archive:
            assert json.loads(archive.read('project.json'))['sample_groups'] == [group]
            measurements = json.loads(archive.read('measurements.json'))
            assert [s['processing']['sample_group'] for s in measurements['samples']] == ['Controls', 'Controls']
        assert a.post('/api/project', json=project).status_code == 200
        assert a.get('/api/state').json()['sample_groups'] == [group]
        assert a.delete('/api/session').status_code == 200
        assert a.get('/api/state').json()['sample_groups'] == []
