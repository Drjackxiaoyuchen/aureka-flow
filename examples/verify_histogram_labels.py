"""Synthetic source-label reference; optional real browser batch inspection."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import zipfile
import xml.etree.ElementTree as ET

import flowio
import numpy as np

from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, GateSpec


def fixtures():
    result=[]
    for i,stain in enumerate(['CD3','CD19 <b> & \u6297\u4f53','']):
        x=np.arange(30000,dtype=float)-100+i*.25
        y=np.arange(30000,dtype=float)*.5-50+i*.75
        x[1500]=np.nan;y[2000]=np.inf
        events=np.column_stack([x,y,np.arange(30000)])
        handle=io.BytesIO()
        flowio.create_fcs(handle,events.ravel().tolist(),['FITC$-A','FITC-A','Time'],
                          opt_channel_names=[stain,f'Aux {i+1}',''],metadata_dict={'timestep':'.1','com':'SYNTHETIC label reference'})
        result.append((f'label-{i+1}.fcs',handle.getvalue(),[stain,f'Aux {i+1}']))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-demo',type=Path,help='Create a new directory containing synthetic FCS only')
    parser.add_argument('--package',type=Path,help='Verify an actual synthetic batch ZIP from the browser')
    args=parser.parse_args();data=fixtures()
    if args.write_demo:
        args.write_demo.mkdir(parents=True,exist_ok=False)
        for name,raw,_ in data:(args.write_demo/name).write_bytes(raw)
    e=AnalysisEngine();records=[e.load(raw,name) for name,raw,_ in data];ids=[r['id'] for r in records]
    x,y=AxisSpec(channel='FITC$-A'),AxisSpec(channel='FITC-A')
    e.add_gate(GateSpec(name='Selected range',kind='range',x=x,bounds=[0,29000,None,None]),ids[0])
    refs={}
    for record,(_,raw,stains) in zip(records,data):
        events=e.record(record['id']).sample.get_events(source='raw');mask=np.isfinite(events[:,0])&(events[:,0]>=0)&(events[:,0]<29000)
        np.testing.assert_array_equal(e.mask(e.record(record['id']),'Selected range'),mask)
        assert mask.sum()==28999 and hashlib.sha256(raw).hexdigest()==record['sha256']
        refs[record['sha256']]={'values':[events[mask&np.isfinite(events[:,j]),j] for j in [0,1]],'stains':stains}
    for key,j in [('x',0),('y',1)]:
        result=e.compare(ComparisonSpec(sample_ids=ids,x=x,y=y,population='Selected range',histogram_axis=key,histogram_bins=64))
        edges=np.linspace(min(r['values'][j].min() for r in refs.values()),max(r['values'][j].max() for r in refs.values()),65)
        for row,h in zip(result['rows'],result['histograms']):
            values=refs[row['sha256']]['values'][j];counts,_=np.histogram(values,bins=edges)
            assert h['counts']==counts.tolist() and h['edges']==edges.tolist() and h['finite_count']==len(values)
        context={'batch_axes':{'xaxis':[float(edges[0]),float(edges[-1])],'yaxis':[0,105]},
                 'graph':{'data':[{'type':'scatter','x':h['x'],'y':h['modal']} for h in result['histograms']],
                          'layout':{'xaxis':{'title':{'text':'WRONG PROTOTYPE LABEL'}},'yaxis':{}}},
                 'record':{'mode':'overlay','created_at':'synthetic-reference','software':{},'calculation':result['plot_record'],
                           'statistics':result['rows'],'display':{'normalization':'modal','histograms':result['histograms']}}}
        code="""const fs=require('fs'),vm=require('vm'),c={window:{},TextEncoder,TextDecoder};
for(const n of ['plot-export','histogram-labels','histogram-batch'])vm.runInNewContext(fs.readFileSync('aureka_flow/static/'+n+'.js','utf8'),c);
process.stdout.write(JSON.stringify(c.window.AurekaHistogramBatch.prepare(JSON.parse(fs.readFileSync(0,'utf8')),{})));"""
        plan=json.loads(subprocess.run(['node','-e',code],input=json.dumps(context),text=True,encoding='utf-8',capture_output=True,check=True).stdout)
        assert plan['parameter_labels']['mixed_stains']
        for p in plan['panels']:
            ref=refs[p['source']['source']['sha256']]
            assert p['histogram_parameter']['stain']==ref['stains'][j]
            assert p['histogram_parameter']['detector']==['FITC$-A','FITC-A'][j]
    if args.package:
        with zipfile.ZipFile(args.package) as archive:
            assert archive.testzip() is None;r=json.loads(archive.read('batch-record.json'))
            key=r['calculation']['analysis']['histogram_axis'];j={'x':0,'y':1}[key]
            assert len(r['panels'])==3 and {p['source']['source']['sha256'] for p in r['panels']}==set(refs)
            for p in r['panels']:
                ref=refs[p['source']['source']['sha256']];parameter=p['histogram_parameter'];h=p['histogram']
                assert parameter['stain']==ref['stains'][j] and parameter['detector']==['FITC$-A','FITC-A'][j]
                counts,_=np.histogram(ref['values'][j],bins=h['edges'])
                assert h['counts']==counts.tolist() and h['finite_count']==len(ref['values'][j])
                assert p['statistics']['count']==28999
                assert p['statistics']['median_x']==float(np.median(ref['values'][0]))
                assert p['statistics']['median_y']==float(np.median(ref['values'][1]))
                np.testing.assert_allclose([p['statistics']['percent_total'],p['statistics']['percent_parent']],28999/30000*100,rtol=1e-14)
                norm=r['normalization'];expected=counts if norm=='counts' else counts*100/(len(ref['values'][j]) if norm=='percent' else counts.max())
                np.testing.assert_allclose(p['figure']['data'][0]['y'],expected,rtol=1e-14)
                for axis,limits in r['shared_axis_ranges'].items():assert p['figure']['layout'][axis]['range']==limits
                image=archive.read(p['filename']);assert hashlib.sha256(image).hexdigest()==p['image_sha256']
                if p['filename'].endswith('.svg'):
                    root=ET.fromstring(image);ns={'s':'http://www.w3.org/2000/svg'}
                    title=root.find('.//s:text[@class="xtitle"]',ns)
                    assert ''.join(title.itertext())==parameter['axis_title']
                    m=json.loads(root.find('s:metadata',ns).text);assert m['panel']['histogram_parameter']==parameter
                else:
                    assert image[:8]==b'\x89PNG\r\n\x1a\n';s=r['export_settings']
                    assert struct.unpack('>II',image[16:24])==(round(s['width']*s['scale']),round(s['height']*s['scale']))
    print('Synthetic label reference passed: exact detector/stain/parameter mapping on X and Y, 90,000 original events, 28,999 selected per source and full finite bins.')
    print('Actual browser package verified.' if args.package else 'Preparation checked; actual rendering is verified separately in a browser.')


if __name__=='__main__':main()
