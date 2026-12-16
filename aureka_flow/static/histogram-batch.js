/* Reviewed, bounded per-source figures from one full-event comparison snapshot. */
(function(root){
  'use strict';
  const P=root.AurekaPlotExport,L=root.AurekaHistogramLabels,enc=new TextEncoder(),maxBytes=32000000;
  function prepare(context,input){
    if(context?.record?.mode!=='overlay')throw Error('Open a comparison overlay before batching.');
    const settings=P.settings(input),record=context.record,calc=record.calculation;
    const ids=calc?.analysis?.sample_ids,rows=record.statistics,histograms=record.display?.histograms;
    if(!Array.isArray(ids)||ids.length<1||ids.length>12||new Set(ids).size!==ids.length)throw Error('Check between 1 and 12 distinct samples for a batch.');
    if(!Array.isArray(rows)||rows.length!==ids.length||!Array.isArray(histograms))throw Error('Comparison is incomplete. Recalculate it before batching.');
    const errors=rows.filter(r=>r.error).map(r=>`${r.sample}: ${r.error}`);
    if(errors.length)throw Error('Resolve incompatible samples before batching: '+errors.join('; '));
    const normalization=record.display.normalization;
    const labels=L.comparison(calc);
    if(!['counts','percent','modal'].includes(normalization))throw Error('Unsupported histogram normalization.');
    const axes=context.batch_axes;
    for(const key of ['xaxis','yaxis'])if(!Array.isArray(axes?.[key])||axes[key].length!==2||
      !axes[key].every(Number.isFinite)||axes[key][0]>=axes[key][1])throw Error('Render the comparison with finite axis ranges before batching.');
    if(histograms.length!==ids.length||calc.sources.length!==ids.length||context.graph.data.length!==ids.length)throw Error('Every requested sample needs a histogram. At least one sample must contain finite events.');
    const unique=(items,id,key)=>{const found=items.filter(item=>key(item)===id);if(found.length!==1)throw Error('Ambiguous or missing sample identity. Recalculate the comparison.');return found[0];};
    const panels=ids.map((id,index)=>{
      const row=unique(rows,id,r=>r.sample_id),source=unique(calc.sources,id,s=>s.source.id),h=unique(histograms,id,h=>h.sample_id);
      if(row.sha256!==source.source.sha256||!/^[a-f0-9]{64}$/.test(row.sha256))throw Error('Source hash mismatch. Recalculate the comparison.');
      const trace=context.graph.data[histograms.indexOf(h)];
      if(!Number.isSafeInteger(row.count)||row.count<0||!Number.isSafeInteger(h.finite_count)||h.finite_count<0||h.finite_count>row.count||
        !Array.isArray(h.counts)||h.counts.length!==calc.analysis.histogram_bins||h.counts.some(n=>!Number.isSafeInteger(n)||n<0)||
        h.counts.reduce((a,b)=>a+b,0)!==h.finite_count)throw Error('Histogram finite denominator does not match its counts.');
      if(['percent','modal'].some(key=>!Array.isArray(h[key])||h[key].length!==h.counts.length||!h[key].every(Number.isFinite))||
        !Array.isArray(h.x)||!Array.isArray(h[normalization])||h.x.length!==h.counts.length||h[normalization].length!==h.counts.length||
        !h.x.every(Number.isFinite)||!h[normalization].every(Number.isFinite)||
        JSON.stringify(trace.x)!==JSON.stringify(h.x)||JSON.stringify(trace.y)!==JSON.stringify(h[normalization]))throw Error('Rendered histogram differs from its calculation record. Recalculate it.');
      if(!Array.isArray(h.edges)||h.edges.length!==h.counts.length+1||!h.edges.every(Number.isFinite)||
        h.edges.some((v,i)=>i>0&&v<=h.edges[i-1]))throw Error('Exact histogram edges are missing or invalid. Recalculate with the current server.');
      if(index&&JSON.stringify(h.x)!==JSON.stringify(histograms[0].x))throw Error('Batch histograms must share bin centers.');
      if(index&&JSON.stringify(h.edges)!==JSON.stringify(histograms[0].edges))throw Error('Batch histograms must share exact bin edges.');
      const graph={data:[P.copy(trace)],layout:P.copy(context.graph.layout)};
      const histogram_parameter=L.parameter(source.source,calc.analysis[calc.analysis.histogram_axis]);
      graph.layout.xaxis={...graph.layout.xaxis,title:{...graph.layout.xaxis?.title,text:L.plotlyText(histogram_parameter.axis_title)}};
      graph.layout.showlegend=false; // The per-sample caption already identifies its only trace.
      for(const key of ['xaxis','yaxis'])graph.layout[key]={...graph.layout[key],range:axes[key].slice(),autorange:false};
      const synthetic=source.source.origin?.startsWith('Synthetic demo');
      const population=calc.analysis.population==='root'?'All events':calc.analysis.population;
      const caption={title:`Aureka Flow · ${source.source.filename}`,
        subtitle:`${population} · ${source.source.filename} · ${h.finite_count.toLocaleString()} finite / ${row.count.toLocaleString()} population events`,
        footer:`${calc.analysis.histogram_bins} common bins · ${normalization==='counts'?'event counts':normalization==='modal'?'peak = 100%':'area = 100% per finite sample'} · ${calc.analysis.compensation} · SHA-256 ${row.sha256.slice(0,16)}…${synthetic?' · synthetic signals':''}`};
      const figure=P.figure(graph,settings,caption);
      return {filename:`sample-${String(index+1).padStart(2,'0')}.${settings.format}`,source:P.copy(source),
        histogram_parameter,statistics:P.copy(row),histogram:P.copy(h),figure};
    });
    const plan={schema:'aureka-flow-histogram-batch/v1',created_at:record.created_at,software:P.copy(record.software),
      snapshot_policy:'Reviewed rendered comparison; full-event bins/statistics and effective gates retained. No analytical replay or additional compensation.',
      calculation:P.copy(calc),normalization,parameter_labels:labels,shared_axis_ranges:P.copy(axes),export_settings:settings,panels};
    if(enc.encode(JSON.stringify(plan)).length>8000000)throw Error('Batch calculation record exceeds 8 MB. Select fewer samples.');
    return plan;
  }
  async function render(plan,toImage,digest){
    const files=[],panels=[];let size=0;
    for(const panel of plan.panels){
      const s=plan.export_settings;
      const url=await toImage(panel.figure,{format:s.format,width:s.width,height:s.height,scale:s.format==='png'?s.scale:1});
      let bytes=P.imageBytes(url,s.format);
      const record={...plan,panels:undefined,panel,calculation:{...plan.calculation,sources:[panel.source]}};
      // Preserve the requested comparison analysis; do not pretend it was recalculated for one sample.
      if(s.format==='svg')bytes=enc.encode(P.svgRecord(new TextDecoder().decode(bytes),record));
      size+=bytes.length;if(size>maxBytes)throw Error('Batch exceeds 32 MB. Select fewer samples or reduce image size.');
      panels.push({...panel,image_sha256:await digest(bytes)});files.push({name:panel.filename,bytes});
    }
    const bytes=enc.encode(JSON.stringify({...plan,panels},null,2));
    if(size+bytes.length>maxBytes)throw Error('Batch exceeds 32 MB. Select fewer samples or reduce image size.');
    files.push({name:'batch-record.json',bytes});return P.batchArchive(files);
  }
  function createUI({saveFile,run,notice,isBusy}){
    const $=id=>document.getElementById(id);let plan=null;
    function updateControls(){for(const id of ['download-batch-figures','close-batch-figures'])$(id).disabled=isBusy()||(id==='download-batch-figures'&&!plan);}
    function open(context,settings){
      plan=null;$('batch-figures-error').textContent='';$('batch-figures-rows').replaceChildren();
      for(const row of context.record.statistics){
        const tr=document.createElement('tr');
        const h=context.record.display.histograms.find(h=>h.sample_id===row.sample_id);
        let parameter='Unavailable';try{const calc=context.record.calculation,s=calc.sources.find(s=>s.source.id===row.sample_id);parameter=L.parameter(s?.source,calc.analysis[calc.analysis.histogram_axis]).axis_title;}catch(_){/* The preparation check below blocks missing identities. */}
        for(const value of [row.sample,row.sha256,parameter,row.error||String(row.count),h?String(h.finite_count):'Unavailable']){const td=document.createElement('td');td.textContent=value;tr.append(td);}
        $('batch-figures-rows').append(tr);
      }
      try{
        plan=prepare(context,settings);const a=plan.shared_axis_ranges;
        $('batch-figures-summary').textContent=`${plan.panels.length} ${settings.format.toUpperCase()} figures · ${plan.calculation.analysis.sample_group?'Group: '+plan.calculation.analysis.sample_group:'Custom checked selection'} · population: ${plan.calculation.analysis.population} · gate revision ${plan.calculation.gate_revision} · shared X [${a.xaxis.join(', ')}], Y [${a.yaxis.join(', ')}]. ${plan.parameter_labels.note}`;
      }catch(error){$('batch-figures-summary').textContent='Batch blocked; no samples will be silently skipped.';$('batch-figures-error').textContent=error.message;}
      $('plot-export-dialog').close();$('batch-figures-dialog').showModal();updateControls();
    }
    $('download-batch-figures').onclick=()=>run(async()=>{
      try{
        if(!plan)throw Error('Review a complete compatible comparison first.');
        const digest=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
        const bytes=await render(plan,(figure,options)=>Plotly.toImage(figure,options),digest);
        saveFile(bytes,'aureka-histogram-batch-'+plan.export_settings.format+'.zip','application/zip');
        $('batch-figures-dialog').close();notice(`${plan.panels.length} sample figures downloaded with common axes, full-event bins and source-bound records.`);
      }catch(error){$('batch-figures-error').textContent=error.message;throw error;}
      finally{updateControls();}
    },'Rendering the reviewed sample figures…');
    $('close-batch-figures').onclick=()=>{$('batch-figures-dialog').close();$('plot-export-dialog').showModal();};
    return {open,updateControls};
  }
  root.AurekaHistogramBatch={prepare,render,createUI};
})(window);
