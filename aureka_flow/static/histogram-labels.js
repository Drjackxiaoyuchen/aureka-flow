/* Literal source parameter identities; labels never select or remap events. */
(function(root){
  'use strict';
  const plotlyText=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function scale(axis){
    const kind=axis?.transform?.kind;
    if(typeof axis?.channel!=='string'||!axis.channel||!['linear','logicle','asinh'].includes(kind))throw Error('Histogram parameter settings are missing. Recalculate with the current server.');
    return kind==='linear'?'linear':kind+' transformed';
  }
  function parameter(source,axis){
    const units=scale(axis),matches=source?.channels?.filter(c=>c.id===axis.channel);
    if(!matches||matches.length!==1)throw Error(`Missing or ambiguous histogram detector ${axis.channel}. Recalculate the comparison.`);
    const c=matches[0];
    if(typeof c.stain!=='string'||!Number.isInteger(c.parameter_number)||c.parameter_number<1)throw Error('Source parameter/stain metadata is incomplete. Recalculate with the current server.');
    const label=c.id+(c.stain?' · '+c.stain:'');
    return {detector:c.id,stain:c.stain,parameter_number:c.parameter_number,label,
      transform:{...axis.transform},axis_title:label+' · '+units};
  }
  function comparison(calculation){
    const a=calculation?.analysis,key=a?.histogram_axis;
    if(!['x','y'].includes(key)||!Array.isArray(calculation.sources))throw Error('Histogram analysis record is incomplete. Recalculate with the current server.');
    const axis=a[key],units=scale(axis);
    const parameters=calculation.sources.map(s=>({sample_id:s.source.id,source_sha256:s.source.sha256,
      filename:s.source.filename,...parameter(s.source,axis)}));
    const mixed_stains=new Set(parameters.map(p=>p.stain)).size>1;
    const label=parameters.length&&!mixed_stains?parameters[0].label:axis.channel;
    return {axis_title:label+' · '+units,mixed_stains,parameters,
      note:mixed_stains?'Stain labels differ between sources (including blank labels). The shared axis names the detector only; review each source label before interpreting this comparison. Matching detector IDs do not establish biological comparability.':''};
  }
  root.AurekaHistogramLabels={plotlyText,parameter,comparison};
})(window);
