"""Synthetic full-event arithmetic-mean reference; no private input required."""
import argparse
import csv
from fractions import Fraction
import hashlib
import io
from pathlib import Path
import zipfile

import flowio
import numpy as np

from aureka_flow.engine import AnalysisEngine, AxisSpec, ComparisonSpec, GateSpec, ViewSpec, _finite_axis_mean


def fixture():
    values=np.column_stack([np.tile([2.**60,1.,-2.**60,1.],16384),np.arange(65536,dtype=float)])
    values[10,1]=np.nan;values[20,1]=np.inf
    handle=io.BytesIO();flowio.create_fcs(handle,values.ravel().tolist(),['X','Y'],
        opt_channel_names=['Synthetic cancellation signal','Synthetic gate axis'])
    return handle.getvalue(),values


def reference(values):
    finite=[float(v) for v in values if np.isfinite(v)]
    return float(sum(map(Fraction.from_float,finite),Fraction())/len(finite)) if finite else None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-demo',type=Path,help='Write generated FCS in a new directory')
    parser.add_argument('--download',type=Path,help='Check synthetic CSV or analysis ZIP downloaded in the browser')
    args=parser.parse_args();raw,values=fixture()
    if args.write_demo:
        args.write_demo.mkdir(parents=True,exist_ok=False);(args.write_demo/'synthetic-means.fcs').write_bytes(raw)
    engine=AnalysisEngine();info=engine.load(raw,'synthetic-means.fcs');rec=engine.record(info['id'])
    x,y=AxisSpec(channel='X'),AxisSpec(channel='Y')
    engine.add_gate(GateSpec(name='Child',kind='range',x=y,bounds=[0,100,None,None]),info['id'])
    child=np.isfinite(values[:,1])&(values[:,1]>=0)&(values[:,1]<100)
    np.testing.assert_array_equal(engine.mask(rec,'Child'),child)
    view=engine.view(ViewSpec(sample_id=info['id'],x=x,y=y,max_points=100))
    assert view['display_count']==100 and view['population_count']==65536
    spec=ComparisonSpec(sample_ids=[info['id']],x=x,y=y);rows=engine.population_table(spec)['rows']
    expected={'root':(65536,.5,reference(values[:,1]),65536,65534),
              'Child':(98,reference(values[child,0]),reference(values[child,1]),98,98)}
    def check(row):
        count,mx,my,nx,ny=expected[row['population']]
        assert int(row['count'])==count and int(row['finite_x'])==nx and int(row['finite_y'])==ny
        assert float(row['mean_x'])==mx and float(row['mean_y'])==my
        assert row['sha256']==hashlib.sha256(raw).hexdigest()
        assert row['intensity_statistics_space']=='selected_axis_coordinates'
    for row in rows:check(row)
    # Separate controlled binary64 checks; these are not measurements from FCS.
    maximum=np.finfo(float).max;tiny=np.nextafter(0.,1.)
    for data in [[1e16,1.,-1e16,1.],[1e308,1.,-1e308],
                 [maximum,maximum,-maximum,-maximum,1e-300],
                 [maximum,maximum,-maximum,-maximum,4*tiny],[maximum,maximum],[tiny,tiny]]:
        assert _finite_axis_mean(np.array(data))==reference(data)
    if args.download:
        if zipfile.is_zipfile(args.download):
            with zipfile.ZipFile(args.download) as archive:
                assert archive.testzip() is None;table=archive.read('all-populations.csv').decode('utf-8')
        else:table=args.download.read_text(encoding='utf-8')
        downloaded=list(csv.DictReader(io.StringIO(table)));assert {r['population'] for r in downloaded}==set(expected)
        for row in downloaded:check(row)
    print('Synthetic means passed: 65,536 original events, 100 displayed, root mean X 0.5, finite X/Y 65,536/65,534; 98-event child and controlled cancellation/overflow/subnormal cases.')
    print('Actual browser CSV/ZIP verified.' if args.download else 'No vendor-equivalent mean or authentic BD qualification is implied.')


if __name__=='__main__':main()
