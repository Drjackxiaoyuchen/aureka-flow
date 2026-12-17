"""Synthetic detector-subset compensation reference; no hardware qualification."""
import argparse
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory

import flowio
import numpy as np

from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, GateSpec, ViewSpec
from aureka_flow.workflows.core.core import analyze_fcs

NAMES = ['FSC-A', 'Signal-A', 'Signal-W', 'Other-A', 'Time', 'IndexSort']
SPILL = '2,Other-A,Signal-A,1,0.25,0.5,1'


def fixture():
    i = np.arange(65536)
    a, b = i % 17 - 8., i % 13 - 6.
    data = np.column_stack([i + 10., a + .25 * b, i % 5, .5 * a + b, i, i % 96])
    data[10, 2] = np.nan
    data[20, 5] = np.inf
    handle = io.BytesIO()
    flowio.create_fcs(handle, data.ravel().tolist(), NAMES,
        opt_channel_names=['', 'Synthetic reporter', '', 'Synthetic reporter', '', ''],
        metadata_dict={'spillover': SPILL, 'timestep': '.25'})
    source = data.copy();source[:, 4] *= .25
    expected = source.copy()
    # Closed-form inverse in original source column order, not runtime solve.
    expected[:, 1] = (source[:, 1] - .25 * source[:, 3]) / .875
    expected[:, 3] = (source[:, 3] - .5 * source[:, 1]) / .875
    return handle.getvalue(), source, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-demo', type=Path, help='Write generated FCS to a new directory')
    args = parser.parse_args()
    raw, source, expected = fixture()
    if args.write_demo:
        args.write_demo.mkdir(parents=True, exist_ok=False)
        (args.write_demo / 'synthetic-subset.fcs').write_bytes(raw)
    e = AnalysisEngine();info = e.load(raw, 'synthetic-subset.fcs');rec = e.record(info['id'])
    assert info['compensation_available'] and info['import_review']['source_compensation_state'] == 'unverified'
    assert info['import_review']['embedded_matrix_detectors'] == ['Other-A', 'Signal-A']
    np.testing.assert_array_equal(e.events(rec, 'raw'), source)
    np.testing.assert_allclose(e.events(rec, 'fcs'), expected, atol=1e-12, rtol=0, equal_nan=True)
    np.testing.assert_array_equal(e.events(rec, 'fcs')[:, [0, 2, 4, 5]], source[:, [0, 2, 4, 5]])
    x, y = AxisSpec(channel='Signal-A'), AxisSpec(channel='Other-A')
    e.add_gate(GateSpec(name='Selected', kind='range', x=x, compensation='fcs', bounds=[0, 4, None, None]), info['id'])
    mask = (expected[:, 1] >= 0) & (expected[:, 1] < 4)
    np.testing.assert_array_equal(e.mask(rec, 'Selected'), mask)
    view = e.view(ViewSpec(sample_id=info['id'], x=x, y=y, population='Selected', compensation='fcs', max_points=100))
    row = e.population_table(ComparisonSpec(sample_ids=[info['id']], x=x, y=y, compensation='fcs'))['rows'][1]
    assert view['display_count'] == 100 and view['population_count'] == row['count'] == int(mask.sum())
    assert row['finite_x'] == row['finite_y'] == int(mask.sum())
    assert row['sha256'] == hashlib.sha256(raw).hexdigest()
    np.testing.assert_allclose([row['mean_x'], row['mean_y']], expected[mask][:, [1, 3]].mean(axis=0), atol=1e-12)
    with TemporaryDirectory(prefix='aureka-subset-') as directory:
        path = Path(directory) / 'synthetic-subset.fcs';path.write_bytes(raw)
        config = {'schema_version': 'yeast-facs-analysis-config/v1', 'sample_id': 'synthetic-subset',
            'evidence_kind': 'synthetic', 'channels': ['Signal-A', 'Other-A'],
            'compensation': {'state': 'embedded', 'reason': 'Explicit synthetic subset reference'},
            'rectangle_gates': [{'gate_id': 'Selected', 'scope': 'user_supplied_unvalidated',
                'reference_status': 'Synthetic arithmetic only', 'bounds': {'Signal-A': {'min': 0, 'max': 4}}}]}
        native = analyze_fcs(path, config)['samples'][0]
        assert native['selected_count'] == int(mask.sum()) and native['source']['sha256'] == row['sha256']
        indices = [i for lo, hi in native['processing']['selected_event_ranges'] for i in range(lo, hi)]
        np.testing.assert_array_equal(indices, np.flatnonzero(mask))
    print(f'Synthetic subset passed: 65,536 source events, {mask.sum()} selected, 100 displayed; reversed detector order, independent inverse, unchanged auxiliary/Time columns, native indices and SHA-256.')
    print('Source processing history remains unverified; this is not vendor-count or hardware qualification.')


if __name__ == '__main__':
    main()
