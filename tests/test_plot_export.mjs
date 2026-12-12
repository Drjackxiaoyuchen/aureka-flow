import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {spawnSync} from 'node:child_process';
const context={window:{},TextEncoder,TextDecoder,ArrayBuffer,Uint8Array,DataView,atob};
vm.runInNewContext(fs.readFileSync('aureka_flow/static/plot-export.js','utf8'),context);
const P=context.window.AurekaPlotExport,plain=x=>JSON.parse(JSON.stringify(x));
assert.deepEqual(plain(P.settings({})),plain(P.defaults));
for(const bad of [{schema_version:5},{width:NaN},{height:600},{font_size:25},{format:'pdf'},
  {format:'png',width:2400,height:1800,scale:3},{title:'x'.repeat(121)},{note:'bad\nline'},
  {events:[0,1]},JSON.parse('{"__proto__":{}}'),{constructor:'x'}])assert.throws(()=>P.settings(bad));
const graph={data:[{type:'scattergl',x:[0,1,2],y:[4,5,6],customdata:[2,8,11],marker:{color:[1,2,3]}},
  {type:'bar',x:[0,1],y:[100,50]}],layout:{xaxis:{range:[-1,3],title:{text:'X'}},yaxis:{title:{text:'Y'}},
  shapes:[{type:'rect',x0:0,x1:1,y0:4,y1:5}],annotations:[{text:'Saved gate'}]}};
const before=JSON.stringify(graph),caption={title:'Default title',subtitle:'Source values',footer:'3 displayed / 500 full events'};
const fig=P.figure(graph,{title:'<b>Literal & safe</b>',note:'A <script> note'},caption);
assert.equal(fig.data[0].type,'scatter');assert.equal(fig.data[1].type,'bar');
assert.deepEqual(plain(fig.data[0].customdata),[2,8,11]);assert.deepEqual(plain(fig.layout.xaxis.range),[-1,3]);
assert.deepEqual(plain(fig.layout.shapes),graph.layout.shapes);
assert(fig.layout.title.text.includes('&lt;b&gt;Literal &amp; safe&lt;/b&gt;'));
assert(fig.layout.annotations.at(-1).text.includes('&lt;script&gt;'));
assert.throws(()=>P.figure(graph,{width:800,height:700,font_size:24,title:'长'.repeat(120),note:'长'.repeat(240)},caption));
const wrapped=P.figure(graph,{width:800,height:1400,font_size:24,title:'长'.repeat(120),note:'长'.repeat(240)},caption);
assert(wrapped.layout.title.text.includes('<br>'));assert(wrapped.layout.annotations.at(-1).text.includes('<br>'));
// Paper y=0 is the plot bottom, not the image bottom. Captions must fit the image
// even when changing output height/font or wrapping long bilingual text.
for(const preset of [{width:1100,height:900,font_size:14,note:'合成验证 · 非实验结果'},
  {width:2400,height:1800,font_size:24,note:'Long note '.repeat(20)},
  {width:800,height:1400,font_size:24,title:'长'.repeat(120),note:'长'.repeat(240)}]){
  const f=P.figure(graph,preset,caption),h=f.layout.height-f.layout.margin.t-f.layout.margin.b;
  let previousBottom=f.layout.margin.t+h+50;
  for(const a of f.layout.annotations.slice(-2)){
    assert.equal(a.yref,'paper');assert.equal(a.yanchor,'top');
    const top=f.layout.margin.t+(1-a.y)*h;
    const bottom=top+a.text.split('<br>').length*Math.ceil(a.font.size*1.3);
    assert(top>=previousBottom,'Caption overlaps the axes or preceding caption');
    assert(bottom<=f.layout.height-8,'Caption is clipped below the image');
    previousBottom=bottom;
  }
}
assert.equal(JSON.stringify(graph),before); // source graph, sampling and event identities unchanged
assert.equal(P.figure(graph,{format:'png'},caption).data[0].type,'scattergl');
assert.deepEqual(plain(P.copy({x:new Float32Array([1,2])})),{x:[1,2]});

// Version-1 formatting presets upgrade without inventing a visible callout.
assert.equal(P.settings({schema_version:1,title:'Legacy'}).schema_version,4);
assert.equal(P.settings({schema_version:1}).annotation_enabled,false);
for(const bad of [{annotation_x:NaN},{annotation_x:-.1},{annotation_y:1.1},{annotation_y:'0.5'},
  {annotation_enabled:'yes'},{annotation_enabled:true},{annotation_text:'x'.repeat(161)},
  {schema_version:1,annotation_x:.5}])assert.throws(()=>P.settings(bad));
const annotated=P.figure(graph,{annotation_enabled:true,annotation_text:'Population <A> & control',annotation_x:.8,annotation_y:.7},caption);
const callout=annotated.layout.annotations.at(-1);
assert.equal(callout.name,'aureka-user-callout');assert.equal(callout.xref,'paper');assert.equal(callout.yref,'paper');
assert.equal(callout.x,.8);assert.equal(callout.y,.7);assert.equal(callout.xanchor,'right');assert.equal(callout.yanchor,'top');
assert(callout.text.includes('&lt;A&gt;'));assert.deepEqual(plain(annotated.data[0].customdata),[2,8,11]);
assert.deepEqual(plain(annotated.layout.shapes),graph.layout.shapes);assert.equal(JSON.stringify(graph),before);
// A 12-line, 24px callout cannot fit below the middle of a 700px image's plot.
// The same text fits at an inward-facing edge or in a taller image.
const longCallout={width:800,height:700,font_size:24,annotation_enabled:true,
  annotation_text:'长'.repeat(160),annotation_x:.5,annotation_y:.5};
assert.throws(()=>P.figure(graph,longCallout,caption),/Annotation is too tall/);
for(const change of [{annotation_y:1},{annotation_y:0},{height:1100}]){
  const f=P.figure(graph,{...longCallout,...change},caption),a=f.layout.annotations.at(-1);
  const h=f.layout.height-f.layout.margin.t-f.layout.margin.b;
  const anchorY=(1-a.y)*h,box=a.text.split('<br>').length*Math.ceil(a.font.size*1.3)+12;
  const top=a.yanchor==='top'?anchorY:anchorY-box;
  assert(top>=0&&top+box<=h,'Complete annotation box must remain inside the plot');
  assert.deepEqual(plain(f.data[0].customdata),[2,8,11]);
}
assert.equal(JSON.stringify(graph),before);
const record={source_sha256:'a'.repeat(64),note:'</metadata><script>bad</script>',indices:[2,8,11]};
const svg=P.svgRecord('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0L1 1"/></svg>',record);
assert(svg.includes('&lt;/metadata&gt;'));assert.equal((svg.match(/<metadata /g)||[]).length,1);
assert(!svg.includes('<script>'));assert.throws(()=>P.svgRecord('<html/>',record));
assert.deepEqual(Array.from(P.imageBytes('data:image/png;base64,AQID','png')),[1,2,3]);
assert.equal(new TextDecoder().decode(P.imageBytes('data:image/svg+xml,'+encodeURIComponent(svg),'svg')),svg);
assert.throws(()=>P.imageBytes('data:text/html;base64,AQID','png'));
const archive=P.archive([{name:'plot.svg',bytes:new TextEncoder().encode(svg)},
  {name:'plot-record.json',bytes:new TextEncoder().encode(JSON.stringify(record))}]);
// Independent standard-library ZIP/XML reader verifies CRCs, payloads and Unicode escaping.
const py=spawnSync(process.env.PYTHON||(process.platform==='win32'?'python':'python3'),['-c',`
import io,sys,zipfile,json,xml.etree.ElementTree as ET
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
 assert z.testzip() is None
 assert z.namelist()==['plot.svg','plot-record.json']
 record=json.loads(z.read('plot-record.json'))
 root=ET.fromstring(z.read('plot.svg'))
 metadata=root.find('{http://www.w3.org/2000/svg}metadata')
 assert json.loads(metadata.text)==record
 assert record['indices']==[2,8,11]
 print('ZIP CRC and SVG record round trip passed')
`],{input:Buffer.from(archive),encoding:'utf8'});
assert.equal(py.status,0,py.stderr||py.error?.message);console.log(py.stdout.trim());
assert.throws(()=>P.archive([{name:'../plot.svg',bytes:new Uint8Array()}, {name:'plot-record.json',bytes:new Uint8Array()}]));
console.log('Plot export checks passed: preset bounds, vectors, sampling, axes, gates, escaping and ZIP interoperability.');

// Arrow settings migrate old presets without inventing a new mark.
assert.equal(P.settings({schema_version:2,annotation_enabled:true,annotation_text:'Old'}).annotation_arrow_enabled,false);
for(const bad of [{schema_version:2,annotation_arrow_enabled:true},{annotation_arrow_enabled:1},
  {annotation_target_x:NaN},{annotation_target_y:-1},{annotation_target_x:'0.5'},
  {annotation_enabled:true,annotation_text:'A',annotation_arrow_enabled:true,annotation_x:.5,annotation_y:.5}])assert.throws(()=>P.settings(bad));
const arrowInput={width:1000,height:800,annotation_enabled:true,annotation_text:'Arrow <A>',
  annotation_x:.2,annotation_y:.8,annotation_arrow_enabled:true,annotation_target_x:.6,annotation_target_y:.4};
const arrowGraph=P.copy(graph);arrowGraph.layout.margin={l:80,r:20};
const arrowBefore=JSON.stringify(arrowGraph);
for(const format of ['svg','png']){
  const f=P.figure(arrowGraph,{...arrowInput,format},caption),a=f.layout.annotations.find(a=>a.name==='aureka-user-arrow');
  // Independent 1000 - 80 - 20 = 900 wide, 800 - 120 - (88 + 13) = 579 high.
  assert.equal(a.xref,'paper');assert.equal(a.yref,'paper');assert.equal(a.axref,'pixel');assert.equal(a.ayref,'pixel');
  assert.equal(a.x,.6);assert.equal(a.y,.4);assert(Math.abs(a.ax+360)<1e-10);assert(Math.abs(a.ay+231.6)<1e-10);
  const text=f.layout.annotations.at(-1);assert.equal(text.x,.2);assert.equal(text.y,.8);assert.equal(text.showarrow,false);
  assert.deepEqual(plain(f.data[0].customdata),[2,8,11]);assert.deepEqual(plain(f.layout.shapes),plain(arrowGraph.layout.shapes));
  assert(!P.figure(arrowGraph,{...arrowInput,annotation_arrow_enabled:false,format},caption).layout.annotations.some(a=>a.name==='aureka-user-arrow'));
}
assert.equal(JSON.stringify(arrowGraph),arrowBefore);
console.log('Arrow checks passed: explicit paper targets, pixel vector geometry, legacy migration, validation and unchanged data/gates.');

// Four independent slots retain order, per-note guards and original event identity.
const extra={annotation_enabled:true,annotation_text:'Second <B>',annotation_x:.85,annotation_y:.2,
  annotation_arrow_enabled:true,annotation_target_x:.6,annotation_target_y:.4};
const multiInput={...arrowInput,annotation_items:[extra,{annotation_enabled:false,annotation_text:'Retained off'},
  {annotation_enabled:true,annotation_text:'Fourth',annotation_x:.7,annotation_y:.9}]};
const normalized=P.settings(multiInput);assert.equal(normalized.schema_version,4);assert.equal(normalized.annotation_items.length,3);
extra.annotation_text='External mutation';assert.equal(normalized.annotation_items[0].annotation_text,'Second <B>');
const multi=P.figure(arrowGraph,normalized,caption);
assert.deepEqual(plain(multi.layout.annotations.filter(a=>a.name?.startsWith('aureka-user-callout')).map(a=>a.name)),['aureka-user-callout','aureka-user-callout-2','aureka-user-callout-4']);
assert.deepEqual(plain(multi.layout.annotations.filter(a=>a.name?.startsWith('aureka-user-arrow')).map(a=>[a.x,a.y])),[[.6,.4],[.6,.4]]);
assert.deepEqual(plain(multi.data[0].customdata),[2,8,11]);assert.deepEqual(plain(multi.layout.shapes),plain(arrowGraph.layout.shapes));
for(const annotation_items of [null,{},[null],[{events:[1]}],[{annotation_x:NaN}],Array(4).fill({})])assert.throws(()=>P.settings({annotation_items}));
assert.throws(()=>P.settings({schema_version:3,annotation_items:[]}));
const legacy3=P.settings({...arrowInput,schema_version:3});assert.deepEqual(plain(legacy3.annotation_items),[]);assert.equal(legacy3.annotation_arrow_enabled,true);
assert.throws(()=>P.figure(arrowGraph,{width:800,height:700,font_size:24,annotation_items:[{annotation_enabled:true,annotation_text:'长'.repeat(160),annotation_x:.5,annotation_y:.5}]},caption));
const independent=P.annotations(normalized);independent[1].annotation_x=0;assert.equal(normalized.annotation_items[0].annotation_x,.85);
console.log('Multiple callout checks passed: four slots, independent visibility/geometry, strict nested settings, old presets and complete-text guards.');

const order=multi.layout.annotations.map(a=>a.name||'');assert(order.lastIndexOf('aureka-user-arrow-2')<order.indexOf('aureka-user-callout')); // every label stays above every arrow
