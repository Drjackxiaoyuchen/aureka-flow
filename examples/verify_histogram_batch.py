"""Synthetic full-event batch reference; optionally inspect a real browser download.

Use Try synthetic demo data, FSC-A/SSC-A linear, a rectangle named Review cells
with X [50000,120000), Y [15000,65000), then Compare samples -> that population,
Histogram axis X, 64 shared bins -> Export overlay -> Batch each sample.
No private inputs accepted.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import xml.etree.ElementTree as ET
import zipfile

import numpy as np

from aureka_flow.demo import demo_files
from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, GateSpec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, help='Synthetic-demo batch ZIP downloaded in the browser')
    args = parser.parse_args()
    engine = AnalysisEngine()
    records = [engine.load(data, name, origin='Synthetic demo') for name, data in demo_files()]
    ids = [r['id'] for r in records]
    x, y = AxisSpec(channel='FSC-A'), AxisSpec(channel='SSC-A')
    engine.add_gate(GateSpec(name='Review cells', kind='rectangle', x=x, y=y,
                            bounds=[50000,120000,15000,65000]), ids[0])
    result = engine.compare(ComparisonSpec(sample_ids=ids, x=x, y=y,
                                          population='Review cells', histogram_bins=64, histogram_axis='x'))
    values, reference = [], {}
    for record in records:
        events = engine.record(record['id']).sample.get_events(source='raw')
        mask = (events[:,0] >= 50000) & (events[:,0] < 120000) & (events[:,1] >= 15000) & (events[:,1] < 65000)
        np.testing.assert_array_equal(engine.mask(engine.record(record['id']), 'Review cells'), mask)
        finite = events[mask & np.isfinite(events[:,0]),0]
        values.append(finite)
        reference[record['sha256']] = {'count': int(mask.sum()), 'values': finite,
                                     'gates':json.loads(json.dumps([g.model_dump() for g in engine.effective_gates(engine.record(record['id']))]))}
    assert [r['count'] for r in result['rows']] == [27189,27250,27229]
    edges = np.linspace(min(v.min() for v in values), max(v.max() for v in values), 65)
    for row, histogram in zip(result['rows'], result['histograms']):
        ref = reference[row['sha256']]
        counts, _ = np.histogram(ref['values'], bins=edges)
        assert histogram['counts'] == counts.tolist() and histogram['edges'] == edges.tolist()
        ref['counts'] = counts
    context = {'batch_axes': {'xaxis': [50000,120000], 'yaxis': [0,110]},
               'graph': {'data': [{'type':'scatter','mode':'lines','x':h['x'],'y':h['modal']} for h in result['histograms']],
                         'layout': {'xaxis':{},'yaxis':{}}},
               'record': {'mode':'overlay','created_at':'synthetic-reference','software':{'aureka_flow':'0.5.0'},
                          'calculation':result['plot_record'],'statistics':result['rows'],
                          'display':{'normalization':'modal','histograms':result['histograms']}}}
    code = """const fs=require('fs'),vm=require('vm'),c={window:{},TextEncoder,TextDecoder};
for(const n of ['plot-export','histogram-labels','histogram-batch'])vm.runInNewContext(fs.readFileSync('aureka_flow/static/'+n+'.js','utf8'),c);
process.stdout.write(JSON.stringify(c.window.AurekaHistogramBatch.prepare(JSON.parse(fs.readFileSync(0,'utf8')),{width:1000,height:800})));"""
    prepared = json.loads(subprocess.run(['node','-e',code], input=json.dumps(context), text=True, encoding='utf-8',
                                        capture_output=True, check=True).stdout)
    assert [p['statistics']['count'] for p in prepared['panels']] == [27189,27250,27229]
    if args.package:
        with zipfile.ZipFile(args.package) as archive:
            assert archive.testzip() is None
            record = json.loads(archive.read('batch-record.json'))
            assert record['schema'] == 'aureka-flow-histogram-batch/v1'
            assert record['calculation']['analysis']['population'] == 'Review cells'
            assert len(record['panels']) == 3
            assert {p['source']['source']['sha256'] for p in record['panels']} == set(reference)
            for panel in record['panels']:
                ref = reference[panel['source']['source']['sha256']]
                assert panel['source']['effective_gates'] == ref['gates']
                assert panel['statistics']['count'] == ref['count']
                assert panel['histogram']['finite_count'] == len(ref['values'])
                assert panel['histogram']['edges'] == edges.tolist()
                assert panel['histogram']['counts'] == ref['counts'].tolist()
                norm = record['normalization']
                expected = ref['counts'] if norm == 'counts' else ref['counts']*100/(len(ref['values']) if norm == 'percent' else ref['counts'].max())
                np.testing.assert_allclose(panel['figure']['data'][0]['y'], expected, rtol=1e-14)
                for axis, limits in record['shared_axis_ranges'].items():
                    assert panel['figure']['layout'][axis]['range'] == limits
                    assert panel['figure']['layout'][axis]['autorange'] is False
                image = archive.read(panel['filename'])
                assert hashlib.sha256(image).hexdigest() == panel['image_sha256']
                if panel['filename'].endswith('.svg'):
                    root = ET.fromstring(image)
                    metadata = json.loads(root.find('{http://www.w3.org/2000/svg}metadata').text)
                    assert metadata['panel']['source'] == panel['source']
                    assert not root.findall('.//{http://www.w3.org/2000/svg}image')  # true vector histogram
                else:
                    assert image[:8] == b'\x89PNG\r\n\x1a\n'
                    s = record['export_settings']
                    assert struct.unpack('>II', image[16:24]) == (round(s['width']*s['scale']),round(s['height']*s['scale']))
    print('Synthetic batch reference passed: 90,000 input events; 27,189 / 27,250 / 27,229 gated events; exact common edges, bins and source hashes.')
    print('Browser ZIP verified.' if args.package else 'Record preparation checked; image rendering is a separate browser check.')


if __name__ == '__main__':
    main()
