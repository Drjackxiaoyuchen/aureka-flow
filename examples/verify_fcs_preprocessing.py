"""Portable synthetic preprocessing reference; no private input or hardware claim."""
import hashlib
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

import numpy as np

from aureka_flow.engine import AnalysisEngine, AxisSpec, GateSpec
from aureka_flow.workflows.core.core import analyze_fcs, inspect_fcs


def synthetic_fcs(*, names=('Signal-A', 'Time', 'Other-A'), overrides=None):
    """Write explicit primary TEXT and float32 DATA without the reader's writer."""
    events = [30.,8.,-2.,10.,1.,float('nan'),20.,4.,3.]
    pairs = [('$BYTEORD','1,2,3,4'),('$DATATYPE','F'),('$MODE','L'),('$PAR','3'),('$TOT','3'),
             ('$NEXTDATA','0'),('$BEGINDATA','1024'),('$ENDDATA','1059'),('$TIMESTEP','0.25')]
    for i,name in enumerate(names,1):
        pairs.extend([(f'$P{i}N',name),(f'$P{i}B','32'),(f'$P{i}R','262144'),(f'$P{i}E','0,0'),
                      (f'$P{i}G','2e0' if i==1 else '0' if i==2 else '1')])
    pairs.append(('$P1S','Synthetic caf\u00e9'))
    pairs = [(k,(overrides or {}).get(k,v)) for k,v in pairs]
    text = ('|'+'|'.join(v for pair in pairs for v in pair)+'|').encode('utf-8')
    header = b'FCS3.1    '+''.join(f'{n:8d}' for n in (58,57+len(text),1024,1059,0,0)).encode('ascii')
    assert len(header)==58 and len(header)+len(text)<1024
    return header+text+b' '*(1024-len(header)-len(text))+struct.pack('<9f',*events)


def main():
    config = {'schema_version':'yeast-facs-analysis-config/v1','sample_id':'synthetic-preprocessing',
              'evidence_kind':'synthetic','channels':['Signal-A','Other-A'],
              'compensation':{'state':'uncompensated','reason':'Synthetic independent arithmetic'},
              'rectangle_gates':[{'gate_id':'Selected','scope':'user_supplied_unvalidated',
                                  'reference_status':'Synthetic arithmetic only',
                                  'bounds':{'Signal-A':{'min':7,'max':16}}}]}
    with TemporaryDirectory(prefix='aureka-preprocessing-') as directory:
        path=Path(directory)/'source-caf\u00e9.fcs'
        data=synthetic_fcs();path.write_bytes(data)
        engine=AnalysisEngine();info=engine.load(data,path.name);sample=engine.record(info['id']).sample
        expected=np.array([[15.,2.,-2.],[5.,.25,np.nan],[10.,1.,3.]])
        np.testing.assert_array_equal(sample.get_events(source='raw'),expected)
        engine.add_gate(GateSpec(name='Selected',kind='range',x=AxisSpec(channel='Signal-A'),bounds=[7,16,None,None]),info['id'])
        np.testing.assert_array_equal(engine.mask(engine.record(info['id']),'Selected'),[True,False,True])
        result=analyze_fcs(path,config)['samples'][0]
        assert result['selected_count']==2 and result['processing']['selected_event_ranges']==[[0,1],[2,3]]
        assert result['channels']['Signal-A']['median']==12.5
        assert result['channels']['Other-A']['finite_count']==2 and result['channels']['Other-A']['median']==.5
        assert sample.metadata['p2g']=='0' and sample.metadata['timestep']=='0.25'
        assert result['source']['sha256']==info['sha256']==hashlib.sha256(data).hexdigest()
        rejected=0
        for overrides, names, keyword in [({'$P1G':'0'},None,'$P1G'),({'$P1G':'nan'},None,'$P1G'),
                                          ({'$P1E':'nan,0'},None,'$P1E'),({'$TIMESTEP':'nan'},None,'$TIMESTEP'),
                                          ({'$P2G':'1'},('Time','time','Other-A'),'$PnN')]:
            bad=synthetic_fcs(names=names or ('Signal-A','Time','Other-A'),overrides=overrides);path.write_bytes(bad)
            assert inspect_fcs(path)['source']['sha256']==hashlib.sha256(bad).hexdigest()
            for action in [lambda:AnalysisEngine().load(bad,path.name),lambda:analyze_fcs(path,config)]:
                try:action()
                except ValueError as exc:
                    assert keyword in str(exc) and 'Review' in str(exc);rejected+=1
                else:raise AssertionError('Invalid metadata was accepted')
            assert path.read_bytes()==bad
        assert rejected==10
    print('Synthetic preprocessing passed: exact gain/Time values, original masks/ranges/hash, negative and nonfinite DATA, 10 explicit rejections.')
    print('HEADER/TEXT inspection remains declarative; no authentic instrument or FlowJo count qualification.')


if __name__=='__main__':
    main()
