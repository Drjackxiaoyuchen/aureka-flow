/* Browser UI. Only geometry is sent to FlowKit; displayed event indices never define gates. */
const $ = id => document.getElementById(id);
const colors = ['#4200ac', '#6fc0a9', '#9270cf', '#3d328f', '#a6d7c8', '#b49ae2'];
const startup = new URLSearchParams(window.location.search);
const state = {samples: [], gates: [], selected: startup.get('sample'), population: 'root', tab: 'explore',
  selection: null, tool: 'select', view: null, revision: 0, compareIds: new Set(), busy: 0, dirty: false};
let gateDrawing, gatePlotEditor, drawingInfo=null, annotationPosition, figureLayoutUI, annotationListUI, histogramBatchUI;
const axisRanges=AurekaAxisRanges.create(),rangeBindings=new WeakMap();
const drawingTools=[['box-tool','select'],['ellipse-tool','ellipse'],['lasso-tool','lasso'],['freehand-tool','freehand'],['zoom-tool','zoom'],['pan-tool','pan']];
const fmt = v => v == null ? '—' : Number(v).toLocaleString(undefined, {maximumFractionDigits: 3});
const pct = v => v == null ? '—' : `${Number(v).toFixed(2)}%`;
const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const compensationLabel = mode => mode==='xml'?'XML compensation · reconstructed strategy':mode==='fcs'?'Embedded spillover compensated':'Source values · no added compensation';

function notice(message, error=false) {
  $('notice').textContent = message; $('notice').classList.toggle('error', error); $('notice').hidden = !message;
}
async function api(url, data, method) {
  const options = {method: method || (data === undefined ? 'GET' : 'POST'),credentials:'same-origin'};
  if (data instanceof FormData) options.body = data;
  else if (data !== undefined) {options.headers = {'Content-Type': 'application/json'}; options.body = JSON.stringify(data);}
  const response = await fetch(url, options);
  if (!response.ok) {
    let body; try {body = await response.json();} catch {throw new Error(`Server returned ${response.status}.`);}
    const detail = body.detail;
    throw new Error(Array.isArray(detail) ? detail.map(e => `${e.loc?.slice(1).join('.') || 'Input'}: ${e.msg}`).join('\n') : detail || 'Request failed.');
  }
  return response;
}
async function json(url, data, method) {return (await api(url, data, method)).json();}
async function run(action, label='Calculating across all events…') {
  state.busy++; $('busy-label').textContent = label; $('busy').hidden = false;
  document.querySelectorAll('button, #loaded select').forEach(x => x.disabled = true);
  figureLayoutUI?.updateControls();
  try {await action();} catch (error) {notice(error.message || String(error), true);}
  finally {
    state.busy--; if (!state.busy) {$('busy').hidden = true; document.querySelectorAll('button, #loaded select').forEach(x => x.disabled = false);updatePlotControls();updateDrawingControls();updateGateHistoryControls();updatePlotExportControls();figureLayoutUI?.updateControls();histogramBatchUI?.updateControls();renderSampleGroups();if($('xml-dialog')?.open)updateXmlReview();}
  }
}
async function download(url, data, filename) {
  const response = await api(url, data);
  const blob = await response.blob(), link = document.createElement('a'), href = URL.createObjectURL(blob);
  link.href = href; link.download = filename; document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(href), 30000);
}
const current = () => state.samples.find(x => x.id === state.selected);
const isHistogram = () => $('plot-type').value === 'histogram';
const backgateContext = () => state.capabilities?.backgating ? $('backgate-context').value : '';
function transform(axis) {
  const result = {kind: $(`${axis}-scale`).value};
  for (const key of ['t','m','w','a']) {
    const input = $(`${axis}-${key}`);
    if (input.value === '') throw new Error('Transform parameters cannot be empty.');
    result[key] = Number(input.value);
  }
  return result;
}
function axisSpec(axis) {return {channel: $(`${axis}-channel`).value, transform: transform(axis)};}
function viewSpec() {
  const spec={sample_id: state.selected, x: axisSpec('x'), y: isHistogram()?null:axisSpec('y'), compensation: $('compensation').value, population: state.population, max_points: 25000};
  if(isHistogram())Object.assign(spec,{plot_type:'histogram',histogram_bins:Number($('histogram-bins').value)});
  if(backgateContext())spec.context_population=backgateContext();
  return spec;
}
function comparisonSpec() {
  const spec={sample_ids: state.samples.filter(x => state.compareIds.has(x.id)).map(x => x.id),
    x: axisSpec('x'), y: isHistogram()?null:axisSpec('y'), compensation: $('compensation').value, population: $('compare-population').value || 'root',histogram_axis: isHistogram()?'x':$('histogram-axis').value};
  if(state.capabilities?.histogram_overlays)spec.histogram_bins=Number($('overlay-bins').value);
  const group=selectedSampleGroup();
  if(group&&groupMatchesChecked(group))spec.sample_group=group.name;
  return spec;
}
function updateBackgateControl() {
  const previous=$('backgate-context').value,ancestors=[];
  let gate=state.gates.find(g=>g.name===state.population);
  while(gate){ancestors.push(gate.parent);gate=state.gates.find(g=>g.name===gate.parent);}
  $('backgate-context').innerHTML='<option value="">Off · draw gates</option>'+ancestors.map(name=>`<option value="${esc(name)}">${esc(name==='root'?'All events':name)}</option>`).join('');
  $('backgate-context').value=ancestors.includes(previous)?previous:'';
  $('backgate-context').disabled=!!state.busy||!ancestors.length;
}
function effectiveTool(){return backgateContext()&&!['pan','zoom'].includes(state.tool)?'pan':state.tool;}
function drawingHint() {
  if(state.tool==='zoom')return 'Drag a box to zoom. Use Pan to move, or Auto both axes to reset.';
  if(backgateContext())return 'Backgating preview · turn Off to draw new gates in this population.';
  return state.tool==='pan'?'Drag to pan. Choose a gate tool to draw.':isHistogram()?'Drag left to right across an X range, then Save population.':state.tool==='lasso'?'Click polygon corners, then Finish polygon or press Enter.':state.tool==='freehand'?'Drag a closed freehand outline, release to finish, then save.':state.tool==='ellipse'?'Drag opposite corners of an ellipse, then Save population.':'Drag a rectangle on the plot, then Save population.';
}
function updatePlotControls() {
  const hist=isHistogram(),supported=!!state.capabilities?.range_gates;
  updateBackgateControl();
  const context=backgateContext();
  const option=$('plot-type').querySelector('[value="histogram"]');
  option.disabled=!supported;option.textContent=supported?'Histogram':'Histogram · restart server to enable';
  document.body.classList.toggle('histogram-mode',hist);
  document.body.classList.toggle('backgating-mode',!!context);
  $('backgate-settings').hidden=!state.capabilities?.backgating||state.tab!=='explore';
  $('backgate-help').textContent=context?'Purple: selected population. Gray: ancestor. Counts and downloads still use the selected population.':'Select a saved population to inspect it against an ancestor on any channels.';
  $('overlay-settings').hidden=!state.capabilities?.histogram_overlays;
  $('table-scope-control').hidden=!state.capabilities?.population_table;
  document.querySelectorAll('.histogram-setting').forEach(el=>el.hidden=!hist||state.tab!=='explore');
  ['y-channel-control','y-scale-control','xy-divider','compensation-divider','swap-axes','quadrants-panel','y-min-control','y-max-control','comparison-axis-control','lasso-tool','freehand-tool'].forEach(id=>$(id).hidden=hist);
  $('ellipse-tool').hidden=hist||!state.capabilities?.ellipse_gates;
  document.querySelector('#transform-fields .parameter-row:last-child').hidden=hist;
  $('box-tool').querySelector('span').textContent=hist?'Range':'Rectangle';
  $('box-tool').title=hist?'Drag horizontally to select a channel range':'Drag to draw a rectangular gate';
  $('plot-mode-help').textContent=state.tab==='compare'?'Full-event distributions with shared bin edges. Choose normalization below.':context?'Backgating preview · turn Off below to resume drawing.':hist?'All finite population events · drag an X range to gate.':'Choose any FCS channel on either axis.';
  $('y-metric-title').textContent=hist?'Finite · X channel':'Median · Y channel';
  if(hist&&['lasso','ellipse','freehand'].includes(state.tool))state.tool='select';
  for(const [id,tool] of drawingTools){
    const active=effectiveTool()===tool;
    $(id).classList.toggle('active',active);$(id).setAttribute('aria-pressed',String(active));
    if(context&&!['pan','zoom'].includes(tool))$(id).disabled=true;
  }
  $('save-gate').disabled=!!state.busy||!!context;
  $('save-quadrants').disabled=!!state.busy||!!context;
  gateDrawing?.setTool(hist&&effectiveTool()==='select'?'range':effectiveTool());
}
function setAxis(axis, spec) {
  $(`${axis}-channel`).value = spec.channel; $(`${axis}-scale`).value = spec.transform.kind;
  for (const key of ['t','m','w','a']) $(`${axis}-${key}`).value = spec.transform[key];
}
function labelAxis(axis) {
  const spec = axisSpec(axis), ch = current()?.channels.find(x => x.id === spec.channel);
  return `${ch?.label || spec.channel} · ${spec.transform.kind === 'linear' ? 'linear' : spec.transform.kind + ' transformed'}`;
}
function rangeCoordinates() {
  const comparison=state.tab==='compare';
  const horizontal=comparison?comparisonSpec().histogram_axis:'x';
  const distribution=comparison||isHistogram();
  const normalization=comparison?$('overlay-normalization').value:$('histogram-normalization').value;
  return {keys:{x:JSON.stringify(['x',AurekaAxisRanges.channelKey(axisSpec(horizontal),$('compensation').value)]),
    y:distribution?JSON.stringify(['histogram-height',comparison?'overlay':'single',normalization]):JSON.stringify(['y',AurekaAxisRanges.channelKey(axisSpec('y'),$('compensation').value)])},
    labels:{x:labelAxis(horizontal),y:distribution?(normalization==='count'||normalization==='counts'?'Event count':normalization==='modal'?'Peak-normalized bin height (%)':!comparison&&backgateContext()?'Ancestor events per bin (%)':'Population events per bin (%)'):labelAxis('y')}};
}
function syncAxisRanges() {
  const coordinates=rangeBindings.get($(state.tab==='compare'?'histogram':'scatter'))??rangeCoordinates();
  for(const axis of ['x','y']){
    const range=axisRanges.get(coordinates.keys[axis]);
    $(`range-${axis}-context`).textContent=coordinates.labels[axis];
    $(`view-${axis}min`).value=range?.[0]??'';$(`view-${axis}max`).value=range?.[1]??'';
  }
}
function bindAxisRanges(graph,coordinates,scatter=false) {
  rangeBindings.set(graph,coordinates);
  const {keys}=coordinates;
  graph.removeAllListeners('plotly_relayout');
  graph.on('plotly_relayout',event=>{axisRanges.capture(keys,event);syncAxisRanges();if(scatter)gateDrawing.sync();});
  syncAxisRanges();
}
async function applyAxisRanges(autoAxes=[]) {
  const graph=$(state.tab==='compare'?'histogram':'scatter');
  if(!graph.layout)throw new Error('Load a sample and display a plot first.');
  const {keys}=rangeBindings.get(graph),update={};
  if(!autoAxes.length&&['x','y'].some(axis=>['min','max'].some(bound=>$(`view-${axis}${bound}`).validity.badInput)))throw new Error('Display ranges require valid numbers.');
  // Validate both fields before changing either stored display range.
  const values=autoAxes.length?null:Object.fromEntries(['x','y'].map(axis=>[axis,AurekaAxisRanges.parse($(`view-${axis}min`).value,$(`view-${axis}max`).value,axis.toUpperCase())]));
  for(const axis of autoAxes.length?autoAxes:['x','y']){
    const range=values?.[axis]??null;axisRanges.set(keys[axis],range);
    update[axis+'axis.autorange']=!range;if(range)update[axis+'axis.range']=range;
  }
  await Plotly.relayout(graph,update);syncAxisRanges();gateDrawing.sync();notice('Display ranges updated. Full-event counts and saved gates are unchanged.');
}
function resetSelection() {
  state.selection = null;
  gateDrawing?.clear();
  ['x-min','x-max','y-min','y-max','expression-threshold','binding-threshold'].forEach(id => $(id).value = '');
  $('selection-note').textContent = drawingHint();
  $('selection-ready').hidden = true;
  document.querySelector('.bounds-grid').hidden = false;
}
function renderSamples() {
  $('sample-count').textContent = state.samples.length;
  $('samples').innerHTML = state.samples.map((sample,i) => `<div class="sample-row ${sample.id === state.selected ? 'active' : ''}"><button class="sample-button" data-sample="${sample.id}" title="${esc(sample.filename)}"><strong><span style="color:${colors[i%colors.length]}">●</span> ${esc(sample.filename)}</strong><small>${fmt(sample.events)} events · ${sample.channels.length} channels</small></button><button class="remove-sample" data-remove="${sample.id}" aria-label="Remove ${esc(sample.filename)}">×</button></div>`).join('');
  $('samples').querySelectorAll('[data-sample]').forEach(el => el.onclick = () => run(() => selectSample(el.dataset.sample)));
  $('samples').querySelectorAll('[data-remove]').forEach(el => el.onclick = () => run(async () => {
    await json(`/api/samples/${el.dataset.remove}`, undefined, 'DELETE');
    await refresh(); state.dirty = true;
  }));
}
function setupChannels(preserve=true) {
  const sample = current(); if (!sample) return;
  if(sample.channels.length===1&&state.capabilities?.range_gates)$('plot-type').value='histogram';
  const url = new URL(window.location.href);
  url.searchParams.set('sample', sample.id); url.searchParams.delete('uploaded');
  window.history.replaceState(null, '', url);
  const previous = {x: $('x-channel').value, y: $('y-channel').value};
  for (const axis of ['x','y']) {
    $(`${axis}-channel`).innerHTML = sample.channels.map(ch => `<option value="${esc(ch.id)}">${esc(ch.label)}</option>`).join('');
    const fallback = axis === 'x' ? sample.channels.find(c => c.id === 'FSC-A') : sample.channels.find(c => c.id === 'SSC-A');
    $(`${axis}-channel`).value = preserve && sample.channels.some(c => c.id === previous[axis]) ? previous[axis] : fallback?.id || sample.channels[axis === 'x' ? 0 : Math.min(1,sample.channels.length-1)].id;
  }
  $('sample-title').textContent = sample.filename;
  $('source-note').textContent = `${sample.origin}  ·  FCS ${sample.fcs_version || 'unknown'}  ·  SHA-256 ${sample.sha256.slice(0,16)}…`;
  const review = sample.import_review, reported = review?.source_reported;
  const matrixLabel = sample.xml_compensation_available ? 'Reviewed XML matrix ready · source compensation history unverified'
    : review?.embedded_matrix_status === 'usable' ? 'Embedded matrix ready'
    : review?.embedded_matrix_status === 'unusable' ? `Embedded matrix unavailable: ${sample.compensation_error}` : 'No embedded matrix';
  $('import-review').textContent = [reported?.cyt, reported?.creator, matrixLabel,
    'Confirm the source export settings before adding compensation.'].filter(Boolean).join(' · ');
  const fcsOption = $('compensation').querySelector('[value="fcs"]');
  fcsOption.textContent = sample.compensation_available ? 'Embedded FCS spillover' : 'Embedded FCS spillover · unavailable';
  const xmlOption=$('compensation').querySelector('[value="xml"]');
  xmlOption.textContent=sample.xml_compensation_available?'XML compensation (reviewed import)':'XML compensation · import XML first';
  // Never silently change the requested compensation when moving between samples.
}
function renderPopulationOptions() {
  const previous = $('compare-population').value;
  $('compare-population').innerHTML = `<option value="root">All events</option>` + state.gates.map(g => `<option value="${esc(g.name)}">${esc(g.name)}</option>`).join('');
  $('compare-population').value = state.gates.some(g => g.name === previous) ? previous : 'root';
  $('gate-count').textContent = state.gates.length;
}
async function refresh(options = {}) {
  const data = await json('/api/state');
  const oldIds = new Set(state.samples.map(s => s.id));
  state.samples = data.samples; state.gates = data.gates;
  state.gateOverrides=data.gate_overrides||[];
  const loadedHashes=new Set(state.samples.map(s=>s.sha256)),missingOverrides=new Set(state.gateOverrides.filter(o=>!loadedHashes.has(o.source_sha256)).map(o=>o.source_sha256));
  $('sample-override-note').hidden=!state.gateOverrides.length;
  $('sample-override-note').textContent=`${state.gateOverrides.length} source-specific gate adjustments${missingOverrides.size?` · ${missingOverrides.size} source files missing; reload exact FCS bytes to restore their adjustments.`:'. Adjusted gates are marked on the selected sample.'}`;
  state.sampleGroups=data.sample_groups||[];state.groupRevision=data.group_revision||0;
  $('gate-save-status').hidden=true;
  state.workspace=data.workspace;state.capabilities=data.capabilities;state.gateHistory=data.gate_history;
  updateGateHistoryControls();
  $('workspace-source').hidden=!data.imported_workspace;
  if(data.imported_workspace){
    $('workspace-title').textContent=`${data.imported_workspace.filename} · ${data.imported_workspace.mode==='reconstructed'?'Reconstructed gates · count review required':'Original XML preserved'}`;
    $('workspace-note').textContent=data.imported_workspace.mode==='reconstructed'?data.imported_workspace.note:'Original gate hierarchy, compensation and scales are retained. No instrument gates applied.';
  }
  if(isHistogram()&&!data.capabilities?.range_gates)$('plot-type').value='density';
  updatePlotControls();
  $('app-version').textContent='v'+data.version;
  const hosted=data.workspace?.mode==='server';
  $('workspace-mode').textContent=hosted?'SERVER WORKSPACE':'LOCAL WORKSPACE';
  $('connection-label').textContent='Private browser session';
  $('storage-note').textContent=hosted?`Files are uploaded to this server for your session. Download results before ${Math.round(data.workspace.idle_timeout_seconds/60)} minutes of inactivity.`:'Analysis runs on this computer. Each browser has its own workspace. Download results before leaving.';
  $('clear-workspace').hidden=!data.workspace;
  $('download-analysis').hidden=!data.workspace;
  if(data.limits){window.AurekaIntake.limits=data.limits;document.querySelector('.intake-copy small').textContent=`FCS files or ZIP archives · up to ${Math.round(data.limits.file_bytes/1024**2)} MB each · ${hosted?'server':'local'} analysis`;}
  $('fk-version').textContent = data.flowkit_version;
  state.samples.forEach(s => {if (!oldIds.has(s.id)) state.compareIds.add(s.id);});
  if (!state.samples.some(x => x.id === state.selected)) state.selected = state.samples[0]?.id || null;
  if (state.population !== 'root' && !state.gates.some(g => g.name === state.population)) state.population = 'root';
  $('empty').hidden = !!state.selected; $('loaded').hidden = !state.selected;
  document.body.classList.toggle('has-samples', !!state.selected);
  renderSamples(); renderPopulationOptions();
  if (state.selected) {setupChannels(options.preserveChannels !== false); await updateView();}
}
async function selectSample(id) {
  state.selected = id; renderSamples(); setupChannels(); resetSelection(); await updateView();
}
function baseLayout() {
  return {font:{family:'-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif',size:11,color:'#77718b'},
    paper_bgcolor:'#fff',plot_bgcolor:'#fff',margin:{l:72,r:27,t:15,b:63},showlegend:false,
    newselection:{line:{color:'#4200ac',width:2}},activeselection:{fillcolor:'rgba(66,0,172,0.07)'},
    hoverlabel:{bgcolor:'#fff',bordercolor:'#c4b0e7',font:{color:'#33266c'}},
    xaxis:{title:{text:labelAxis('x'),standoff:17,font:{size:11}},gridcolor:'#f0edf5',zerolinecolor:'#ded6eb',linecolor:'#e6e1ef',ticks:'outside',ticklen:3,automargin:true},
    yaxis:{title:{text:isHistogram()?($('histogram-normalization').value==='percent'?(backgateContext()?'Ancestor events per bin (%)':'Population events per bin (%)'):'Event count'):labelAxis('y'),standoff:12,font:{size:11}},gridcolor:'#f0edf5',zerolinecolor:'#ded6eb',linecolor:'#e6e1ef',ticks:'outside',ticklen:3,automargin:true}};
}
function density(x,y) {
  if (!x.length) return [];
  let xmin=Infinity,xmax=-Infinity,ymin=Infinity,ymax=-Infinity;
  for(let i=0;i<x.length;i++){xmin=Math.min(xmin,x[i]);xmax=Math.max(xmax,x[i]);ymin=Math.min(ymin,y[i]);ymax=Math.max(ymax,y[i]);}
  const sx=xmax-xmin||1,sy=ymax-ymin||1, bins=new Map();
  const keys=x.map((v,i)=>`${Math.floor((v-xmin)/sx*90)},${Math.floor((y[i]-ymin)/sy*90)}`);
  for(const k of keys) bins.set(k,(bins.get(k)||0)+1);
  return keys.map(k=>Math.log1p(bins.get(k)));
}
function sameAxis(a,b) {return !!a&&!!b&&a.channel === b.channel && ['kind','t','m','w','a'].every(k=>a.transform[k] === b.transform[k]);}
function sampleGateOverride(name,uid=state.selected){
  const hash=state.samples.find(s=>s.id===uid)?.sha256;
  return (state.gateOverrides||[]).find(o=>o.source_sha256===hash&&o.gate_name===name);
}
function sampleGate(gate,uid=state.selected){
  const override=sampleGateOverride(gate.name,uid);
  return override?{...gate,...(override.bounds?{bounds:override.bounds}:{vertices:override.vertices})}:gate;
}
function gateShapes(view) {
  const spec=viewSpec(), shapes=[], annotations=[];
  if (!view.display_count||view.context) return {shapes,annotations};
  const hist=isHistogram();
  let xmin=hist?view.histogram.edges[0]:Infinity,xmax=hist?view.histogram.edges.at(-1):-Infinity,ymin=Infinity,ymax=-Infinity;
  if(!hist)for(let i=0;i<view.x.length;i++){xmin=Math.min(xmin,view.x[i]);xmax=Math.max(xmax,view.x[i]);ymin=Math.min(ymin,view.y[i]);ymax=Math.max(ymax,view.y[i]);}
  const dx=(xmax-xmin||1)*.08,dy=(ymax-ymin||1)*.08;
  for(const gate of state.gates.map(g=>sampleGate(g))) {
    if(gate.kind==='boolean')continue;
    if(gate.parent!==state.population || gate.compensation!==spec.compensation || !sameAxis(gate.x,spec.x)) continue;
    const range=gate.kind==='range'||(gate.kind==='rectangle'&&gate.bounds[2]===null&&gate.bounds[3]===null);
    if(hist&&!range || !hist&&!range&&!sameAxis(gate.y,spec.y))continue;
    const common={line:{color:'#6fc0a9',width:2.2},fillcolor:'rgba(111,192,169,0.045)',layer:'above'};
    let ax,ay;
    if(range){
      const [a,b]=gate.bounds;
      shapes.push({type:'rect',x0:a??xmin-dx,x1:b??xmax+dx,yref:'paper',y0:0,y1:1,...common});
      annotations.push({x:a??xmin,yref:'paper',y:.98,text:esc(gate.name),showarrow:false,xanchor:'left',yanchor:'top',font:{size:10,color:'#4200ac'},bgcolor:'#ffffffdd'});
      continue;
    }else if(gate.kind==='rectangle'||gate.kind==='ellipse') {
      const [a,b,c,d]=gate.bounds, x0=a??xmin-dx,x1=b??xmax+dx,y0=c??ymin-dy,y1=d??ymax+dy;
      shapes.push({type:gate.kind==='ellipse'?'circle':'rect',x0,x1,y0,y1,...common}); ax=x0;ay=y1;
    }else{const p=gate.vertices;shapes.push({type:'path',path:p.map((v,i)=>`${i?'L':'M'} ${v[0]},${v[1]}`).join(' ')+' Z',...common});ax=p[0][0];ay=p[0][1];}
    annotations.push({x:ax,y:ay,text:esc(gate.name),showarrow:false,xanchor:'left',yanchor:'bottom',font:{size:10,color:'#4200ac'},bgcolor:'#ffffffdd'});
  }
  return {shapes,annotations};
}
async function renderPlot(view) {
  const layout = {...baseLayout(),...gateShapes(view),dragmode:['pan','zoom'].includes(effectiveTool())?effectiveTool():false};
  if (!view.display_count) layout.annotations=[{xref:'paper',yref:'paper',x:.5,y:.5,text:'No finite events in this population',showarrow:false,font:{size:13,color:'#7d8e83'}}];
  let trace,background;
  if(isHistogram()){
    const h=view.histogram,percent=$('histogram-normalization').value==='percent';
    layout.yaxis.rangemode='tozero';layout.bargap=0;layout.xaxis.range=[h.edges[0],h.edges.at(-1)];
    trace={type:'bar',x:h.centers,width:h.widths,y:percent?h.percent:h.counts,customdata:h.counts,
      marker:{color:'rgba(66,0,172,.72)',line:{color:'#4200ac',width:.35}},
      hovertemplate:percent?'X: %{x:.4g}<br>%{y:.2f}% · %{customdata} events<extra></extra>':'X: %{x:.4g}<br>%{y:,} events<extra></extra>'};
    if(view.context){
      background={...trace,y:percent?view.context.histogram.percent:view.context.histogram.counts,
        customdata:view.context.histogram.counts,marker:{color:'rgba(145,140,157,.35)',line:{color:'#aaa4b5',width:.3}}};
      layout.barmode='overlay';
    }
  }else{
    trace={type:'scattergl',mode:'markers',x:view.x,y:view.y,customdata:view.event_indices,
      marker:{size:view.display_count>12000?2.5:3.5,opacity:.8,color:!view.context&&$('plot-type').value==='density'?density(view.x,view.y):'#4200ac',colorscale:[[0,'#d7ece5'],[.3,'#6fc0a9'],[.65,'#a88ad5'],[1,'#4200ac']],showscale:false},
      selected:{marker:{opacity:1}},unselected:{marker:{opacity:.3}},hovertemplate:'X: %{x:.4g}<br>Y: %{y:.4g}<br>Event index: %{customdata}<extra></extra>'};
    if(view.context)background={...trace,x:view.context.x,y:view.context.y,customdata:view.context.event_indices,
      marker:{size:2.5,opacity:.3,color:'#aaa4b5'}};
  }
  const traces=[trace];
  if(background){
    const name=view.context.population==='root'?'All events':view.context.population;
    background.name=`${name} · ${fmt(view.context.population_count)} events`;
    trace.name=`${state.population} · ${fmt(view.population_count)} events`;
    traces.unshift(background);layout.showlegend=true;layout.margin.t=55;
    layout.legend={orientation:'h',x:0,y:1.14,font:{size:10}};
  }
  const coordinates=rangeCoordinates();axisRanges.apply(layout,coordinates.keys);
  $('scatter').removeAllListeners?.('plotly_relayout');
  await Plotly.react('scatter',traces,layout,
    {responsive:true,displaylogo:false,displayModeBar:'hover',modeBarButtonsToRemove:['select2d','lasso2d','zoom2d','pan2d','toImage'],scrollZoom:true});
  bindAxisRanges($('scatter'),coordinates,true);
  gateDrawing.sync();
  $('display-note').textContent=isHistogram()?`${fmt(view.display_count)} finite / ${fmt(view.population_count)} population events · ${$('histogram-bins').value} bins · Full-event histogram${view.nonfinite_count?` · ${fmt(view.nonfinite_count)} nonfinite values omitted`:''}`:`${fmt(view.display_count)} displayed / ${fmt(view.population_count)} population events${view.nonfinite_count?` · ${fmt(view.nonfinite_count)} nonfinite pairs omitted`:''} · Gates use full data`;
  if(view.context)$('display-note').textContent+=` · Gray ancestor: ${fmt(view.context.population_count)} events${isHistogram()?($('histogram-normalization').value==='percent'?' · % denominator: finite ancestor events':''):` (${fmt(view.context.display_count)} displayed)`}`;
}
function renderPopulations(view) {
  $('populations').innerHTML=view.populations.map(p=>`<div class="population-row ${p.name===state.population?'active':''}"><button class="population-item" data-pop="${esc(p.name)}" style="padding-left:${8+Math.min(p.depth,6)*10}px"><span class="pop-name">${p.depth?'↳':'◉'} ${esc(p.label)}${p.sample_override?' <small class="sample-override-badge">Sample adjustment</small>':''}</span><span class="pop-value">${fmt(p.count)}<small>${pct(p.percent_parent)} parent</small></span></button>${p.name!=='root'?`${state.capabilities?.gate_editing?`<button class="edit-gate" data-edit-gate="${esc(p.name)}" aria-label="Edit ${esc(p.name)}">Edit</button>`:''}${state.capabilities?.gate_copy?`<button class="copy-gate" data-copy-gate="${esc(p.name)}" aria-label="Copy ${esc(p.name)}">Copy</button>`:''}<button class="delete-gate" data-gate="${esc(p.name)}" aria-label="Delete ${esc(p.name)} and its children">×</button>`:''}</div>`).join('');
  $('populations').querySelectorAll('[data-edit-gate]').forEach(el=>el.onclick=()=>openGateEdit(el.dataset.editGate));
  $('populations').querySelectorAll('[data-copy-gate]').forEach(el=>el.onclick=()=>openGateCopy(el.dataset.copyGate));
  $('populations').querySelectorAll('[data-pop]').forEach(el=>el.onclick=()=>run(async()=>{
    state.population=el.dataset.pop;
    const gate=state.gates.find(g=>g.name===state.population);
    if(gate&&gate.kind!=='boolean'){
      if(gate.kind==='range'){$('plot-type').value='histogram';setAxis('x',gate.x);}
      else {$('plot-type').value='density';setAxis('x',gate.x);setAxis('y',gate.y);}
      $('compensation').value=gate.compensation;
    }
    await updateView();
  }));
  $('populations').querySelectorAll('[data-gate]').forEach(el=>el.onclick=()=>{
    const name=el.dataset.gate;
    const deleted=new Set([name]);
    for(const gate of state.gates)if(deleted.has(gate.parent)||(gate.operands||[]).some(ref=>deleted.has(ref)))deleted.add(gate.name);
    const revision=state.gateHistory.revision;
    if(deleted.size>1){
      state.gateDeletion={name,revision};
      $('gate-delete-list').textContent=Array.from(deleted).join('\n');
      $('gate-delete-error').textContent='';$('gate-delete-dialog').showModal();
    }else run(()=>deleteSavedGate(name,revision));
  });
}
async function deleteSavedGate(name,revision){
  try{
    await json(`/api/gates/${encodeURIComponent(name)}?revision=${revision}`,undefined,'DELETE');
    $('gate-delete-dialog').close();state.dirty=true;await refresh();
  }catch(error){$('gate-delete-error').textContent=error.message;throw error;}
}
function updateGateHistoryControls() {
  $('gate-history').hidden=!state.capabilities?.gate_editing;
  for(const direction of ['undo','redo'])$('gate-'+direction).disabled=!!state.busy||!state.gateHistory?.[direction];
  $('boolean-create').hidden=!state.capabilities?.boolean_gates;
  $('boolean-create').disabled=!!state.busy||!state.selected||!state.gates.length;
  $('open-gate-template').hidden=!state.capabilities?.gate_templates;
  $('open-gate-template').disabled=!!state.busy||!current()||!state.gates.some(g=>g.kind!=='boolean')||!state.sampleGroups?.length;
  updateGateTemplateControls();
}

function updateGateTemplateControls(){
  $('apply-gate-template').disabled=!!state.busy||!state.templatePlan;
  $('gate-template-dialog').querySelectorAll('select,input').forEach(el=>el.disabled=!!state.busy);
}
function invalidateGateTemplate(){
  state.templatePlan=null;$('gate-template-review').innerHTML='';$('gate-template-error').textContent='';updateGateTemplateControls();
}
function openGateTemplate(){
  const source=current();if(!source||!state.sampleGroups?.length)return;
  state.templateEdit={revision:state.gateHistory.revision,group_revision:state.groupRevision,source_sample_id:source.id};
  $('gate-template-source').textContent=`Saved geometry from ${source.filename} · SHA-256 ${source.sha256.slice(0,16)}…`;
  $('gate-template-gate').innerHTML=state.gates.filter(g=>g.kind!=='boolean').map(g=>`<option value="${esc(g.name)}">${esc(g.name)}</option>`).join('');
  if(state.gates.some(g=>g.name===state.population&&g.kind!=='boolean'))$('gate-template-gate').value=state.population;
  $('gate-template-group').innerHTML=state.sampleGroups.map(g=>`<option value="${esc(g.name)}">${esc(g.name)} · ${g.source_hashes.length} sources</option>`).join('');
  $('gate-template-policy').value='preserve';$('gate-template-children').checked=true;
  invalidateGateTemplate();$('gate-template-dialog').showModal();
}
function gateTemplateSpec(){return {...state.templateEdit,gate_name:$('gate-template-gate').value,
  group_name:$('gate-template-group').value,policy:$('gate-template-policy').value,include_children:$('gate-template-children').checked};}
async function reviewGateTemplate(){
  const spec=gateTemplateSpec();invalidateGateTemplate();updateGateTemplateControls();
  try{
    const plan=await json('/api/gate-template/preview',spec);if(!$('gate-template-dialog').open)return;
    state.templatePlan={spec,review_sha256:plan.review_sha256};
    const n=plan.targets.reduce((sum,r)=>sum+r.written.length,0);
    $('gate-template-review').innerHTML=`<p>${plan.definitions.length} geometric definitions · ${plan.targets.length} target sources · ${n} definitions to write. ${plan.source_in_group_kept?'The source is also in the group and stays unchanged.':''}</p><p>Root-population event counts below use full events. Child and Boolean dependents are recalculated within each target’s existing parent.</p><table><thead><tr><th>Target</th><th>Before → After</th><th>Write / Keep / Same</th></tr></thead><tbody>${plan.targets.map(r=>`<tr><td>${esc(r.filename)}<small class="table-parent">SHA-256 ${esc(r.sha256.slice(0,16))}…</small></td><td>${fmt(r.before_count)} → ${fmt(r.after_count)}</td><td>${r.written.length} / ${r.preserved.length} / ${r.unchanged.length}</td></tr>`).join('')}</tbody></table>`;
  }catch(error){$('gate-template-error').textContent=error.message;throw error;}
}
async function applyGateTemplate(){
  const reviewed=state.templatePlan;if(!reviewed)throw new Error('Review the current application first.');
  updateGateTemplateControls();
  try{
    const result=await json('/api/gate-template/apply',{...reviewed.spec,review_sha256:reviewed.review_sha256});
    $('gate-template-dialog').close();state.dirty=true;await refresh();
    notice(`Saved gate geometry applied to ${result.targets.length} sources in “${result.group_name}”. Shared defaults and the source are retained. Undo reverses the whole application.`);
  }catch(error){$('gate-template-error').textContent=error.message;throw error;}
}
function openGateEdit(name) {
  const gate=state.gates.find(g=>g.name===name);if(!gate||state.busy)return;
  if(gate.kind==='boolean'){openBoolean(name);return;}
  resetGatePlot();
  state.gateEdit={name,revision:state.gateHistory.revision,sampleId:state.selected};
  $('edit-gate-scope-control').hidden=!state.capabilities?.gate_overrides;
  $('edit-gate-scope').value=sampleGateOverride(name)?'sample':'shared';
  loadGateEditScope();$('gate-edit-dialog').showModal();
}
function loadGateEditScope() {
  resetGatePlot();
  const edit=state.gateEdit,base=state.gates.find(g=>g.name===edit.name),only=$('edit-gate-scope').value==='sample';
  const gate=only?sampleGate(base,edit.sampleId):base,name=gate.name,source=state.samples.find(s=>s.id===edit.sampleId);
  $('edit-gate-name').value=name;
  $('edit-gate-name').readOnly=only;
  $('reset-gate-override').hidden=!only||!sampleGateOverride(name,edit.sampleId);
  $('edit-gate-context').textContent=`${only?`This sample only · ${source.filename} · SHA-256 ${source.sha256.slice(0,16)}…`:'Shared default'} · Parent: ${gate.parent==='root'?'All events':gate.parent} · ${gate.kind} · ${compensationLabel(gate.compensation)}. ${only?'Only this source and its dependent populations are adjusted.':'Compatible samples and descendants use the default; existing sample adjustments are preserved.'}`;
  $('edit-gate-axes').textContent=[gate.x,gate.y].filter(Boolean).map((axis,i)=>`${i?'Y':'X'}: ${axis.channel} · ${axis.transform.kind} (T=${axis.transform.t}, M=${axis.transform.m}, W=${axis.transform.w}, A=${axis.transform.a})`).join('\n');
  $('edit-gate-bounds').hidden=gate.kind==='polygon';
  $('edit-gate-polygon').hidden=gate.kind!=='polygon';
  ['xmin','xmax','ymin','ymax'].forEach((key,i)=>{
    $('edit-'+key).value=gate.bounds?.[i]??'';
    $('edit-'+key).closest('label').hidden=gate.kind==='range'&&i>1;
  });
  $('edit-vertices').value=(gate.vertices||[]).map(p=>p.join(', ')).join('\n');
  $('edit-gate-error').textContent='';
}
function gateEditGeometry() {
  const gate=state.gates.find(g=>g.name===state.gateEdit.name);
  if(gate.kind==='polygon')return {kind:gate.kind,vertices:$('edit-vertices').value.trim().split(/\n/).map(line=>{
    const pair=line.trim().split(/[,\s]+/).map(Number);
    if(pair.length!==2||!pair.every(Number.isFinite))throw new Error('Enter one finite X, Y vertex pair per line.');
    return pair;
  })};
  return {kind:gate.kind,bounds:['xmin','xmax','ymin','ymax'].map((key,i)=>{
    if(gate.kind==='range'&&i>1)return null;
    const input=$('edit-'+key),value=input.value;
    if(input.validity.badInput)throw new Error('Gate boundaries must be finite numbers.');
    if(value==='')return null;
    if(!Number.isFinite(Number(value)))throw new Error('Gate boundaries must be finite numbers.');
    return Number(value);
  })};
}
function writeGateEditGeometry(geometry) {
  if(geometry.kind==='polygon')$('edit-vertices').value=geometry.vertices.map(p=>p.join(', ')).join('\n');
  else ['xmin','xmax','ymin','ymax'].forEach((key,i)=>$('edit-'+key).value=geometry.bounds[i]??'');
  $('edit-gate-error').textContent='';
}
function resetGatePlot() {
  gatePlotEditor?.clear();
  if($('gate-edit-plot').layout)Plotly.purge('gate-edit-plot');
  $('gate-edit-plot-panel').hidden=true;$('gate-edit-dialog').classList.remove('with-plot');
}
function syncGatePlotFields() {
  if($('gate-edit-plot-panel').hidden)return;
  try{gatePlotEditor.set(gateEditGeometry());$('edit-gate-error').textContent='';}
  catch(error){gatePlotEditor.clear();$('edit-gate-error').textContent=error.message;}
}
async function showGatePlot() {
  try {
    const gate=state.gates.find(g=>g.name===state.gateEdit.name),geometry=gateEditGeometry();
    if(!AurekaGateEditing.valid(geometry))throw new Error('Plot editing needs finite, ordered bounds or a non-collinear polygon. Use the numeric editor for unbounded gates.');
    const range=AurekaGateEditing.isRange(geometry);
    const spec={sample_id:state.gateEdit.sampleId,population:gate.parent,x:gate.x,y:range?null:gate.y,
      compensation:gate.compensation,max_points:25000,...(range?{plot_type:'histogram',histogram_bins:128}:{})};
    const view=await json('/api/view',spec),graph=$('gate-edit-plot');
    const label=axis=>`${axis.channel} · ${axis.transform.kind==='linear'?'linear':axis.transform.kind+' transformed'}`;
    const axis=title=>({title:{text:title},gridcolor:'#f0edf5',zerolinecolor:'#ded6eb',automargin:true});
    const layout={font:{family:'-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif',size:11,color:'#77718b'},
      margin:{l:68,r:20,t:30,b:60},paper_bgcolor:'#fff',plot_bgcolor:'#fff',showlegend:false,dragmode:'pan',
      xaxis:axis(label(gate.x)),yaxis:axis(range?'Event count':label(gate.y))};
    const trace=range?{type:'bar',x:view.histogram.edges.slice(0,-1).map((v,i)=>(v+view.histogram.edges[i+1])/2),
      y:view.histogram.counts,marker:{color:'#6fc0a9'}}:
      {type:'scattergl',mode:'markers',x:view.x,y:view.y,marker:{color:'#4200ac',size:3,opacity:.45},hoverinfo:'skip'};
    // Include the original gate even when no parent events lie inside it.
    const points=AurekaGateEditing.vertices(geometry);
    for(const [i,key] of ['xaxis','yaxis'].entries()){
      let min=Infinity,max=-Infinity;
      for(const value of [...(i?trace.y:trace.x),...(!range||!i?points.map(p=>p[i]):[])])if(Number.isFinite(value)){min=Math.min(min,value);max=Math.max(max,value);}
      const pad=(max-min||1)*.08;layout[key].range=[min-pad,max+pad];
    }
    $('gate-edit-plot-panel').hidden=false;$('gate-edit-dialog').classList.add('with-plot');
    await Plotly.react(graph,[trace],layout,{responsive:true,displaylogo:false,scrollZoom:false,modeBarButtonsToRemove:['select2d','lasso2d','toImage']});
    graph.removeAllListeners('plotly_relayout');graph.on('plotly_relayout',()=>gatePlotEditor.sync());
    gatePlotEditor.set(gateEditGeometry());
    const display=range?`${fmt(view.histogram.finite_count)} finite events · 128 bins`:`${fmt(view.display_count)} displayed / ${fmt(view.population_count)} parent events`;
    $('gate-edit-plot-note').textContent=`Parent: ${gate.parent==='root'?'All events':gate.parent} · ${display}. Save to recalculate; Cancel discards the draft.`;
    $('edit-gate-error').textContent='';
  }catch(error){$('edit-gate-error').textContent=error.message;throw error;}
}
async function saveGateEdit() {
  const edit={revision:state.gateEdit.revision,name:$('edit-gate-name').value.trim(),scope:$('edit-gate-scope').value};
  try {
    const {kind,...geometry}=gateEditGeometry();Object.assign(edit,geometry);
    const result=await json(`/api/gates/${encodeURIComponent(state.gateEdit.name)}?sample_id=${encodeURIComponent(state.gateEdit.sampleId)}`,edit,'PUT');
    if(state.population===state.gateEdit.name)state.population=result.name;
    const comparisonOption=Array.from($('compare-population').options).find(option=>option.value===state.gateEdit.name);
    if(comparisonOption){comparisonOption.value=result.name;comparisonOption.textContent=result.name;}
    $('gate-edit-dialog').close();state.dirty=true;await refresh();
    notice(`“${result.name}” updated · ${fmt(result.count)} events in this sample. ${result.scope==='sample'?'Geometry saved for this FCS source only.':'Shared default saved; sample adjustments are preserved.'} Dependent populations are recalculated. Undo is available in Saved populations.`);
  }catch(error){$('edit-gate-error').textContent=error.message;throw error;}
}
async function navigateGateHistory(direction) {
  await json('/api/gate-history/'+direction,{revision:state.gateHistory.revision});
  state.dirty=true;await refresh();
  notice(`Gate change ${direction==='undo'?'undone':'redone'}. Counts and exports use the restored strategy.`);
}

function openGateCopy(name) {
  const gate=state.gates.find(g=>g.name===name);if(!gate||state.busy)return;
  const selected=new Set([name]);for(const g of state.gates)if(selected.has(g.parent))selected.add(g.name);
  let n=1,candidate;
  do{const suffix=n===1?' copy':` copy ${n}`;candidate=name.slice(0,80-suffix.length)+suffix;n++;}while(state.gates.some(g=>g.name===candidate));
  state.gateCopy={name,revision:state.gateHistory.revision,count:selected.size};
  $('copy-name').value=candidate;
  $('copy-parent').innerHTML='<option value="root">All events</option>'+state.gates.map(g=>`<option value="${esc(g.name)}">${esc(g.name)}</option>`).join('');
  $('copy-parent').value=gate.parent;
  $('copy-children').checked=true;
  $('copy-context').textContent=`Copy “${name}” · ${selected.size} population${selected.size===1?'':'s'} including children. Saved coordinates, transforms and compensation are retained.`;
  $('copy-error').textContent='';$('copy-gate-dialog').showModal();
}
async function saveGateCopy() {
  try {
    const result=await json(`/api/gates/${encodeURIComponent(state.gateCopy.name)}/copy?sample_id=${encodeURIComponent(state.selected)}`,
      {revision:state.gateCopy.revision,name:$('copy-name').value.trim(),parent:$('copy-parent').value,include_children:$('copy-children').checked});
    state.population=result.name;$('copy-gate-dialog').close();state.dirty=true;await refresh();
    notice(`Copied ${result.copied.length} population${result.copied.length===1?'':'s'} · “${result.name}” has ${fmt(result.count)} events in this sample. Undo gate restores the whole copy operation.`);
  }catch(error){$('copy-error').textContent=error.message;throw error;}
}

function booleanOperands(selected=[]) {
  const limit=state.booleanEdit.name?state.gates.findIndex(g=>g.name===state.booleanEdit.name):state.gates.length;
  const candidates=state.gates.slice(0,limit).filter(g=>g.parent===$('boolean-parent').value);
  $('boolean-operands').innerHTML=candidates.map(g=>`<label class="boolean-operand"><input type="checkbox" value="${esc(g.name)}" ${selected.includes(g.name)?'checked':''}><span>${esc(g.name)}${g.kind==='boolean'?' · '+g.operation.toUpperCase():''}</span></label>`).join('')||'<p>No saved populations under this parent. Draw sibling gates first.</p>';
}
function openBoolean(name=null) {
  if(state.busy)return;
  const gate=state.gates.find(g=>g.name===name);
  state.booleanEdit={name,revision:state.gateHistory.revision};
  $('boolean-title').textContent=gate?'Edit Boolean population':'Combine saved populations';
  $('boolean-name').value=gate?.name||'';
  $('boolean-parent').innerHTML='<option value="root">All events</option>'+state.gates.map(g=>`<option value="${esc(g.name)}">${esc(g.name)}</option>`).join('');
  $('boolean-parent').value=gate?.parent||state.population;
  $('boolean-parent').disabled=!!gate;
  $('boolean-operation').value=gate?.operation||'and';
  $('boolean-error').textContent='';booleanOperands(gate?.operands||[]);
  $('boolean-dialog').showModal();
}
async function saveBoolean() {
  try {
    const operands=Array.from($('boolean-operands').querySelectorAll('input:checked')).map(input=>input.value);
    const operation=$('boolean-operation').value;
    if(operation==='not'?operands.length!==1:operands.length<2)throw new Error('Choose one population for NOT, or at least two for AND/OR.');
    const definition={name:$('boolean-name').value.trim(),operation,operands};
    const name=state.booleanEdit.name;
    const result=await json(name?`/api/gates/${encodeURIComponent(name)}?sample_id=${encodeURIComponent(state.selected)}`:`/api/gates?sample_id=${encodeURIComponent(state.selected)}`,
      name?{...definition,revision:state.booleanEdit.revision}:{...definition,kind:'boolean',parent:$('boolean-parent').value},name?'PUT':'POST');
    if(name){const option=Array.from($('compare-population').options).find(o=>o.value===name);if(option){option.value=result.name;option.textContent=result.name;}}
    state.population=result.name;$('boolean-dialog').close();state.dirty=true;await refresh();
    notice(`“${result.name}” saved · ${fmt(result.count)} full-event members in this sample. Each source gate retains its own transforms and compensation. Undo is available.`);
  }catch(error){$('boolean-error').textContent=error.message;throw error;}
}
async function updateView() {
  if(!current())return;
  updatePlotControls();
  resetSelection();
  if(state.tab==='compare'){await updateComparison();return;}
  const revision=++state.revision;
  $('scatter').style.opacity='.35';
  try {
    const view=await json('/api/view',viewSpec()); if(revision!==state.revision)return;
    state.view=view;
    $('total-events').textContent=fmt(view.total_count);$('population-count').textContent=fmt(view.population_count);
    $('population-label').textContent=state.population==='root'?'Current population':state.population;
    $('population-percent').textContent=`${pct(view.population_count/view.total_count*100)} of all events`;
    $('median-x').textContent=fmt(view.median_x);$('median-y').textContent=fmt(isHistogram()?view.histogram.finite_count:view.median_y);
    $('median-x-label').textContent=labelAxis('x');$('median-y-label').textContent=isHistogram()?'Events included in the histogram':labelAxis('y');
    $('population-chip').textContent=state.population==='root'?'All events':state.population;
    $('plot-action-title').textContent=view.context?'Backgate population':'Draw your gates';
    $('parent-name').textContent=$('population-chip').textContent;
    $('plot-subtitle').textContent=`${compensationLabel($('compensation').value)} · ${drawingHint()}`;
    renderPopulations(view);await renderPlot(view);
  } catch(error){
    state.view=null;
    ['total-events','population-count','population-percent','median-x','median-y'].forEach(id=>$(id).textContent='—');
    const depths={root:0}, populations=[{name:'root',label:'All events',depth:0,count:current().events,percent_parent:100}];
    for(const gate of state.gates){depths[gate.name]=(depths[gate.parent]||0)+1;populations.push({name:gate.name,label:gate.name,depth:depths[gate.name],count:null,percent_parent:null});}
    renderPopulations({populations});$('display-note').textContent='Analysis unavailable for the selected settings.';
    await Plotly.react('scatter',[],{...baseLayout(),annotations:[{xref:'paper',yref:'paper',x:.5,y:.5,text:'Analysis unavailable — see the message above',showarrow:false}]},{responsive:true,displaylogo:false});
    throw error;
  } finally{$('scatter').style.opacity='1';}
}
function selectedSampleGroup(){return (state.sampleGroups||[]).find(g=>g.name===$('sample-group').value);}
function checkedSourceHashes(){return state.samples.filter(s=>state.compareIds.has(s.id)).map(s=>s.sha256);}
function groupMatchesChecked(group){const hashes=checkedSourceHashes();return hashes.length===group.source_hashes.length&&hashes.every(h=>group.source_hashes.includes(h));}
function renderSampleGroups() {
  const previous=$('sample-group').value,groups=state.sampleGroups||[],hashes=new Set(state.samples.map(s=>s.sha256));
  $('sample-groups').hidden=!state.capabilities?.sample_groups;
  $('sample-group').innerHTML='<option value="">Custom checked selection</option>'+groups.map(g=>`<option value="${esc(g.name)}">${esc(g.name)} · ${g.source_hashes.length} sources</option>`).join('');
  $('sample-group').value=groups.some(g=>g.name===previous)?previous:'';
  const group=selectedSampleGroup(),missing=group?.source_hashes.filter(h=>!hashes.has(h)).length||0;
  $('apply-sample-group').disabled=!!state.busy||!group||!group.source_hashes.length||!!missing;
  for(const id of ['replace-sample-group','delete-sample-group'])$(id).disabled=!!state.busy||!group;
  $('sample-group-note').textContent=group?`${group.source_hashes.length-missing} loaded / ${group.source_hashes.length} saved sources${missing?` · ${missing} missing; upload the exact FCS sources before applying.`:groupMatchesChecked(group)?' · Checked selection matches.':' · Checked selection differs; Apply restores the saved members.'} Shared gates stay unchanged.`:'Save checked samples as reusable, source-bound groups. Samples may belong to multiple groups; all groups use the shared strategy with saved per-sample adjustments.';
}
function openSampleGroup(replace=false) {
  const group=selectedSampleGroup();if(replace&&!group)return;
  state.groupEdit={revision:state.groupRevision,replace:replace?group.name:null};
  $('sample-group-name').value=replace?group.name:'';
  $('sample-group-name').readOnly=replace;
  $('sample-group-summary').textContent=`${checkedSourceHashes().length} checked FCS sources will ${replace?'replace this group’s members':'form a new group'}. Samples and gates are unchanged. Save your project to keep groups.`;
  $('sample-group-error').textContent='';$('sample-group-dialog').showModal();
}
async function saveSampleGroups(groups,selection='') {
  const result=await json('/api/sample-groups',{revision:state.groupEdit?.revision??state.groupRevision,groups},'PUT');
  state.sampleGroups=result.groups;state.groupRevision=result.revision;state.dirty=true;
  renderSampleGroups();$('sample-group').value=selection;renderSampleGroups();
}
async function saveSampleGroup() {
  try{
    const name=$('sample-group-name').value.trim(),replace=state.groupEdit.replace;
    const group={name,source_hashes:checkedSourceHashes()};
    const groups=replace?state.sampleGroups.map(g=>g.name===replace?group:g):[...state.sampleGroups,group];
    await saveSampleGroups(groups,name);$('sample-group-dialog').close();state.groupEdit=null;
    notice(`Sample group “${name}” saved. Gates and full-event calculations are unchanged.`);
  }catch(error){$('sample-group-error').textContent=error.message;throw error;}
}
async function applySampleGroup() {
  const group=selectedSampleGroup(),samples=state.samples.filter(s=>group?.source_hashes.includes(s.sha256));
  if(!group?.source_hashes.length||samples.length!==group.source_hashes.length)throw new Error('Upload every saved group source before applying it.');
  state.compareIds=new Set(samples.map(s=>s.id));await updateComparison();
}
function renderCompareChecks() {
  renderSampleGroups();
  $('comparison-select').innerHTML=state.samples.map((s,i)=>`<label title="${esc(s.filename)}"><input type="checkbox" data-compare="${s.id}" ${state.compareIds.has(s.id)?'checked':''}><span style="color:${colors[i%colors.length]}">●</span> ${esc(s.filename)}</label>`).join('');
  $('comparison-select').querySelectorAll('input').forEach(el=>el.onchange=()=>run(async()=>{
    if(el.checked)state.compareIds.add(el.dataset.compare);else state.compareIds.delete(el.dataset.compare);
    await updateComparison();
  }));
}
function renderStats(rows) {
  const adjustment=row=>{const names=JSON.parse(row.sample_gate_overrides||'[]');return names.length?`<small class="table-parent sample-override-badge">Adjusted: ${names.map(esc).join(', ')}</small>`:'';};
  $('stats-body').innerHTML=rows.map(row=>row.error?`<tr class="error-row"><td>${esc(row.sample)}</td><td colspan="6">${esc(row.error)}</td></tr>`:`<tr><td>${esc(row.sample)}${adjustment(row)}</td><td title="${esc(row.path||row.population)}">${esc(row.population==='root'?'All events':row.population)}${row.parent?`<small class="table-parent">Parent: ${esc(row.parent==='root'?'All events':row.parent)}</small>`:''}</td><td>${fmt(row.count)}</td><td>${pct(row.percent_total)}</td><td>${pct(row.percent_parent)}</td><td>${fmt(row.median_x)}</td><td>${fmt(row.median_y)}</td></tr>`).join('');
  $('stats-caption').textContent=`${rows.length} rows · all gated events · medians use the selected channel transforms`;
}
async function updateComparison() {
  renderCompareChecks();
  const spec=comparisonSpec();
  if(!spec.sample_ids.length){$('stats-body').innerHTML='<tr><td colspan="7">Select at least one sample.</td></tr>';const coordinates=rangeCoordinates(),layout=baseLayout();layout.xaxis.title.text=coordinates.labels.x;layout.yaxis.title.text=coordinates.labels.y;axisRanges.apply(layout,coordinates.keys);$('histogram').removeAllListeners?.('plotly_relayout');await Plotly.react('histogram',[],layout,{responsive:true,displaylogo:false});bindAxisRanges($('histogram'),coordinates);return;}
  const data=await json('/api/compare',spec);
  const all=state.capabilities?.population_table&&$('table-scope').value==='all';
  renderStats(all?(await json('/api/population-table',spec)).rows:data.rows);
  const normalization=state.capabilities?.histogram_overlays?$('overlay-normalization').value:'percent';
  const labels=AurekaHistogramLabels.comparison(data.plot_record);
  const help={percent:'Area normalization: each nonempty sample sums to 100% of its finite population events.',counts:'Event counts: shows yield per bin; acquisition size and recovery can differ between samples.',modal:'Modal normalization: each nonempty sample peaks at 100%; area and population yield are not preserved.'};
  const titles={percent:'Population events per bin (%)',counts:'Event count',modal:'Peak-normalized bin height (%)'};
  $('overlay-help').textContent=help[normalization]+(labels.note?' '+labels.note:'');
  $('comparison-note').textContent=`${spec.histogram_bins||100} shared bins · ${spec.population==='root'?'All events':spec.population} · full-event distributions`;
  const traces=data.histograms.map(h=>{
    const color=colors[state.samples.findIndex(s=>s.id===h.sample_id)%colors.length];
    const parameter=labels.parameters.find(p=>p.sample_id===h.sample_id);
    return {type:'scatter',mode:'lines',x:h.x,y:h[normalization],name:AurekaHistogramLabels.plotlyText(h.sample+(labels.mixed_stains?' · '+parameter.label:'')+(h.finite_count===undefined?'':` · ${fmt(h.finite_count)} finite`)),
      line:{width:2,color,shape:'hvh'},fill:$('overlay-style').value==='filled'?'tozeroy':'none',fillcolor:color+'15',
      hovertemplate:normalization==='counts'?'%{x:.4g}<br>%{y:,} events<extra>%{fullData.name}</extra>':`%{x:.4g}<br>%{y:.2f}%${normalization==='modal'?' of peak':' of finite population events'}<extra>%{fullData.name}</extra>`};
  });
  const layout=baseLayout();layout.yaxis.title.text=titles[normalization];layout.yaxis.rangemode='tozero';layout.margin.t=70;
  layout.showlegend=true;layout.legend={orientation:'h',x:0,y:1.2,font:{size:10}};
  layout.xaxis.title.text=AurekaHistogramLabels.plotlyText(labels.axis_title);
  if(!traces.length)layout.annotations=[{xref:'paper',yref:'paper',x:.5,y:.5,text:'No compatible finite events to compare',showarrow:false}];
  const coordinates=rangeCoordinates();coordinates.labels.x=labels.axis_title;axisRanges.apply(layout,coordinates.keys);
  $('histogram').removeAllListeners?.('plotly_relayout');
  await Plotly.react('histogram',traces,layout,{responsive:true,displaylogo:false,scrollZoom:true});
  bindAxisRanges($('histogram'),coordinates);state.comparison=data;
}
async function switchTab(tab) {
  state.tab=tab;
  document.querySelectorAll('[data-tab]').forEach(x=>x.classList.toggle('active',x.dataset.tab===tab));
  $('page-title').textContent=tab==='compare'?'Compare samples':'Explore & gate';
  $('explore-view').hidden=tab!=='explore';$('compare-view').hidden=tab!=='compare';
  if(current())await updateView();
}
async function upload(files) {
  if(!files.length)return;
  const form=new FormData();for(const file of files)form.append('files',file);
  const data=await json('/api/upload',form);state.dirty=true;
  if(data.samples.length){
    state.selected=data.samples[0].id;state.population='root';state.tab='explore';
    $('x-scale').value='linear';$('y-scale').value='linear';$('compensation').value='raw';
    document.querySelectorAll('[data-tab]').forEach(el=>el.classList.toggle('active',el.dataset.tab==='explore'));
    $('page-title').textContent='Explore & gate';$('explore-view').hidden=false;$('compare-view').hidden=true;
  }
  await refresh({preserveChannels:false});
  const skipped = data.skipped?.length || 0;
  const summary = `${data.samples.length} FCS file(s) ready.${skipped ? ` ${skipped} non-FCS archive item(s) skipped.` : ''}`;
  notice(data.errors.length ? data.errors.map(x=>`${x.filename}: ${AurekaIntake.readableError(x.error)}`).join('\n') + '\n' + summary
    : summary + ' Choose your X and Y channels, draw a rectangle or polygon on the plot, then save your gate.', !!data.errors.length);
}
function nextGateName(){let n=1;while(state.gates.some(g=>g.name===`Gate ${n}`))n++;return `Gate ${n}`;}
async function demo() {
  await json('/api/demo',{});await refresh();
  notice('Three synthetic demo samples loaded. These simulated signals are for trying plots and gates; they are not experimental measurements. Use Expression-A and Binding-A to explore the simulated fluorescence channels.');
}
function updateDrawingControls() {
  if(!$('drawing-controls'))return;
  $('drawing-controls').hidden=!drawingInfo;
  $('quick-gate-editor').hidden=!drawingInfo?.ready;
  $('finish-polygon').hidden=drawingInfo?.kind!=='polygon'||drawingInfo?.ready;
  $('finish-polygon').disabled=state.busy>0||(drawingInfo?.vertices||0)<3;
  $('undo-vertex').hidden=drawingInfo?.kind!=='polygon';
  $('quick-save-gate').disabled=state.busy>0||!drawingInfo?.ready;
  if(drawingInfo)$('drawing-progress').textContent=drawingInfo.ready?'Gate ready · name and save below':state.tool==='freehand'?'Drawing freehand · release to finish':`${drawingInfo.vertices} corners · click more, or Finish polygon`;
}
function acceptDrawing(geometry) {
  state.selection=geometry;
  const polygon=geometry.kind==='polygon',range=geometry.kind==='range',ellipse=geometry.kind==='ellipse';
  document.querySelector('.bounds-grid').hidden=polygon;
  if(!polygon)['x-min','x-max','y-min','y-max'].forEach((id,i)=>$(id).value=geometry.bounds[i]??'');
  $('selection-note').textContent=polygon?`Polygon ready with ${geometry.vertices.length} vertices.`:range?'X range ready. Save to count every event in the range; the Y axis does not define membership.':ellipse?'Ellipse ready. Bounds and membership use the current axis scales.':'Rectangle ready. Save to count every event in the population.';
  $('selection-ready').hidden=false;
  $('selection-kind').textContent=polygon?'Polygon ready':range?'Range ready':ellipse?'Ellipse ready':'Rectangle ready';
  if(!$('gate-name').value.trim())$('gate-name').value=nextGateName();
  $('quick-gate-name').value=$('gate-name').value;
  $('quick-parent').textContent='Parent: '+(state.population==='root'?'All events':state.population);
  $('gate-save-status').hidden=true;
}
async function saveGate() {
  if(!state.view)throw new Error('Load a compatible sample and plot before saving a gate.');
  if(backgateContext())throw new Error('Turn backgating Off to draw or save a new gate.');
  const v=viewSpec();let geometry=state.selection;
  if(!geometry||['rectangle','range','ellipse'].includes(geometry.kind)) {
    const bounds=['x-min','x-max','y-min','y-max'].map((id,i)=>{
      if(isHistogram()&&i>1)return null;
      if($(id).value==='')return null;
      const value=Number($(id).value);if(!Number.isFinite(value))throw new Error('Gate boundaries must be finite numbers.');return value;
    });
    if(bounds.every(v=>v===null))throw new Error('Draw a gate or enter at least one boundary. Blank boundaries are unbounded.');
    geometry={kind:isHistogram()?'range':state.tool==='ellipse'||geometry?.kind==='ellipse'?'ellipse':'rectangle',bounds};
  }
  const gate={name:$('gate-name').value.trim()||nextGateName(),parent:state.population,x:v.x,y:v.y,compensation:v.compensation,...geometry};
  const result=await json(`/api/gates?sample_id=${encodeURIComponent(state.selected)}`,gate);
  state.dirty=true;state.population=result.name;$('gate-name').value='';$('quick-gate-name').value='';await refresh();
  notice(`“${result.name}” saved and selected · ${fmt(result.count)} events. Download this population's analysis, draw a child gate, or select All events to begin another gate.`);
  $('gate-save-status').hidden=false;$('gate-save-status').textContent=`✓ ${result.name} saved · ${fmt(result.count)} events`;
}
function plotExportFieldIds(){return ['plot-export-format','plot-export-width','plot-export-height','plot-export-scale','plot-export-font','plot-export-heading','plot-export-note','plot-annotation-enabled','plot-annotation-text','plot-annotation-x','plot-annotation-y','plot-arrow-enabled','plot-arrow-x','plot-arrow-y'];}
function plotExportSettings(){return AurekaPlotExport.settings({schema_version:4,format:$('plot-export-format').value,
  width:Number($('plot-export-width').value),height:Number($('plot-export-height').value),scale:Number($('plot-export-scale').value),
  font_size:Number($('plot-export-font').value),title:$('plot-export-heading').value,note:$('plot-export-note').value,
  ...annotationListUI.read()});}
function fillPlotExportSettings(s){
  annotationListUI.fill(s);$('plot-annotation-details').open=AurekaPlotExport.annotations(s).some(n=>n.annotation_enabled);
  for(const [id,key] of [['format','format'],['width','width'],['height','height'],['scale','scale'],['font','font_size'],['heading','title'],['note','note']])$('plot-export-'+id).value=s[key];
}

function updatePlotExportControls(){
  if(!$('plot-export-dialog').open)return;
  annotationListUI.controls();
  for(const id of plotExportFieldIds())$(id).disabled=!!state.busy;
  try{const s=plotExportSettings();$('plot-export-scale').disabled=!!state.busy||s.format==='svg';
    $('plot-export-summary').textContent=s.format==='svg'?`${s.width} × ${s.height} SVG · displayed points exported as vector marks`:
      `${s.width*s.scale} × ${s.height*s.scale} PNG pixels · ${s.scale}× scale`;
    $('download-plot-package').disabled=!!state.busy;updateAnnotationPreview(s);
  }catch(error){$('plot-export-error').textContent=error.message;$('download-plot-package').disabled=true;annotationPosition?.update();$('annotation-preview-arrow').setAttribute('hidden','');$('annotation-preview-others').replaceChildren();}
}
function updateArrowPreview(){
  const overlay=$('annotation-preview-arrow'),others=$('annotation-preview-others'),graph=$('annotation-preview-chart'),box=graph._fullLayout?._size;
  overlay.setAttribute('hidden','');others.replaceChildren();$('annotation-preview-arrow-lines').replaceChildren();
  if(!box||!$('plot-export-dialog').open)return;
  try{
    const s=plotExportSettings(),notes=AurekaPlotExport.annotations(s),selected=annotationListUI.index();
    notes.forEach((n,i)=>{
      if(n.annotation_enabled&&i!==selected){
        const text=document.createElement('div'),a=AurekaAnnotationPosition.anchors(n.annotation_x,n.annotation_y);
        text.className='annotation-preview-other';text.textContent=n.annotation_text;text.style.fontSize=s.font_size+'px';
        text.style.left=(box.l+n.annotation_x*box.w)+'px';text.style.top=(box.t+(1-n.annotation_y)*box.h)+'px';
        text.style.transform=`translate(${a.xanchor==='left'?0:a.xanchor==='right'?-100:-50}%,${a.yanchor==='top'?0:-100}%)`;others.append(text);
      }
      const a=AurekaPlotExport.arrow(n,box.w,box.h);if(!a)return;
      const x=box.l+a.x*box.w,y=box.t+(1-a.y)*box.h,line=document.createElementNS('http://www.w3.org/2000/svg','line');
      line.id=i===selected?'annotation-preview-arrow-line':`annotation-preview-arrow-other-${i}`;
      for(const [key,value] of Object.entries({x1:x+a.ax,y1:y+a.ay,x2:x,y2:y,stroke:'#4200ac','stroke-width':1.5,'marker-end':'url(#aureka-preview-arrowhead)'}))line.setAttribute(key,String(value));
      $('annotation-preview-arrow-lines').append(line);
    });
    overlay.setAttribute('viewBox',`0 0 ${graph.clientWidth} ${graph.clientHeight}`);if($('annotation-preview-arrow-lines').childElementCount)overlay.removeAttribute('hidden');
  }catch(_){/* Invalid drafts remain blocked by the export controls. */}
}
function updateAnnotationPreview(s){
  updateArrowPreview();
  $('annotation-preview-stage').hidden=!AurekaPlotExport.annotations(s).some(n=>n.annotation_enabled);
  $('annotation-preview-label').style.fontSize=s.font_size+'px';
  if(!AurekaPlotExport.annotations(s).some(n=>n.annotation_enabled)||!$('plot-annotation-details').open)return;
  if(state.annotationPreviewContext===state.plotExport){annotationPosition?.update();return;}
  renderAnnotationPreview();
}
async function renderAnnotationPreview(){
  if(state.annotationPreviewBusy||!state.plotExport||!$('plot-export-dialog').open)return;
  const context=state.plotExport,graph=$('annotation-preview-chart');state.annotationPreviewBusy=true;
  try{
    const layout=AurekaPlotExport.copy(context.graph.layout);
    delete layout.width;layout.height=360;layout.autosize=true;
    layout.margin={l:60,r:20,t:45,b:55};layout.title={text:'Annotation position preview',font:{size:12}};
    await Plotly.react(graph,AurekaPlotExport.copy(context.graph.data),layout,{staticPlot:true,displayModeBar:false,responsive:true});
    if(!graph.dataset.annotationBound){graph.on('plotly_afterplot',()=>{annotationPosition?.update();updateArrowPreview();});graph.dataset.annotationBound='true';}
    if(context===state.plotExport)state.annotationPreviewContext=context;
  }catch(error){$('plot-export-error').textContent='Position preview unavailable. You can still enter X/Y coordinates.';}
  finally{state.annotationPreviewBusy=false;annotationPosition?.update();updateArrowPreview();
    if(context!==state.plotExport&&$('plot-export-dialog').open)renderAnnotationPreview();}
}
function openPlotExport(mode){
  if(state.busy)return;
  try{
    const graph=$(mode==='overlay'?'histogram':'scatter'),view=state.view,comparison=state.comparison;
    const record=mode==='overlay'?comparison?.plot_record:view?.plot_record;
    if(!graph.data?.length||!record)throw Error('Load compatible data and draw a plot before exporting.');
    const population=record.analysis.population==='root'?'All events':record.analysis.population;
    const normalization=$('overlay-normalization').value;
    const synthetic=record.sources.every(r=>r.source.origin?.startsWith('Synthetic demo'));
    const sample=mode==='overlay'?`${record.sources.length} sources`:record.sources[0].source.filename;
    const caption={title:`Aureka Flow · ${mode==='overlay'?population:sample}`,
      subtitle:`${mode==='overlay'?sample:population} · ${compensationLabel(record.analysis.compensation)}`,
      footer:mode==='overlay'?`${record.analysis.histogram_bins} common bins · ${normalization==='modal'?'peak = 100%':normalization==='counts'?'event counts':'area = 100% per finite sample'}${synthetic?' · synthetic signals':''}`:
        `${fmt(view.display_count)} ${record.analysis.plot_type==='histogram'?'finite':'displayed'} / ${fmt(view.population_count)} population events · SHA-256 ${record.sources[0].source.sha256.slice(0,16)}…${synthetic?' · synthetic signals':''}`};
    state.plotExport=AurekaPlotExport.copy({graph:{data:graph.data,layout:graph.layout},caption,record:{
      schema:'aureka-flow-figure/v1',created_at:new Date().toISOString(),software:{aureka_flow:'0.5.0',plotly:Plotly.version},mode,
      calculation:record,statistics:mode==='overlay'?comparison.rows:view.populations,
      display:mode==='overlay'?{normalization,histograms:comparison.histograms,parameter_labels:AurekaHistogramLabels.comparison(record)}:{population_count:view.population_count,
        display_count:view.display_count,context:view.context?{population:view.context.population,population_count:view.context.population_count,display_count:view.context.display_count}:null,
        histogram:view.histogram||null,plot_style:$('plot-type').value}}});
    if(mode==='overlay')state.plotExport.batch_axes=AurekaPlotExport.copy({xaxis:graph._fullLayout?.xaxis.range,yaxis:graph._fullLayout?.yaxis.range});
    $('open-batch-figures').hidden=mode!=='overlay';
    $('plot-export-source').textContent=`${sample} · ${population}. Export uses this rendered snapshot.`;
    fillPlotExportSettings(state.plotExportSettings||AurekaPlotExport.defaults);$('plot-export-error').textContent='';$('plot-export-dialog').showModal();updatePlotExportControls();
  }catch(error){notice(error.message,true);}
}
function saveLocalFile(bytes,name,type){
  const href=URL.createObjectURL(new Blob([bytes],{type})),link=document.createElement('a');link.href=href;link.download=name;link.click();
  setTimeout(()=>URL.revokeObjectURL(href),10000);
}
async function exportPlotPackage(){
  try{
    const context=state.plotExport,s=plotExportSettings();if(!context)throw Error('Open the plot export dialog again.');
    updatePlotExportControls();const figure=AurekaPlotExport.figure(context.graph,s,context.caption);
    const record={...context.record,export_settings:s,figure};
    const url=await Plotly.toImage(figure,{format:s.format,width:s.width,height:s.height,scale:s.format==='png'?s.scale:1});
    let image=AurekaPlotExport.imageBytes(url,s.format);
    if(s.format==='svg')image=new TextEncoder().encode(AurekaPlotExport.svgRecord(new TextDecoder().decode(image),record));
    const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',image)),b=>b.toString(16).padStart(2,'0')).join('');
    const bytes=AurekaPlotExport.archive([{name:'plot.'+s.format,bytes:image},{name:'plot-record.json',bytes:new TextEncoder().encode(JSON.stringify({...record,image_sha256:digest},null,2))}]);
    saveLocalFile(bytes,'aureka-figure-'+s.format+'.zip','application/zip');state.plotExportSettings=s;
    $('plot-export-dialog').close();notice('Figure ZIP downloaded with image, source hashes and plot settings. Analytical gates and counts are unchanged.');
  }catch(error){$('plot-export-error').textContent=error.message;throw error;}
}
function bind() {
  histogramBatchUI=AurekaHistogramBatch.createUI({saveFile:saveLocalFile,run,notice,isBusy:()=>!!state.busy});
  $('open-batch-figures').onclick=()=>{try{histogramBatchUI.open(state.plotExport,plotExportSettings());}catch(error){$('plot-export-error').textContent=error.message;}};
  annotationListUI=AurekaAnnotationList.create({onChange:()=>{$('plot-export-error').textContent='';updatePlotExportControls();},isBusy:()=>!!state.busy});
  figureLayoutUI=AurekaFigureLayoutUI.create({capture:()=>({context:state.plotExport,settings:plotExportSettings()}),
    remember:s=>{state.plotExportSettings=s;},saveFile:saveLocalFile,run,notice,isBusy:()=>!!state.busy});
  annotationPosition=AurekaAnnotationPosition.create({label:$('annotation-preview-label'),
    geometry:()=>{const b=$('annotation-preview-chart')._fullLayout?._size;return b?{left:b.l,top:b.t,width:b.w,height:b.h}:{left:60,top:45,width:0,height:0};},
    read:()=>({enabled:$('plot-annotation-enabled').checked,text:$('plot-annotation-text').value,
      x:$('plot-annotation-x').valueAsNumber,y:$('plot-annotation-y').valueAsNumber}),
    canMove:()=>!state.busy&&!state.annotationPreviewBusy&&state.annotationPreviewContext===state.plotExport,
    onChange:p=>{$('plot-annotation-x').value=p.x;$('plot-annotation-y').value=p.y;updatePlotExportControls();}});
  $('plot-annotation-details').ontoggle=()=>{if($('plot-export-dialog').open)updatePlotExportControls();};
  window.addEventListener('resize',()=>{annotationPosition.update();updateArrowPreview();});
  $('open-gate-template').onclick=openGateTemplate;
  $('review-gate-template').onclick=()=>run(reviewGateTemplate,'Reviewing group gate geometry…');
  $('apply-gate-template').onclick=()=>run(applyGateTemplate,'Applying reviewed gate geometry…');
  $('cancel-gate-template').onclick=()=>$('gate-template-dialog').close();
  $('gate-template-dialog').addEventListener('close',()=>{state.templatePlan=null;});
  for(const id of ['gate-template-gate','gate-template-group','gate-template-policy','gate-template-children'])$(id).onchange=invalidateGateTemplate;
  $('edit-gate-scope').onchange=loadGateEditScope;
  $('reset-gate-override').onclick=()=>run(async()=>{
    const edit=state.gateEdit;
    await json(`/api/gates/${encodeURIComponent(edit.name)}/override?sample_id=${encodeURIComponent(edit.sampleId)}`,{revision:edit.revision},'DELETE');
    $('gate-edit-dialog').close();state.dirty=true;await refresh();notice('This sample now uses the shared gate geometry. Descendants are recalculated; Undo is available.');
  });
  $('sample-group').onchange=renderSampleGroups;
  $('apply-sample-group').onclick=()=>run(applySampleGroup);
  $('save-sample-group').onclick=()=>openSampleGroup();
  $('replace-sample-group').onclick=()=>openSampleGroup(true);
  $('sample-group-form').onsubmit=event=>{event.preventDefault();run(saveSampleGroup);};
  $('sample-group-dialog').addEventListener('close',()=>state.groupEdit=null);
  $('cancel-sample-group').onclick=()=>{$('sample-group-dialog').close();state.groupEdit=null;};
  $('delete-sample-group').onclick=()=>{
    const group=selectedSampleGroup();if(!group||!confirm(`Delete sample group “${group.name}”? Source files and gates stay unchanged.`))return;
    state.groupEdit={revision:state.groupRevision};run(async()=>{await saveSampleGroups(state.sampleGroups.filter(g=>g.name!==group.name));state.groupEdit=null;});
  };
  gatePlotEditor=AurekaGateEditing.create({plot:$('gate-edit-plot'),svg:$('gate-edit-overlay'),onChange:writeGateEditGeometry,
    canEdit:()=>!state.busy&&$('gate-edit-dialog').open});
  gateDrawing=AurekaGateDrawing.create({plot:$('scatter'),svg:$('gate-overlay'),onComplete:acceptDrawing,
    onChange:info=>{drawingInfo=info;if(!info?.ready)state.selection=null;updateDrawingControls();},
    onError:message=>notice(message,true),canDraw:()=>!state.busy&&!!state.view&&state.tab==='explore'&&!backgateContext()});
  $('transform-fields').innerHTML=['x','y'].map(axis=>`<div class="parameter-row"><span>${axis.toUpperCase()}</span>${[['t',262144],['m',4.5],['w',.5],['a',0]].map(([key,value])=>`<label>${key.toUpperCase()}<input id="${axis}-${key}" type="number" step="any" value="${value}"></label>`).join('')}</div>`).join('');
  document.querySelectorAll('[data-tab]').forEach(el=>el.onclick=()=>run(()=>switchTab(el.dataset.tab)));
  AurekaIntake.bind({onFiles:files=>run(()=>upload(files),'Reading your FCS files…'),onError:message=>notice(message,true),isBusy:()=>state.busy>0});
  $('demo').onclick=()=>run(demo,'Generating synthetic demo samples…');$('empty-demo').onclick=()=>run(demo,'Generating synthetic demo samples…');
  $('dropzone').onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();$('files').click();}};
  for(const axis of ['x','y']) {
    $(`${axis}-channel`).onchange=()=>run(async()=>{
      const channel=current().channels.find(c=>c.id===$(`${axis}-channel`).value);
      $(`${axis}-scale`).value=channel?.fluorescence?'logicle':'linear';notice('');await updateView();
    });
    $(`${axis}-scale`).onchange=()=>run(async()=>{notice('');await updateView();});
  }
  $('apply-axis-ranges').onclick=()=>run(()=>applyAxisRanges());
  $('auto-axis-ranges').onclick=()=>run(()=>applyAxisRanges(['x','y']));
  for(const axis of ['x','y']){
    $(`auto-${axis}-range`).onclick=()=>run(()=>applyAxisRanges([axis]));
    for(const bound of ['min','max'])$(`view-${axis}${bound}`).onkeydown=event=>{if(event.key==='Enter'){event.preventDefault();run(()=>applyAxisRanges());}};
  }
  $('plot-type').onchange=()=>run(async()=>{notice('');await updateView();});
  $('histogram-normalization').onchange=()=>run(updateView);
  $('histogram-bins').onchange=()=>run(updateView);
  $('backgate-context').onchange=()=>run(updateView);
  ['overlay-normalization','overlay-bins','overlay-style','table-scope'].forEach(id=>$(id).onchange=()=>run(updateComparison));
  $('swap-axes').onclick=()=>run(async()=>{
    const x=axisSpec('x'),y=axisSpec('y');setAxis('x',y);setAxis('y',x);await updateView();
  });
  $('compensation').onchange=()=>run(async()=>{notice('');await updateView();});
  $('apply-transform').onclick=()=>run(async()=>{notice('');await updateView();});
  ['x-min','x-max','y-min','y-max'].forEach(id=>$(id).oninput=()=>{state.selection=null;gateDrawing.clear();});
  $('gate-name').oninput=()=>{$('quick-gate-name').value=$('gate-name').value;};
  $('quick-gate-name').oninput=()=>{$('gate-name').value=$('quick-gate-name').value;};
  for(const [id,tool] of drawingTools) {
    $(id).onclick=()=>{state.tool=tool;updatePlotControls();resetSelection();if(state.view){Plotly.relayout('scatter',{dragmode:['pan','zoom'].includes(effectiveTool())?effectiveTool():false});$('plot-subtitle').textContent=drawingHint();}};
  }
  $('finish-polygon').onclick=()=>gateDrawing.finish();
  $('undo-vertex').onclick=()=>gateDrawing.undo();
  $('cancel-drawing').onclick=()=>resetSelection();
  $('clear-gate').onclick=()=>run(async()=>{resetSelection();if(state.view)await renderPlot(state.view);});
  $('save-gate').onclick=()=>run(saveGate);
  $('quick-save-gate').onclick=()=>run(saveGate);
  $('gate-edit-form').onsubmit=event=>{event.preventDefault();run(saveGateEdit);};
  $('show-gate-plot').onclick=()=>run(showGatePlot);
  $('gate-edit-dialog').addEventListener('close',resetGatePlot);
  for(const id of ['edit-xmin','edit-xmax','edit-ymin','edit-ymax','edit-vertices'])$(id).addEventListener('input',syncGatePlotFields);
  $('close-gate-edit').onclick=()=>$('gate-edit-dialog').close();
  $('cancel-gate-edit').onclick=()=>$('gate-edit-dialog').close();
  $('copy-gate-form').onsubmit=event=>{event.preventDefault();run(saveGateCopy);};
  $('close-gate-copy').onclick=()=>$('copy-gate-dialog').close();
  $('cancel-gate-copy').onclick=()=>$('copy-gate-dialog').close();
  $('boolean-create').onclick=()=>openBoolean();
  $('boolean-parent').onchange=()=>booleanOperands();
  $('boolean-form').onsubmit=event=>{event.preventDefault();run(saveBoolean);};
  $('boolean-close').onclick=()=>$('boolean-dialog').close();
  $('boolean-cancel').onclick=()=>$('boolean-dialog').close();
  $('gate-delete-cancel').onclick=()=>$('gate-delete-dialog').close();
  $('gate-delete-confirm').onclick=()=>run(()=>deleteSavedGate(state.gateDeletion.name,state.gateDeletion.revision));
  for(const direction of ['undo','redo'])$('gate-'+direction).onclick=()=>run(()=>navigateGateHistory(direction));
  $('download-analysis').onclick=()=>run(async()=>{
    if(!current())throw new Error('Upload an FCS sample first.');
    const spec=state.tab==='compare'?comparisonSpec():{sample_ids:[state.selected],x:axisSpec('x'),y:isHistogram()?null:axisSpec('y'),compensation:$('compensation').value,population:state.population,histogram_axis:isHistogram()?'x':'y'};
    if(!spec.sample_ids.length)throw new Error('Select at least one sample to download.');
    const all=!!state.capabilities?.population_table&&state.tab==='compare'&&$('table-scope').value==='all';
    await download('/api/export/bundle?include_events='+$('include-events').checked+'&include_population_table='+all,spec,'aureka-analysis.zip');
    state.dirty=false;notice('Analysis ZIP downloaded: population statistics, project, GatingML, source hashes'+(all?', all-populations table':'')+($('include-events').checked?' and every gated event.':'.'));
  },'Preparing your analysis download…');
  $('clear-workspace').onclick=()=>run(async()=>{
    if(!confirm('Clear your loaded samples and gates? Download your analysis first if you need to keep it.'))return;
    await json('/api/session',undefined,'DELETE');state.selected=null;state.population='root';state.dirty=false;figureLayoutUI.clear();resetSelection();await refresh();notice('Your workspace is empty. Other users are unaffected.');
  });
  $('save-quadrants').onclick=()=>run(async()=>{
    if(!state.view)throw new Error('Load a compatible sample and plot first.');
    if(isHistogram())throw new Error('Choose a dot plot and two channels to create expression × binding quadrants.');
    const e=$('expression-threshold').value,b=$('binding-threshold').value;
    if(e===''||b==='')throw new Error('Enter both thresholds from your expression and binding controls, in the current transformed scale.');
    const v=viewSpec();
    await json('/api/quadrants',{sample_id:state.selected,prefix:$('quadrant-prefix').value,parent:state.population,x:v.x,y:v.y,compensation:v.compensation,expression_threshold:Number(e),binding_threshold:Number(b)});
    state.dirty=true;await refresh();notice('Four quadrants and an Expression+ range gate saved. Compare Expression+ to inspect binding across all expression-positive events, or E+/B+ for the double-positive fraction.');
  });
  $('compare-population').onchange=()=>run(updateComparison);
  $('histogram-axis').onchange=()=>run(updateComparison);
  $('save-project').onclick=()=>run(async()=>{await download('/api/project',undefined,'aureka-flow-project.json');state.dirty=false;notice('Project JSON exported. It includes sample groups, shared gates, source-specific adjustments, transform settings, FCS metadata and source hashes. Keep the original FCS files; event data are not embedded.');});
  $('restore').onclick=()=>$('project-file').click();
  $('project-file').onchange=()=>run(async()=>{
    const file=$('project-file').files[0];if(!file)return;
    if(file.size>10*1024*1024)throw new Error('Project JSON must be 10 MB or smaller.');
    if((state.gates.length||state.sampleGroups.length)&&!confirm('Replace the current gates and sample groups with this project? Save your current project first if needed.'))return;
    const project=JSON.parse(await file.text()),result=await json('/api/project',project);
    state.population='root';state.dirty=false;await refresh();
    notice(`${result.gates} gates restored.${result.missing_sources.length?' Re-upload these source FCS files (hashes do not match loaded samples): '+result.missing_sources.join(', '):' Source references match the loaded samples.'}`);
    $('project-file').value='';
  });
  $('metadata').onclick=()=>run(async()=>{$('source-content').textContent=JSON.stringify(await json(`/api/metadata/${state.selected}`),null,2);$('source-dialog').showModal();});
  $('close-dialog').onclick=()=>$('source-dialog').close();
  $('gatingml').onclick=()=>run(()=>download(`/api/gatingml?sample_id=${state.selected}`,undefined,'aureka-gates.xml'));
  $('export-events').onclick=()=>run(()=>download('/api/export/events',viewSpec(),'aureka-gated-events.csv'),'Exporting every event in this population…');
  $('export-stats').onclick=()=>run(()=>{
    const all=!!state.capabilities?.population_table&&$('table-scope').value==='all';
    return download(all?'/api/export/population-table':'/api/export/stats',comparisonSpec(),all?'aureka-all-populations.csv':'aureka-population-statistics.csv');
  });
  $('export-overlay').onclick=()=>openPlotExport('overlay');
  $('export-image').onclick=()=>openPlotExport('explore');
  $('cancel-plot-export').onclick=()=>$('plot-export-dialog').close();
  $('download-plot-package').onclick=()=>run(exportPlotPackage,'Rendering the figure and its source record…');
  $('save-plot-preset').onclick=()=>{try{
    const preset=plotExportSettings();state.plotExportSettings=preset;
    saveLocalFile(new TextEncoder().encode(JSON.stringify(preset,null,2)),'aureka-plot-export-preset.json','application/json');
  }catch(error){$('plot-export-error').textContent=error.message;}};
  $('load-plot-preset').onclick=()=>$('plot-preset-file').click();
  $('plot-preset-file').onchange=async event=>{
    const file=event.target.files[0];event.target.value='';if(!file)return;
    try{if(file.size>8192)throw Error('Export presets must be smaller than 8 KiB.');
      const preset=AurekaPlotExport.settings(JSON.parse(await file.text()));fillPlotExportSettings(preset);updatePlotExportControls();
    }catch(error){$('plot-export-error').textContent=error.message;}
  };
  for(const id of plotExportFieldIds())$(id).oninput=()=>{$('plot-export-error').textContent='';updatePlotExportControls();};
  window.addEventListener('beforeunload',event=>{if(state.dirty||figureLayoutUI.count()){event.preventDefault();event.returnValue='';}});
}
async function openPractice() {
  if(!state.samples.length)await demo();
  const sample=state.samples.find(s=>s.filename==='synthetic_binding.fcs'&&s.origin?.startsWith('Synthetic demo'));
  if(sample&&state.samples.every(s=>s.origin?.startsWith('Synthetic demo'))){
    state.selected=sample.id;state.population='root';renderSamples();setupChannels();
    const scale={kind:'logicle',t:262144,m:4.5,w:.5,a:0};
    setAxis('x',{channel:'Expression-A',transform:scale});setAxis('y',{channel:'Binding-A',transform:scale});
    $('compensation').value='raw';await updateView();
    $('quadrant-prefix').value='Practice split';$('expression-threshold').value=.45;$('binding-threshold').value=.38;
    notice('PRACTICE · synthetic FCS data, not experimental results.\n1. Rectangle: drag around a cluster, name it, then Save population below the plot.\n2. Polygon: click at least three corners, Finish polygon, then Save population.\n3. To draw a separate population, select All events first. To split into four groups, open Expression × binding quadrants (demo thresholds X=0.45, Y=0.38).');
  }else notice('Practice workspace opened with your existing samples and gates. Use Try synthetic demo data to add examples; your work has not been cleared.');
}
bind();run(async()=>{await refresh();if(startup.get('practice')==='1')await openPractice();else if(startup.has('uploaded'))notice('Your FCS files are ready.'+(Number(startup.get('skipped'))>0?' '+Number(startup.get('skipped'))+' non-FCS archive item(s) skipped.':'')+' Choose your channels, draw a gate on the plot, and save the population.');},'Opening your workspace…');
