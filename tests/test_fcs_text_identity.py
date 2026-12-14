"""Independent synthetic byte fixtures; no instrument/hardware validation."""
import hashlib
import io
import json
import os
import re
import struct
import zipfile

import flowkit as fk
import numpy as np
import pytest
from fastapi.testclient import TestClient

from aureka_flow import server
from aureka_flow.engine import AnalysisEngine, GateSpec, ProjectSpec
from aureka_flow.fcs_import import read_fcs_text
from aureka_flow.sessions import SessionStore
from aureka_flow.workflows.core import core
from aureka_flow.workflows.core.core import analyze_fcs, inspect_fcs


EVENTS = np.array([[30., 6., 8.], [10., 2., 1.], [20., 4., 4.]])
NAMES = ['FITC$-A', 'FITC-A', 'Time']
SPILL = '2,FITC$-A,FITC-A,1,0.1,0.2,1'


def fcs(names=NAMES, *, delimiter='|', encoding='utf-8', extra=(), padding=0, overrides=None, omit=()):
    """Write explicit HEADER/TEXT and little-endian floats without FlowIO."""
    end = 8192 + EVENTS.size * 4 - 1
    pairs = [('$BYTEORD', '1,2,3,4'), ('$DATATYPE', 'F'), ('$MODE', 'L'), ('$PAR', '3'),
             ('$TOT', '3'), ('$BEGINDATA', '8192'), ('$ENDDATA', str(end)), ('$NEXTDATA', '0'),
             ('$TIMESTEP', '0.25'), ('CREATOR', 'synthetic $ export'),
             ('$FIL', 'synthetic$source.fcs'), ('$SPILLOVER', SPILL)]
    for i, name in enumerate(names, 1):
        pairs += [(f'$P{i}N', name), (f'$P{i}B', '32'), (f'$P{i}R', '262144'), (f'$P{i}E', '0,0'),
                  (f'$P{i}G', '2' if i == 1 else '1'), (f'$P{i}S', 'Reporter$ café')]
    pairs = [(key, (overrides or {}).get(key, value)) for key, value in pairs]
    pairs = [(key, value) for key, value in pairs if key not in omit]
    pairs += list(extra)
    text = (delimiter + delimiter.join(part.replace(delimiter, delimiter*2)
                                      for pair in pairs for part in pair) + delimiter).encode(encoding)
    text += b' ' * padding
    header = b'FCS3.1    ' + ''.join(f'{n:8d}' for n in (58, 57 + len(text), 8192, end, 0, 0)).encode('ascii')
    assert len(header) == 58 and len(header) + len(text) < 8192
    return header + text + b' ' * (8192 - len(header) - len(text)) + struct.pack('<9f', *EVENTS.ravel())


def config(names=NAMES, state='embedded'):
    return {'schema_version': 'yeast-facs-analysis-config/v1', 'sample_id': 'synthetic-text',
            'evidence_kind': 'synthetic', 'channels': names[:2],
            'compensation': {'state': state, 'reason': 'Synthetic reference equations'}}


@pytest.mark.parametrize('entrypoint', ['inspect', 'analyze'])
@pytest.mark.parametrize('mutation', ['overwrite', 'replace'])
def test_native_inspection_rejects_source_change_after_metadata_read(tmp_path, monkeypatch, entrypoint, mutation):
    path = tmp_path / 'synthetic.fcs'
    original = fcs()
    replacement = fcs(overrides={'$P1G': '4'})
    assert len(original) == len(replacement)
    path.write_bytes(original)
    before = path.stat()
    read_header = core._read_header

    def change_after_header(source):
        parsed = read_header(source)
        if mutation == 'replace':
            other = tmp_path / 'replacement.fcs'
            other.write_bytes(replacement)
            # Equal length and mtime must not hide a different source file.
            os.utime(other, ns=(before.st_atime_ns, before.st_mtime_ns))
            other.replace(path)
        else:
            path.write_bytes(replacement)
            # Deterministic even on filesystems with coarse timestamp resolution.
            os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
        return parsed

    monkeypatch.setattr(core, '_read_header', change_after_header)
    with pytest.raises(ValueError, match='input changed during inspection; result discarded'):
        if entrypoint == 'inspect':
            inspect_fcs(path)
        else:
            analyze_fcs(path, config(state='uncompensated'))
    assert path.read_bytes() == replacement


def test_native_inspection_checks_source_after_hashing(tmp_path, monkeypatch):
    path = tmp_path / 'synthetic.fcs'
    path.write_bytes(fcs())
    digest_file = core.sha256_file

    def replace_after_hash(source):
        digest = digest_file(source)
        other = tmp_path / 'replacement.fcs'
        other.write_bytes(fcs(overrides={'$P1G': '4'}))
        other.replace(path)
        return digest

    monkeypatch.setattr(core, 'sha256_file', replace_after_hash)
    with pytest.raises(ValueError, match='input changed during inspection; result discarded'):
        inspect_fcs(path)


def test_stable_native_inspection_and_analysis_keep_source_and_settings(tmp_path):
    path = tmp_path / 'synthetic.fcs'
    data = fcs()
    path.write_bytes(data)
    inspection = inspect_fcs(path)
    sample = analyze_fcs(path, config(state='uncompensated'))['samples'][0]
    assert inspection['source'] == sample['source'] == {
        'basename': path.name, 'sha256': hashlib.sha256(data).hexdigest()}
    assert sample['processing']['detector_settings'] == inspection['channels']
    assert inspection['channels'][0]['gain'] == '2'
    assert sample['channels'][NAMES[0]]['median'] == 10.
    assert sample['processing']['selected_event_ranges'] == [[0, 3]]
    assert path.read_bytes() == data


def test_dollar_detector_collision_restored_before_gain_compensation_and_gating(tmp_path):
    data = fcs(extra=(('$P1S', 'invalid duplicate'),))
    # Even duplicate optional metadata is rejected, rather than silently chosen.
    with pytest.raises(ValueError, match='duplicate metadata'): AnalysisEngine().load(data, 'duplicate.fcs')
    data = fcs();engine = AnalysisEngine();info = engine.load(data, 'synthetic.fcs');rec = engine.record(info['id'])
    assert [c['id'] for c in info['channels']] == NAMES
    assert [c['stain'] for c in info['channels']] == ['Reporter$ café'] * 3
    assert [c['parameter_number'] for c in info['channels']] == [1, 2, 3]
    assert info['sha256'] == hashlib.sha256(data).hexdigest()
    expected = EVENTS / [2., 1., 4.]
    np.testing.assert_array_equal(engine.events(rec, 'raw'), expected)
    corrected = expected.copy();corrected[:, :2] = np.linalg.solve(np.array([[1., .1], [.2, 1.]]).T, expected[:, :2].T).T
    np.testing.assert_allclose(engine.events(rec, 'fcs'), corrected)
    assert rec.sample.metadata['creator'] == 'synthetic $ export'
    assert rec.sample.metadata['fil'] == 'synthetic$source.fcs'
    assert rec.sample.metadata['spillover'] == SPILL
    engine.add_gate(GateSpec(name='Literal channel', kind='range', x={'channel': NAMES[0]},
                             bounds=(8., 16., None, None), compensation='fcs'), info['id'])
    membership = (corrected[:, 0] >= 8.) & (corrected[:, 0] < 16.)
    np.testing.assert_array_equal(engine.mask(rec, 'Literal channel'), membership)
    project = engine.project();assert project['samples'][0]['fcs_metadata']['spillover'] == SPILL
    engine.restore_project(ProjectSpec.model_validate(project))
    xml, ids = engine.gatingml()
    replay = fk.parse_gating_xml(io.BytesIO(xml)).gate_sample(rec.sample)
    np.testing.assert_array_equal(replay.get_gate_membership(ids['Literal channel']), membership)
    path = tmp_path / 'synthetic.fcs';path.write_bytes(data)
    native = analyze_fcs(path, config())['samples'][0]
    for i, name in enumerate(NAMES[:2]): assert native['channels'][name]['median'] == pytest.approx(np.median(corrected[:, i]))
    assert native['processing']['embedded_spillover_sha256'] == hashlib.sha256(SPILL.encode()).hexdigest()
    assert native['processing']['source_compensation_state'] == 'unverified'
    assert path.read_bytes() == data


@pytest.mark.parametrize('delimiter', ['|', '/', '*', '\\', ':'])
def test_escaped_delimiters_unicode_and_value_spaces_remain_literal(tmp_path, delimiter):
    names = ['FL' + delimiter + '1$', 'FL2', 'Time']
    data = fcs(names, delimiter=delimiter, extra=(('NOTE', ' 值 $ / path | 末尾 '),), padding=64)
    info_engine = AnalysisEngine();info = info_engine.load(data, 'escaped.fcs');s = info_engine.record(info['id']).sample
    assert s.pnn_labels == names
    assert s.metadata['note'] == ' 值 $ / path | 末尾 '
    assert s.pns_labels == ['Reporter$ café'] * 3
    path = tmp_path / 'escaped.fcs';path.write_bytes(data)
    assert inspect_fcs(path)['channels'][0]['detector'] == names[0]
    native = analyze_fcs(path, config(names, 'uncompensated'))['samples'][0]
    assert native['channels'][names[0]]['median'] == 10.
    assert read_fcs_text(data)[1] == read_fcs_text(path)[1]


def test_legacy_latin1_values_and_literal_dollars_match_browser_and_native(tmp_path):
    data = fcs(encoding='latin-1')
    e = AnalysisEngine();info = e.load(data, 'legacy.fcs')
    assert info['channels'][0]['stain'] == 'Reporter$ café'
    path = tmp_path / 'legacy.fcs';path.write_bytes(data)
    assert inspect_fcs(path)['channels'][0]['detector'] == NAMES[0]
    assert analyze_fcs(path, config())['samples'][0]['selected_count'] == 3


@pytest.mark.parametrize('pair', [('$P1N', 'other'), ('$p1n', NAMES[0]), ('$P1G', '4'),
                                ('$SPILLOVER', SPILL), ('CREATOR', 'second')])
def test_duplicate_keywords_fail_before_workspace_mutation_in_both_paths(tmp_path, pair):
    data = fcs(extra=(pair,));e = AnalysisEngine()
    with pytest.raises(ValueError, match='duplicate metadata'): e.load(data, 'ambiguous.fcs')
    assert not e.samples
    path = tmp_path / 'ambiguous.fcs';path.write_bytes(data)
    with pytest.raises(ValueError, match='duplicate metadata'): analyze_fcs(path, config())


def test_literal_labels_and_source_order_survive_zip_intake_and_event_export(monkeypatch):
    monkeypatch.setattr(server, 'sessions', SessionStore())
    data = fcs();h = io.BytesIO()
    with zipfile.ZipFile(h, 'w') as z:
        z.writestr('valid.fcs', data)
        z.writestr('ambiguous.fcs', fcs(extra=(('$P1G', '4'),)))
    with TestClient(server.app) as c:
        result = c.post('/api/upload', files=[('files', ('synthetic.zip', h.getvalue()))]).json()
        assert len(result['samples']) == len(result['errors']) == 1
        assert 'ambiguous.fcs' in result['errors'][0]['filename']
        assert 'duplicate metadata' in result['errors'][0]['error']
        info = result['samples'][0];uid = info['id']
        assert [x['id'] for x in info['channels']] == NAMES
        source = c.get('/api/metadata/' + uid).json()
        assert source['fcs_metadata']['p1s'] == 'Reporter$ café'
        response = c.post('/api/export/bundle?include_events=true', json={
            'sample_ids': [uid], 'x': {'channel': NAMES[0]}, 'y': {'channel': NAMES[1]}, 'compensation': 'raw'})
        assert response.status_code == 200, response.text
        with zipfile.ZipFile(io.BytesIO(response.content)) as z:
            sample = json.loads(z.read('project.json'))['samples'][0]
            assert sample['fcs_metadata']['p1n'] == NAMES[0]
            assert sample['source_containers'][0]['member_path'] == 'valid.fcs'
            csv = next(z.read(n).decode() for n in z.namelist() if n.startswith('events/'))
            import csv as csv_module
            rows = list(csv_module.DictReader(io.StringIO(csv)))
            assert [int(r['event_index_zero_based']) for r in rows] == [0, 1, 2]
            assert [float(r[NAMES[0]]) for r in rows] == [15., 5., 10.]
            assert all(r['source_sha256'] == hashlib.sha256(data).hexdigest() for r in rows)


def test_invalid_numeric_dollars_never_become_valid_decoding_metadata(tmp_path):
    # FlowIO 1.3.0 strips this dollar before interpreting P1B as 32.
    data = fcs(overrides={'$P1B': '3$2'})
    e = AnalysisEngine()
    with pytest.raises(ValueError, match='inconsistent DATA-decoding metadata'):
        e.load(data, 'invalid-bits.fcs')
    assert not e.samples
    path = tmp_path / 'invalid-bits.fcs';path.write_bytes(data)
    with pytest.raises(ValueError, match='inconsistent DATA-decoding metadata'):
        analyze_fcs(path, config())


@pytest.mark.parametrize('field,value', [('$P1G', '2$0'), ('$P1E', '4$0,1'),
                                        ('$TIMESTEP', '0.$25')])
def test_invalid_preprocessing_values_are_not_silently_repaired(tmp_path, field, value):
    # FlowKit must interpret the literal gain/amplification/Time metadata,
    # rather than FlowIO's dollar-stripped numeric values.
    data = fcs(overrides={field: value})
    engine = AnalysisEngine()
    with pytest.raises(ValueError):
        engine.load(data, 'invalid-preprocessing.fcs')
    assert not engine.samples
    path = tmp_path / 'invalid-preprocessing.fcs'
    path.write_bytes(data)
    with pytest.raises(ValueError):
        analyze_fcs(path, config())


@pytest.mark.parametrize('field,value', [
    ('$P1G', '0'), ('$P1G', '-2'), ('$P1G', 'nan'), ('$P1G', 'inf'), ('$P1G', '-inf'),
    ('$P1G', '1e309'), ('$P1G', 'invalid'),
    ('$TIMESTEP', '0'), ('$TIMESTEP', '-0.25'), ('$TIMESTEP', 'nan'),
    ('$TIMESTEP', 'inf'), ('$TIMESTEP', '-inf'), ('$TIMESTEP', '1e309'),
    ('$P1E', 'nan,0'), ('$P1E', '0,nan'), ('$P1E', 'inf,1'), ('$P1E', '1,inf'),
    ('$P1E', '-1,1'), ('$P1E', '1,-1'), ('$P1E', '0'), ('$P1E', '0,0,0'),
])
def test_invalid_preprocessing_metadata_rejected_before_sample_creation(tmp_path, field, value):
    data = fcs(overrides={field: value})
    path = tmp_path / 'invalid-preprocessing.fcs'
    path.write_bytes(data)
    # HEADER inspection reports declarations; it does not qualify event decoding.
    assert inspect_fcs(path)['source']['sha256'] == hashlib.sha256(data).hexdigest()
    engine = AnalysisEngine()
    message = 'FCS preprocessing ' + field
    with pytest.raises(ValueError, match=re.escape(message)):
        engine.load(data, path.name)
    assert not engine.samples
    with pytest.raises(ValueError, match=re.escape(message)):
        analyze_fcs(path, config(state='uncompensated'))
    assert path.read_bytes() == data


@pytest.mark.parametrize('omit', [(), ('$P1G', '$P2G', '$P3G', '$P1E', '$P2E', '$P3E', '$TIMESTEP')])
def test_valid_preprocessing_retains_defaults_source_order_and_time_gain_exception(tmp_path, omit):
    data = fcs(overrides={'$P1G': '2e0', '$P3G': '0', '$TIMESTEP': '2.5e-1'}, omit=omit)
    path = tmp_path / 'valid.fcs';path.write_bytes(data)
    e = AnalysisEngine();info = e.load(data, path.name);rec = e.record(info['id'])
    expected = EVENTS if omit else EVENTS / [2., 1., 4.]
    np.testing.assert_array_equal(rec.sample.get_events(source='raw'), expected)
    native = analyze_fcs(path, config(state='uncompensated'))['samples'][0]
    assert native['channels'][NAMES[0]]['median'] == np.median(expected[:, 0])
    assert native['processing']['selected_event_ranges'] == [[0, 3]]
    assert native['source']['sha256'] == info['sha256'] == hashlib.sha256(data).hexdigest()
    if not omit: assert rec.sample.metadata['p3g'] == '0'


def test_unused_timestep_and_measured_nonfinite_events_are_not_repaired(tmp_path):
    names = NAMES[:2] + ['Other']
    data = fcs(names, overrides={'$TIMESTEP': 'nan'})
    # These are DATA measurements, separate from invalid preprocessing settings.
    data = data[:-36] + struct.pack('<9f', float('nan'), 6., 8., 10., 2., 1., 20., 4., 4.)
    path = tmp_path / 'measured-nonfinite.fcs';path.write_bytes(data)
    e = AnalysisEngine();info = e.load(data, path.name);sample = e.record(info['id']).sample
    assert sample.metadata['timestep'] == 'nan' and sample.time_index is None
    expected = EVENTS / [2., 1., 1.];expected[0, 0] = np.nan
    np.testing.assert_array_equal(sample.get_events(source='raw'), expected)
    native = analyze_fcs(path, config(names, 'uncompensated'))['samples'][0]
    assert native['selected_count'] == 3
    assert native['channels'][NAMES[0]]['finite_count'] == 2
    assert native['channels'][NAMES[0]]['median'] == 7.5
    assert native['processing']['selected_event_ranges'] == [[0, 3]]


def test_legacy_log_zero_offset_keeps_pinned_reader_compatibility(tmp_path):
    data = fcs(overrides={'$DATATYPE': 'I', '$P1E': '4,0', '$P1G': '1', '$P1R': '1024'})
    data = data[:-36] + struct.pack('<9I', *EVENTS.astype(int).ravel())
    path = tmp_path / 'legacy-log.fcs';path.write_bytes(data)
    expected = EVENTS / [1., 1., 4.]
    expected[:, 0] = 10 ** (4 * EVENTS[:, 0] / 1024)
    e = AnalysisEngine();info = e.load(data, path.name);sample = e.record(info['id']).sample
    assert sample.metadata['p1e'] == '4,0'
    np.testing.assert_allclose(sample.get_events(source='raw'), expected)
    native = analyze_fcs(path, config(state='uncompensated'))['samples'][0]
    assert native['channels'][NAMES[0]]['median'] == pytest.approx(np.median(expected[:, 0]))
    assert path.read_bytes() == data


def test_invalid_preprocessing_member_does_not_discard_valid_zip_sample(monkeypatch):
    monkeypatch.setattr(server, 'sessions', SessionStore())
    good = fcs();bad = fcs(overrides={'$P1G': 'nan'});h = io.BytesIO()
    with zipfile.ZipFile(h, 'w') as z:
        z.writestr('valid.fcs', good);z.writestr('invalid-gain.fcs', bad)
    with TestClient(server.app) as c:
        response = c.post('/api/upload', files=[('files', ('preprocessing.zip', h.getvalue()))])
        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result['samples']) == len(result['errors']) == 1
        assert result['samples'][0]['sha256'] == hashlib.sha256(good).hexdigest()
        assert 'invalid-gain.fcs' in result['errors'][0]['filename']
        assert 'FCS preprocessing $P1G' in result['errors'][0]['error']


@pytest.mark.parametrize('names', [('Time', 'time', 'Signal-A'), ('time', 'TIME', 'Signal-A')])
@pytest.mark.parametrize('gain', ['nan', '0', '2'])
def test_ambiguous_time_parameters_rejected_without_selecting_last(tmp_path, names, gain):
    data = fcs(names, overrides={'$P1G': gain})
    path = tmp_path / 'ambiguous-time.fcs';path.write_bytes(data)
    assert inspect_fcs(path)['source']['sha256'] == hashlib.sha256(data).hexdigest()
    engine = AnalysisEngine()
    with pytest.raises(ValueError, match='multiple Time parameters are ambiguous'):
        engine.load(data, path.name)
    assert not engine.samples
    with pytest.raises(ValueError, match='multiple Time parameters are ambiguous'):
        analyze_fcs(path, config(list(names), 'uncompensated'))
    assert path.read_bytes() == data


@pytest.mark.parametrize('existing_output', [False, True])
def test_invalid_metadata_cli_preserves_new_or_existing_output(tmp_path, capsys, existing_output):
    from aureka_flow.workflows.core import cli
    path = tmp_path / 'invalid-gain.fcs';path.write_bytes(fcs(overrides={'$P1G':'0'}))
    spec = tmp_path / 'config.json';spec.write_text(json.dumps(config(state='uncompensated')), encoding='utf-8')
    output = tmp_path / 'result.json'
    sentinel = b'Existing result\n'
    if existing_output:output.write_bytes(sentinel)
    code = cli.main(['analyze', str(path), '--config', str(spec), '--output', str(output), '--overwrite'])
    captured = capsys.readouterr()
    assert code == 2 and '$P1G' in captured.err and 'Review' in captured.err
    assert 'Wrote' not in captured.out
    if existing_output:assert output.read_bytes() == sentinel
    else:assert not output.exists()


def test_ambiguous_time_upload_preserves_existing_session_and_gates(monkeypatch):
    monkeypatch.setattr(server, 'sessions', SessionStore())
    with TestClient(server.app) as client, TestClient(server.app) as other:
        loaded = client.post('/api/upload', files=[('files', ('valid.fcs', fcs()))]).json()
        uid = loaded['samples'][0]['id']
        gate = {'name':'Selected','kind':'range','x':{'channel':NAMES[0]},'bounds':[7,16,None,None]}
        assert client.post('/api/gates',params={'sample_id':uid},json=gate).json()['count']==2
        before = client.get('/api/state').json()
        response = client.post('/api/upload', files=[('files', ('ambiguous.fcs', fcs(['Time','time','Signal-A'])))])
        assert response.status_code==200
        result = response.json()
        assert not result['samples'] and len(result['errors'])==1
        assert 'multiple Time parameters are ambiguous' in result['errors'][0]['error']
        after = client.get('/api/state').json()
        for key in ('samples','gates','gate_history'):assert after[key]==before[key]
        assert not other.get('/api/state').json()['samples']


@pytest.mark.parametrize('operation', ['inspect', 'analyze'])
@pytest.mark.parametrize('existing_output', [False, True])
def test_changed_source_cli_preserves_outputs(tmp_path, monkeypatch, capsys, operation, existing_output):
    """A detected race must not publish a fresh result or clobber prior results."""
    from aureka_flow.workflows.core import cli

    source = tmp_path / 'synthetic-café.fcs'
    output = tmp_path / 'result.json'
    source.write_bytes(fcs())
    before = source.stat()
    replacement = fcs(overrides={'$P1G': '4'})
    read_header = core._read_header
    sentinel = b'previous user result\n'
    if existing_output:
        output.write_bytes(sentinel)
    args = [operation, str(source), '--output', str(output)]
    if existing_output:
        args += ['--overwrite']
    if operation == 'analyze':
        config_path = tmp_path / 'config.json'
        config_path.write_text(json.dumps(config(state='uncompensated')), encoding='utf-8')
        args += ['--config', str(config_path)]

    def mutate(path):
        result = read_header(path)
        source.write_bytes(replacement)
        os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
        return result

    monkeypatch.setattr(core, '_read_header', mutate)
    assert cli.main(args) == 2
    captured = capsys.readouterr()
    assert 'input changed during inspection; result discarded' in captured.err
    assert 'Finish exporting' in captured.err
    assert 'Wrote' not in captured.out
    assert output.read_bytes() == sentinel if existing_output else not output.exists()
    assert source.read_bytes() == replacement
