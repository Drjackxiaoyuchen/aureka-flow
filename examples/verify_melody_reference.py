"""Read-only import check for the public Zenodo 5174952 Melody-labelled FCS.

Obtain the exact permitted file separately; see docs/research/fixtures/.
Run: PYTHONPATH=. python examples/verify_melody_reference.py /path/210324_PBS1.fcs
This adds no network access, file repair, vendor workspace or hardware qualification.
"""
import argparse
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np

from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, ViewSpec
from aureka_flow.fcs_import import read_fcs_text
from aureka_flow.workflows.core.core import inspect_fcs


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('fcs', type=Path)
path = parser.parse_args().fcs
assert path.stat().st_size == 446030, 'Expected the exact 446030-byte public fixture'
data = path.read_bytes()
digest = hashlib.sha256(data).hexdigest()
assert len(data) == 446030
assert digest == '151400b760cc854284db98313e3ad6ba38f2fa961d928fac9f947f0f37743f48'
assert hashlib.md5(data).hexdigest() == '1b2d202d65519a461a8f9bbafeb4c8e2'
version, metadata = read_fcs_text(data)
start, end = int(data[26:34]), int(data[34:42])
count, channels = int(metadata['tot']), int(metadata['par'])
assert (version, count, channels, metadata['datatype'], metadata['byteord']) == (
    'FCS3.1', 5000, 22, 'F', '1,2,3,4')

# Independent DATA decoding; do not obtain expected events from FlowIO/FlowKit.
independent = np.frombuffer(data[start:end + 1], dtype='<f4').reshape(count, channels).astype(float)
for i in range(channels):
    assert metadata[f'p{i + 1}e'] == '0,0'
    assert float(metadata.get(f'p{i + 1}g', '1')) == 1
    if metadata[f'p{i + 1}n'].lower() == 'time':
        independent[:, i] *= float(metadata['timestep'])

engine = AnalysisEngine()
info = engine.load(data, path.name, origin='Zenodo 5174952; CC BY 4.0')
uid = info['id']
record, revision = engine.record(uid), engine.revision
np.testing.assert_array_equal(engine.events(record, 'raw'), independent)
assert [(x['id'], x['stain'], x['parameter_number']) for x in info['channels']] == [
    (metadata[f'p{i}n'], metadata.get(f'p{i}s', ''), i) for i in range(1, channels + 1)]
x, y = AxisSpec(channel='GFP*-A'), AxisSpec(channel='FSC-A')
row = engine.population_table(ComparisonSpec(sample_ids=[uid], x=x, y=y))['rows'][0]
assert row['count'] == row['finite_x'] == row['finite_y'] == 5000
assert row['sha256'] == digest
for axis, channel in [('x', 'GFP*-A'), ('y', 'FSC-A')]:
    values = independent[:, record.sample.get_channel_index(channel)]
    # Exact binary-input rational reference, independent of the runtime mean helper.
    reference = float(sum((Fraction.from_float(float(v)) for v in values), Fraction()) / len(values))
    assert math.isclose(row[f'mean_{axis}'], reference, rel_tol=1e-12, abs_tol=1e-12)
    assert row[f'median_{axis}'] == float(np.median(values))
view = engine.view(ViewSpec(sample_id=uid, x=x, y=y, max_points=100))
assert view['display_count'] == 100 and view['sample']['sha256'] == digest
inspection = inspect_fcs(path)
assert inspection['source']['sha256'] == digest
assert inspection['event_count_declared'] == 5000

# Eight-channel identity matrix excludes widths/auxiliary parameters. Record
# the current limitation without making rejection permanent required behavior.
# If supported later, verify identity against independently decoded events.
spill = metadata['spillover'].split(',')
n = int(spill[0])
labels = spill[1:n + 1]
np.testing.assert_array_equal(np.asarray(spill[n + 1:], dtype=float).reshape(n, n), np.eye(n))
if info['compensation_available']:
    np.testing.assert_array_equal(engine.events(record, 'fcs'), independent)
    matrix_handling = 'identity_matrix_reproduced'
else:
    assert info['import_review']['embedded_matrix_status'] == 'unusable'
    try:
        engine.events(record, 'fcs')
    except ValueError as exc:
        assert 'No usable embedded spillover matrix' in str(exc)
    else:
        raise AssertionError('Unusable matrix must not be applied silently')
    matrix_handling = 'unsupported_matrix_rejected_explicitly'
assert engine.revision == revision and not engine.gates

report = {
    'schema_version': 1, 'evidence_kind': 'public_fcs_reference_import_only',
    'record': 'https://zenodo.org/records/5174952', 'doi': '10.5281/zenodo.5174952',
    'license': 'CC-BY-4.0', 'filename': path.name, 'size_bytes': len(data), 'sha256': digest,
    'record_md5': hashlib.md5(data).hexdigest(), 'fcs_version': version,
    'source_reported': {k: metadata.get(k) for k in ['cyt', 'creator', 'date', 'timestep']},
    'event_count': count, 'parameter_count': channels,
    'checks': {
        'independent_float32_DATA_and_Time_preprocessing_exact': True,
        'detector_stain_parameter_order_exact': True,
        'full_event_means_and_finite_denominators': True,
        'display_cap_separate': True, 'native_inspection_count_hash': True,
        'embedded_matrix_identity_or_explicit_rejection': True, 'gate_state_unchanged': True,
    },
    'statistics': {k: row[k] for k in [
        'count', 'mean_x', 'mean_y', 'median_x', 'median_y', 'finite_x', 'finite_y',
        'intensity_statistics_space']},
    'display_count': 100, 'embedded_matrix_status': info['import_review']['embedded_matrix_status'],
    'embedded_matrix_handling': matrix_handling, 'embedded_matrix_labels': labels,
    'embedded_matrix_error': info['compensation_error'], 'source_compensation_state': 'unverified',
    'hardware_compatibility_qualified': False, 'flowjo_comparison': 'not_available',
    'code_sha256': {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in [
        'aureka_flow/engine.py', 'aureka_flow/fcs_import.py', 'aureka_flow/import_review.py',
        'aureka_flow/workflows/core/core.py', 'examples/verify_melody_reference.py']},
}
print(json.dumps(report, indent=2))
