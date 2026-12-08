import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {spawnSync} from 'node:child_process';
const ctx={window:{},TextEncoder};
for(const name of ['plot-export','figure-layout'])vm.runInNewContext(fs.readFileSync(`aureka_flow/static/${name}.js`,'utf8'),ctx);
const P=ctx.window.AurekaPlotExport,L=ctx.window.AurekaFigureLayout,plain=x=>JSON.parse(JSON.stringify(x));
for(const input of [null,[],{unexpected:true},{schema_version:2},{columns:3},{columns:'2'},
  {panel_width:799},{panel_width:1000.5},{panel_height:NaN},{format:'pdf'},{scale:4}])assert.throws(()=>L.settings(input));
for(const count of [0,5,1.5])assert.throws(()=>L.grid({},count));
assert.throws(()=>L.grid({format:'png',scale:3},4));
const g=L.grid({columns:2,panel_width:800,panel_height:700},3);
// Three independent cells in two columns: 24px page padding/gap and 32px headings.
assert.equal(g.width,1672);assert.equal(g.height,1536);
assert.deepEqual(plain(g.cells.map(c=>[c.label,c.x,c.y,c.width,c.height])),[
  ['A',24,24,800,700],['B',848,24,800,700],['C',24,780,800,700]]);
assert.equal(L.grid({columns:2},1).columns,1);
const odd=L.grid({format:'png',panel_width:1001,panel_height:701,scale:1.5},1);
assert.equal(odd.pixel_width,1574);assert.equal(odd.pixel_height,1172);
const svg='<svg xmlns="http://www.w3.org/2000/svg" width="800" height="700"><defs><clipPath id="clip"><rect width="100" height="100"/></clipPath><path id="mark" d="M0 0L1 1"/></defs><g clip-path="url(#clip)"><use href="#mark"/></g><g style="clip-path:url(\'#clip\')"/><g style="clip-path:url(&quot;#clip&quot;)"/></svg>';
const original={svg,label:'Synthetic <A>',record:{created_at:'2026-12-08T00:00:00Z',
  export_settings:{width:800,height:700},calculation:{gate_revision:2,event_identity:'original',sources:[{source:{sha256:'a'.repeat(64)},effective_gates:[{name:'Cells'}]}]},
  statistics:[{count:30000,percent_parent:100}],figure:{data:[{type:'scatter',x:[2,5],y:[7,9],customdata:[11,19]}],layout:{xaxis:{range:[0,10]},shapes:[{x0:1,x1:5}]}}}};
const collection=L.create();const first=collection.add(original);collection.add(original);
original.record.figure.data[0].x[0]=99;original.record.calculation.sources[0].effective_gates[0].name='changed';
assert.equal(collection.list()[0].record.figure.data[0].x[0],2);
assert.equal(collection.list()[0].record.calculation.sources[0].effective_gates[0].name,'Cells');
collection.move(0,1);assert.equal(collection.list()[1].id,first);collection.remove(0);assert.equal(collection.list()[0].id,first);
assert.throws(()=>collection.move(0,-1));assert.throws(()=>collection.remove(8));
collection.add(collection.list()[0]);collection.add(collection.list()[0]);collection.add(collection.list()[0]);
assert.throws(()=>collection.add(original));assert.throws(()=>L.create(20).add(original));
const list=collection.list(),record=L.record(list,{columns:2,panel_width:800,panel_height:700},'2026-12-08T00:00:00Z');
const manifest=L.manifest(record);assert(!manifest.panels[0].record.figure);
assert.deepEqual(plain(manifest.panels[0].record.calculation),plain(record.panels[0].record.calculation));
assert.deepEqual(plain(record.panels[0].record.figure.data[0].customdata),[11,19]);
const image=P.svgRecord(L.compose(list,{columns:2,panel_width:800,panel_height:700}),manifest);
// Parse the composed document independently, checking every ID/reference, cells
// and preserved original detector coordinates/indices, not only string prefixes.
const py=`import json,sys,xml.etree.ElementTree as E,re
x=json.load(sys.stdin);r=E.fromstring(x['svg']);ns={'s':'http://www.w3.org/2000/svg'}
ids=[e.attrib['id'] for e in r.iter() if 'id' in e.attrib]
assert len(ids)==len(set(ids))
for e in r.iter():
 for k,v in e.attrib.items():
  if k.endswith('href') and v.startswith('#'):assert v[1:] in ids
  for match in re.finditer(r'url\\([\\\"\\\']?#([^\\)\\\"\\\']+)',v):assert match[1] in ids
panels=r.findall('s:svg',ns);assert len(panels)==4
assert [(int(e.attrib['x']),int(e.attrib['y'])) for e in panels]==[(24,56),(848,56),(24,812),(848,812)]
assert all(e.attrib['viewBox']=='0 0 800 700' for e in panels)
m=json.loads(r.find('s:metadata',ns).text);assert m['panels'][0]['record']['calculation']['sources'][0]['source']['sha256']=='a'*64
assert not r.findall('.//s:image',ns)
print('Independent XML layout/ID/reference/provenance checks passed')`;
const check=spawnSync(process.env.PYTHON||'python3',['-c',py],{input:JSON.stringify({svg:image}),encoding:'utf8'});
assert.equal(check.status,0,check.stderr);console.log(check.stdout.trim());
collection.clear();assert.equal(collection.list().length,0);
console.log('Figure layout checks passed: frozen sources/indices, strict presets, independent cells, bounds, reorder, size caps and scoped SVG.');
