import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {spawnSync} from 'node:child_process';
const ctx={window:{},TextEncoder,TextDecoder,atob};
for(const name of ['plot-export','histogram-labels','histogram-batch'])vm.runInNewContext(fs.readFileSync(`aureka_flow/static/${name}.js`,'utf8'),ctx);
const P=ctx.window.AurekaPlotExport,B=ctx.window.AurekaHistogramBatch,plain=x=>JSON.parse(JSON.stringify(x));
// Independently specified synthetic bins: six finite events, two nonfinite;
// one additional empty population must remain a real, zero-valued figure.
const rows=[{sample_id:'a',sample:'../same 名.fcs',sha256:'a'.repeat(64),count:8,error:''},
  {sample_id:'b',sample:'../same 名.fcs',sha256:'b'.repeat(64),count:0,error:''}];
const histograms=[{sample_id:'a',x:[-1,1,3],edges:[-2,0,2,4],counts:[1,3,2],percent:[100/6,50,100/3],modal:[100/3,100,200/3],finite_count:6},
  {sample_id:'b',x:[-1,1,3],edges:[-2,0,2,4],counts:[0,0,0],percent:[0,0,0],modal:[0,0,0],finite_count:0}];
function context(normalization='counts'){
  return {batch_axes:{xaxis:[-2,4],yaxis:[0,3.5]},graph:{data:histograms.map(h=>({type:'scatter',mode:'lines',x:h.x.slice(),y:h[normalization].slice()})),
    layout:{xaxis:{range:[100,101],autorange:true},yaxis:{autorange:true},showlegend:true}},
    record:{mode:'overlay',created_at:'2026-12-13T00:00:00Z',software:{plotly:'3.7.0'},
      calculation:{gate_revision:7,analysis:{sample_ids:['a','b'],sample_group:'Test',histogram_axis:'x',x:{channel:'Signal-A',transform:{kind:'linear'}},histogram_bins:3,population:'Cells',compensation:'raw'},
        event_identity:'zero_based_original_FCS_DATA_order',sources:rows.map(r=>({source:{id:r.sample_id,filename:r.sample,sha256:r.sha256,origin:'Synthetic demo',channels:[{id:'Signal-A',stain:'',parameter_number:1}]},effective_gates:[{name:'Cells'}]}))},
      statistics:plain(rows),display:{normalization,histograms:plain(histograms)}}};
}
const original=context(),before=JSON.stringify(original),plan=B.prepare(original,{width:800,height:700});
assert.equal(JSON.stringify(original),before);
assert.deepEqual(plain(plan.panels.map(p=>p.filename)),['sample-01.svg','sample-02.svg']);
assert.equal(plan.panels[0].statistics.count,8);assert.equal(plan.panels[0].histogram.finite_count,6);
// The prototype graph's axis label must never be copied onto another source.
const mixed=context();mixed.graph.layout.xaxis.title={text:'Signal-A · CD3 · linear'};
mixed.record.calculation.sources[0].source.channels[0].stain='CD3';
mixed.record.calculation.sources[1].source.channels[0].stain='CD19 <b> · 抗体';
const labeled=B.prepare(mixed,{});
assert(labeled.parameter_labels.mixed_stains);
assert.equal(labeled.panels[0].figure.layout.xaxis.title.text,'Signal-A · CD3 · linear');
assert.equal(labeled.panels[1].figure.layout.xaxis.title.text,'Signal-A · CD19 &lt;b&gt; · 抗体 · linear');
assert.equal(labeled.panels[1].histogram_parameter.stain,'CD19 <b> · 抗体');
assert.deepEqual(plain(labeled.panels[1].histogram),plain(mixed.record.display.histograms[1]));
assert.deepEqual(plain(plan.panels[1].figure.data[0].y),[0,0,0]);
for(const panel of plan.panels){
  assert.deepEqual(plain(panel.figure.layout.xaxis.range),[-2,4]);assert.equal(panel.figure.layout.xaxis.autorange,false);
  assert.deepEqual(plain(panel.figure.layout.yaxis.range),[0,3.5]);assert.equal(panel.figure.layout.yaxis.autorange,false);
}
for(const norm of ['counts','percent','modal'])assert.deepEqual(plain(B.prepare(context(norm),{}).panels[0].figure.data[0].y),histograms[0][norm]);
original.record.calculation.sources[0].effective_gates[0].name='changed';original.graph.data[0].x[0]=99;
assert.equal(plan.calculation.sources[0].effective_gates[0].name,'Cells');assert.equal(plan.panels[0].figure.data[0].x[0],-1);
const reject=mutate=>{const c=context();mutate(c);assert.throws(()=>B.prepare(c,{}));};
for(const mutate of [c=>c.record.mode='explore',c=>c.record.calculation.analysis.sample_ids=[],
  c=>c.record.calculation.analysis.sample_ids=['a','a'],c=>c.record.calculation.analysis.sample_ids=Array.from({length:13},(_,i)=>String(i)),
  c=>c.record.statistics.pop(),c=>c.record.statistics[1].sample_id='a',c=>c.record.statistics[1].error='Missing detector',
  c=>c.record.display.histograms=[],c=>c.record.calculation.sources.pop(),c=>c.record.calculation.sources[0].source.sha256='c'.repeat(64),
  c=>c.batch_axes.xaxis=[1,1],c=>c.batch_axes.yaxis=[0,Infinity],c=>c.record.statistics[0].count=5,
  c=>c.record.display.histograms[0].counts[0]=2,c=>c.record.display.histograms[0].finite_count=NaN,
  c=>c.record.display.histograms[0].percent[0]=Infinity,c=>c.graph.data[0].y=[1,2,3],
  c=>c.record.display.histograms[0].x=[0,1],c=>c.record.display.histograms[1].x=[-1,1,4],
  c=>delete c.record.display.histograms[0].edges,c=>c.record.display.histograms[0].edges=[0,1,1,2],
  c=>c.record.display.histograms[1].edges=[-2,0,2,5],c=>delete c.record.calculation.sources[0].source.channels,
  c=>c.record.calculation.sources[1].source.channels[0].id='Signal-a'])reject(mutate);
const annotation={annotation_enabled:true,annotation_text:'Shared note · 合成',annotation_x:.2,annotation_y:.8};
assert(B.prepare(context(),annotation).panels.every(p=>p.figure.layout.annotations.some(a=>a.name==='aureka-user-callout')));
// A failure partway through rendering returns no package (UI downloads only after resolution).
let calls=0;
await assert.rejects(()=>B.render(plan,async()=>{if(++calls===2)throw Error('Renderer failed');return 'data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg"></svg>');},async()=>''),/Renderer failed/);
const archive=await B.render(plan,async()=> 'data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg"></svg>'),async bytes=>(await import('node:crypto')).createHash('sha256').update(bytes).digest('hex'));
// Python's independent ZIP/XML readers check CRC, safe mapping, complete records and image hashes.
const py=`import sys,io,zipfile,json,hashlib,xml.etree.ElementTree as E
z=zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read()));assert z.testzip() is None
assert z.namelist()==['sample-01.svg','sample-02.svg','batch-record.json']
r=json.loads(z.read('batch-record.json'));assert len(r['panels'])==2
assert r['calculation']['analysis']['sample_ids']==['a','b']
for p in r['panels']:
 b=z.read(p['filename']);assert hashlib.sha256(b).hexdigest()==p['image_sha256']
 m=json.loads(E.fromstring(b).find('{http://www.w3.org/2000/svg}metadata').text)
 assert m['panel']['source']==p['source']
 assert m['panel']['histogram']==p['histogram']
 assert m['panel']['statistics']==p['statistics']
 assert m['calculation']['sources']==[p['source']]
 assert m['calculation']['analysis']['sample_ids']==['a','b']
assert r['panels'][0]['statistics']['count']==8 and r['panels'][0]['histogram']['finite_count']==6
print('Synthetic batch ZIP, CRC, records, hashes and empty-population figure verified')`;
const checked=spawnSync('python3',['-c',py],{input:archive});assert.equal(checked.status,0,checked.stderr.toString());
const enc=new TextEncoder(),file=name=>({name,bytes:enc.encode('x')});
for(const files of [[file('plot.svg'),file('batch-record.json')],[file('../sample-01.svg'),file('batch-record.json')],
  [file('sample-01.svg'),file('sample-01.svg'),file('batch-record.json')],[file('sample-01.svg')],
  Array.from({length:14},(_,i)=>file(i===13?'batch-record.json':`sample-${String(i).padStart(2,'0')}.svg`))])assert.throws(()=>P.batchArchive(files));
assert.throws(()=>P.batchArchive([{name:'sample-01.svg',bytes:new Uint8Array(32000000)},file('batch-record.json')]));
console.log(checked.stdout.toString().trim());
console.log('Batch snapshot/identity/compatibility/range/finite-denominator/normalization/size/failure checks passed');
