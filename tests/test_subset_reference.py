"""Independent synthetic detector-subset references; no vendor equivalence claim."""
import csv
import hashlib
import io
import json
import zipfile

import flowio
import numpy as np
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, GateSpec, ProjectSpec
from aureka_flow.sessions import SessionStore
from aureka_flow.workflows.core.core import analyze_fcs


NAMES = ['FSC-A', 'X ', 'Width-A', 'Y', 'Aux', 'Time']
VALUES = np.array([[100, 40, 9, 8, -2, 10], [110, 80, 8, 16, np.nan, 20],
                   [120, -20, 7, 4, 3, 30], [130, 0, 6, 0, 4, 40]], dtype=float)
YX = '2,Y,X ,1,0.25,0.125,1'
XY = '2,X ,Y,1,0.125,0.25,1'


def fixture(metadata=None, values=VALUES):
    out = io.BytesIO()
    flowio.create_fcs(out, values.ravel().tolist(), NAMES,
                     opt_channel_names=['', 'Same stain', '', 'Same stain', '', ''],
                     metadata_dict={'p2g': '2', 'timestep': '0.01', **(metadata or {'spillover': YX})})
    return out.getvalue()


def reference(values=VALUES):
    # Independent two-equation solution in literal detector order, after gain.
    raw = values.astype(np.float32).astype(float).copy()
    raw[:, 1] /= 2
    raw[:, 5] *= .01
    expected = raw.copy()
    expected[:, 1] = (raw[:, 1] - .25 * raw[:, 3]) / (1 - .25 * .125)
    expected[:, 3] = (raw[:, 3] - .125 * raw[:, 1]) / (1 - .25 * .125)
    return raw, expected


@pytest.mark.parametrize('metadata', [{'spillover': YX}, {'spill': XY}, {'spill': XY, 'spillover': YX}])
def test_exact_subset_order_gain_and_omitted_nonfinite_parameters(metadata):
    data = fixture(metadata); engine = AnalysisEngine(); info = engine.load(data, 'synthetic.fcs')
    assert info['compensation_available'], info['compensation_error']
    rec = engine.record(info['id']); raw, expected = reference()
    assert rec.sample.pnn_labels == NAMES and rec.sample.pns_labels[1] == rec.sample.pns_labels[3]
    for _ in range(3):
        np.testing.assert_allclose(engine.events(rec, 'fcs'), expected, rtol=1e-12, atol=1e-12)
        np.testing.assert_array_equal(engine.events(rec, 'raw'), raw)
    np.testing.assert_array_equal(engine.events(rec, 'fcs')[:, [0, 2, 4, 5]], raw[:, [0, 2, 4, 5]])
    assert info['sha256'] == hashlib.sha256(data).hexdigest()
    assert info['import_review']['source_compensation_state'] == 'unverified'


@pytest.mark.parametrize('spill', ['0', '-1', '1000000000', '2,Y,X ,1,0,0',
    '2,Y,Y,1,0,0,1', '2,Y,X,1,0,0,1', '2,Y,Same stain,1,0,0,1',
    '2,Y,x ,1,0,0,1', '2,Y,Time,1,0,0,1', '2,Y,FSC-A,1,0,0,1',
    '2,Y,X ,1,nan,0,1', '2,Y,X ,1,inf,0,1', '2,Y,X ,1,1,1,1'])
def test_invalid_subset_keeps_source_and_cannot_enable_compensation(spill):
    engine = AnalysisEngine(); info = engine.load(fixture({'spillover': spill}), 'synthetic-bad.fcs')
    assert info['compensation_available'] is False
    assert info['import_review']['embedded_matrix_status'] == 'unusable'
    rec = engine.record(info['id']); np.testing.assert_array_equal(engine.events(rec, 'raw'), reference()[0])
    with pytest.raises(ValueError, match='No usable embedded spillover'):
        engine.events(rec, 'fcs')


def test_different_alias_subsets_are_not_silently_combined():
    info = AnalysisEngine().load(fixture({'spillover': YX, 'spill': '1,Y,1'}), 'conflict.fcs')
    assert info['compensation_available'] is False and 'Conflicting' in info['compensation_error']


def test_subset_membership_project_csv_and_analysis_zip(monkeypatch):
    data = fixture(); engine = AnalysisEngine(); info = engine.load(data, 'synthetic.fcs')
    assert info['compensation_available'], info['compensation_error']
    uid = info['id']; x = AxisSpec(channel='X '); y = AxisSpec(channel='Y')
    engine.add_gate(GateSpec(name='Keep', kind='range', x=x, compensation='fcs', bounds=[0, 30, None, None]), uid)
    expected = reference()[1]; mask = (expected[:, 1] >= 0) & (expected[:, 1] < 30)
    np.testing.assert_array_equal(engine.mask(engine.record(uid), 'Keep'), mask)
    saved = engine.project(); engine.restore_project(ProjectSpec.model_validate(saved))
    np.testing.assert_array_equal(engine.mask(engine.record(uid), 'Keep'), mask)
    monkeypatch.setattr(server, 'sessions', SessionStore(factory=lambda: engine))
    spec = ComparisonSpec(sample_ids=[uid], x=x, y=y, population='Keep', compensation='fcs').model_dump()
    with TestClient(server.app) as client:
        response = client.post('/api/export/events', json={'sample_id': uid, 'x': x.model_dump(),
            'y': y.model_dump(), 'population': 'Keep', 'compensation': 'fcs'})
        assert response.status_code == 200
        rows = list(csv.DictReader(io.StringIO(response.text)))
        assert [int(r['event_index_zero_based']) for r in rows] == np.flatnonzero(mask).tolist()
        np.testing.assert_allclose([float(r['X ']) for r in rows], expected[mask, 1])
        bundle = client.post('/api/export/bundle?include_population_table=true&include_events=false', json=spec)
        assert bundle.status_code == 200
        with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
            project = json.loads(archive.read('project.json'))
            assert project['samples'][0]['sha256'] == hashlib.sha256(data).hexdigest()
            assert project['samples'][0]['fcs_metadata']['spillover'] == YX
            assert b'X ' in archive.read('gates.xml')
            table = list(csv.DictReader(io.StringIO(archive.read('all-populations.csv').decode())))
            assert {r['population']: int(r['count']) for r in table} == {'root': 4, 'Keep': 2}


@pytest.mark.parametrize('state', ['embedded', 'uncompensated', 'already_compensated'])
def test_native_subset_matches_closed_form_and_keeps_identity(tmp_path, state):
    path = tmp_path / 'synthetic.fcs'; data = fixture(); path.write_bytes(data)
    config = {'schema_version': 'yeast-facs-analysis-config/v1', 'sample_id': 'synthetic',
              'evidence_kind': 'synthetic', 'channels': ['X ', 'Y', 'Width-A'],
              'compensation': {'state': state, 'reason': 'Independent synthetic regression'}}
    sample = analyze_fcs(path, config)['samples'][0]
    expected = reference()[1 if state == 'embedded' else 0]
    assert sample['selected_count'] == 4 and sample['processing']['selected_event_ranges'] == [[0, 4]]
    assert sample['source']['sha256'] == hashlib.sha256(data).hexdigest()
    for name in config['channels']:
        assert sample['channels'][name]['median'] == pytest.approx(np.median(expected[:, NAMES.index(name)]))
    assert sample['processing']['source_compensation_state'] == 'unverified'
    assert path.read_bytes() == data


def test_multisource_bundle_keeps_each_distinct_embedded_matrix(monkeypatch):
    import flowkit as fk
    engine = AnalysisEngine()
    first = engine.load(fixture(), 'mixed.fcs')['id']
    second = engine.load(fixture({'spillover': '2,Y,X ,1,0,0,1'}), 'identity.fcs')['id']
    engine.add_gate(GateSpec(name='Keep', kind='range', x=AxisSpec(channel='X '),
                            compensation='fcs', bounds=[-11, 30, None, None]), first)
    masks = {uid: engine.mask(engine.record(uid), 'Keep').copy() for uid in [first, second]}
    assert masks[first].sum() == 2 and masks[second].sum() == 3
    monkeypatch.setattr(server, 'sessions', SessionStore(factory=lambda: engine))
    with TestClient(server.app) as client:
        response = client.post('/api/export/bundle?include_events=false', json={
            'sample_ids': [first, second], 'x': {'channel': 'X '}, 'y': {'channel': 'Y'},
            'compensation': 'fcs', 'population': 'Keep'})
        assert response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            manifest = json.loads(archive.read('manifest.json'))
            files = manifest['gatingml_files']
            assert len(files) == 2, 'Each explicit FCS matrix must be bound to its own source'
            for uid in [first, second]:
                rec = engine.record(uid)
                entry = next(f for f in files if f['sample_sha256'] == rec.digest)
                strategy = fk.parse_gating_xml(io.BytesIO(archive.read(entry['path'])))
                replay = strategy.gate_sample(rec.sample)
                np.testing.assert_array_equal(replay.get_gate_membership(manifest['gate_id_mapping']['Keep']), masks[uid])
