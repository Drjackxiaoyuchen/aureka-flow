"""Subset compensation: independent arithmetic and rejected ambiguous contracts."""
import io
import hashlib
import json
import zipfile

import flowio
import flowkit as fk
import numpy as np
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import AnalysisEngine, AxisSpec, GateSpec, ProjectSpec
from aureka_flow.import_review import prepare_embedded_compensation
from aureka_flow.sessions import SessionStore
from examples.verify_compensation_subsets import fixture, NAMES, SPILL


def test_reordered_subset_preserves_full_events_gate_membership_and_replay():
    raw, source, expected = fixture()
    e = AnalysisEngine();info = e.load(raw, 'subset.fcs');rec = e.record(info['id'])
    assert info['compensation_available']
    assert info['import_review']['embedded_matrix_excluded_parameters'] == [NAMES[i] for i in [0, 2, 4, 5]]
    for _ in range(2):
        # Re-preparation and raw/comp switches must always start with raw values.
        assert prepare_embedded_compensation(rec.sample) is None
        np.testing.assert_allclose(e.events(rec, 'fcs'), expected, atol=1e-12, rtol=0, equal_nan=True)
        np.testing.assert_array_equal(e.events(rec, 'raw'), source)
    e.add_gate(GateSpec(name='Selected', kind='range', x=AxisSpec(channel='Signal-A'),
                       compensation='fcs', bounds=[0, 4, None, None]), info['id'])
    mask = (expected[:, 1] >= 0) & (expected[:, 1] < 4)
    np.testing.assert_array_equal(e.mask(rec, 'Selected'), mask)
    e.add_gate(GateSpec(name='Width', parent='Selected', kind='range', x=AxisSpec(channel='Signal-W'),
                       compensation='fcs', bounds=[1, 3, None, None]), info['id'])
    width = mask & (source[:, 2] >= 1) & (source[:, 2] < 3)
    np.testing.assert_array_equal(e.mask(rec, 'Width'), width)
    project = e.project();revision = e.revision
    restored = AnalysisEngine();uid = restored.load(raw, 'renamed.fcs')['id'];restored.restore_project(ProjectSpec(**project))
    np.testing.assert_array_equal(restored.mask(restored.record(uid), 'Selected'), mask)
    np.testing.assert_array_equal(restored.mask(restored.record(uid), 'Width'), width)
    xml, mapping = e.gatingml(rec)
    replay = fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample)
    np.testing.assert_array_equal(replay.get_gate_membership(mapping['Selected']), mask)
    np.testing.assert_array_equal(replay.get_gate_membership(mapping['Width']), width)
    assert e.revision == revision and info['sha256'] == hashlib.sha256(raw).hexdigest()


def matrix_file(value, spill=None):
    h = io.BytesIO()
    flowio.create_fcs(h, [20., 1., 3., 2., 4., 0.] * 3, NAMES,
        opt_channel_names=['', 'Reporter', '', 'Reporter', '', ''],
        metadata_dict={'spillover': value, **({'spill': spill} if spill is not None else {})})
    return h.getvalue()


@pytest.mark.parametrize('value', [
    '0', '2,Signal-A,Signal-A,1,0,0,1', '2,Signal-A,Other-A,1,0,0',
    '2,Signal-A,Other-A,1,0,0,1,99', '2,signal-a,Other-A,1,0,0,1',
    '2,Reporter,Other-A,1,0,0,1', '2,Missing,Other-A,1,0,0,1',
    '2,FSC-A,Other-A,1,0,0,1', '2,Time,Other-A,1,0,0,1',
    '2,Signal-A,Other-A,1,nan,0,1', '2,Signal-A,Other-A,1,inf,0,1',
    '2,Signal-A,Other-A,1,1,1,1',
])
def test_invalid_subset_stays_unusable_without_changing_source(value):
    raw = matrix_file(value);e = AnalysisEngine();info = e.load(raw, 'invalid.fcs');rec = e.record(info['id'])
    assert not info['compensation_available'] and info['compensation_error']
    assert info['import_review']['embedded_matrix_status'] == 'unusable'
    assert info['import_review']['embedded_matrix_detectors'] == []
    np.testing.assert_array_equal(e.events(rec, 'raw'), [[20., 1., 3., 2., 4., 0.]] * 3)
    with pytest.raises(ValueError, match='No usable embedded'):e.events(rec, 'fcs')


def test_equivalent_dual_keywords_may_reorder_only_exact_detector_identities():
    e = AnalysisEngine();info = e.load(matrix_file(SPILL, '2,Signal-A,Other-A,1,0.5,0.25,1'), 'same.fcs')
    assert info['compensation_available'] and info['compensation_error'] is None
    assert info['import_review']['embedded_matrix_detectors'] == ['Other-A', 'Signal-A']
    for spill in ['2,Signal-A,Other-A,1,0.25,0.5,1', '1,Signal-A,1']:
        info = AnalysisEngine().load(matrix_file(SPILL, spill), 'conflict.fcs')
        assert not info['compensation_available'] and 'Conflicting' in info['compensation_error']


def test_subset_contract_metadata_and_compensation_survive_api_bundle(monkeypatch):
    monkeypatch.setattr(server, 'sessions', SessionStore())
    raw, source, expected = fixture()
    with TestClient(server.app) as client:
        info = client.post('/api/upload', files=[('files', ('subset.fcs', raw))]).json()['samples'][0]
        uid = info['id'];metadata = client.get('/api/metadata/' + uid).json()
        assert metadata['spillover_detectors'] == ['Other-A', 'Signal-A']
        spec = {'sample_ids': [uid], 'x': {'channel': 'Signal-A'}, 'y': {'channel': 'Other-A'}, 'compensation': 'fcs'}
        row = client.post('/api/population-table', json=spec).json()['rows'][0]
        assert row['count'] == row['finite_x'] == row['finite_y'] == 65536
        np.testing.assert_allclose([row['mean_x'], row['mean_y']], expected[:, [1, 3]].mean(axis=0), atol=1e-12)
        bundle = client.post('/api/export/bundle?include_events=false', json=spec)
        assert bundle.status_code == 200
        with zipfile.ZipFile(io.BytesIO(bundle.content)) as z:
            sample = json.loads(z.read('project.json'))['samples'][0]
            assert sample['import_review'] == info['import_review']
            assert sample['fcs_metadata']['spillover'] == SPILL
        source_row = client.post('/api/population-table', json={**spec, 'compensation': 'raw'}).json()['rows'][0]
        assert source_row['mean_x'] != row['mean_x']


def test_nonfinite_matrix_input_does_not_change_unlisted_channels():
    raw = matrix_file(SPILL);e = AnalysisEngine();info = e.load(raw, 'nonfinite.fcs');rec = e.record(info['id'])
    source = e.events(rec, 'raw')
    source[0, 1] = np.nan;source[1, 3] = np.inf
    before = source.copy()
    with np.errstate(invalid='ignore'):
        assert prepare_embedded_compensation(rec.sample) is None
        comp = e.events(rec, 'fcs')
    np.testing.assert_array_equal(comp[:, [0, 2, 4, 5]], before[:, [0, 2, 4, 5]])
    assert not np.isfinite(comp[:2, [1, 3]]).any()
    np.testing.assert_array_equal(source, before)
