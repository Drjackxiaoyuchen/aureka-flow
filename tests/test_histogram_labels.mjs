import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const c={window:{}};vm.runInNewContext(fs.readFileSync('aureka_flow/static/histogram-labels.js','utf8'),c);
const L=c.window.AurekaHistogramLabels,plain=x=>JSON.parse(JSON.stringify(x));
const axis={channel:'FITC$-A',transform:{kind:'asinh',t:262144,m:4.5,a:0}};
const source=stain=>({id:stain||'blank',sha256:'a'.repeat(64),filename:'synthetic.fcs',channels:[
  {id:'FITC-A',stain:'Unrelated',parameter_number:1},
  {id:'FITC$-A',stain,parameter_number:2,label:'Stale cached label'}]});
const calc=stains=>({analysis:{histogram_axis:'y',x:{channel:'Other'},y:axis},sources:stains.map(stain=>({source:source(stain)}))});
const s=source('CD19 <b> · 抗体 & test'),snapshot=JSON.stringify(s),a=JSON.stringify(axis);
const p=L.parameter(s,axis);assert.equal(JSON.stringify(s),snapshot);assert.equal(JSON.stringify(axis),a);
assert.equal(p.detector,'FITC$-A');assert.equal(p.parameter_number,2);assert.equal(p.stain,'CD19 <b> · 抗体 & test');
assert.equal(p.axis_title,'FITC$-A · CD19 <b> · 抗体 & test · asinh transformed');
assert.equal(L.plotlyText(p.axis_title),'FITC$-A · CD19 &lt;b&gt; · 抗体 &amp; test · asinh transformed');
p.transform.m=9;assert.equal(axis.transform.m,4.5);
const same=L.comparison(calc(['CD3','CD3']));assert(!same.mixed_stains);assert.equal(same.note,'');assert.equal(same.axis_title,'FITC$-A · CD3 · asinh transformed');
for(const stains of [['CD3','CD19'],['CD3',''],['CD3','cd3']]){
  const r=L.comparison(calc(stains));assert(r.mixed_stains);assert.equal(r.axis_title,'FITC$-A · asinh transformed');
  assert.match(r.note,/biological comparability/);assert.deepEqual(plain(r.parameters.map(p=>p.stain)),stains);
}
assert.equal(L.comparison(calc(['',''])).axis_title,'FITC$-A · asinh transformed');
assert.equal(L.comparison(calc([])).axis_title,'FITC$-A · asinh transformed');
for(const change of [s=>delete s.channels,s=>s.channels.pop(),s=>s.channels.push({...s.channels[1]}),s=>s.channels[1].id='FITC$-a',
  s=>delete s.channels[1].stain,s=>s.channels[1].stain=null,s=>delete s.channels[1].parameter_number]){
  const bad=source('CD3');change(bad);assert.throws(()=>L.parameter(bad,axis));
}
for(const spec of [null,{channel:'FITC$-A'}, {...axis,transform:{kind:'log'}}, {...axis,channel:'FITC-A '}])assert.throws(()=>L.parameter(s,spec));
assert.throws(()=>L.comparison({...calc(['CD3']),analysis:{histogram_axis:'z'}}));
console.log('Literal per-source detector/stain/parameter/transform labels, mixed/blank warnings, exact channel matching, escaping and isolation passed');
