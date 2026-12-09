/* Bounded, independent plot snapshots. Layout never replays or changes analysis. */
(function(root){
  'use strict';
  const P=root.AurekaPlotExport,enc=new TextEncoder();
  const defaults={schema_version:1,columns:2,panel_width:1000,panel_height:800,format:'svg',scale:1};
  function settings(input={}){
    if(!input||typeof input!=='object'||Array.isArray(input)||Object.keys(input).some(k=>!Object.hasOwn(defaults,k)))throw Error('Choose an Aureka layout formatting preset.');
    const s={...defaults,...input};
    if(s.schema_version!==1||!['svg','png'].includes(s.format)||![1,2].includes(s.columns)||![1,1.5,2,3].includes(s.scale))throw Error('Unsupported layout version, columns, format or scale.');
    for(const [key,min,max] of [['panel_width',800,1400],['panel_height',700,1000]])
      if(!Number.isInteger(s[key])||s[key]<min||s[key]>max)throw Error(`${key} must be an integer from ${min} to ${max}.`);
    return s;
  }
  function grid(input,count){
    const s=settings(input);
    if(!Number.isInteger(count)||count<1||count>4)throw Error('Add between 1 and 4 plot snapshots.');
    const columns=Math.min(count,s.columns),rows=Math.ceil(count/columns),gap=24,margin=24,heading=32;
    const width=margin*2+columns*s.panel_width+(columns-1)*gap;
    const height=margin*2+rows*(s.panel_height+heading)+(rows-1)*gap;
    const pixel_width=s.format==='png'?Math.round(width*s.scale):width,pixel_height=s.format==='png'?Math.round(height*s.scale):height;
    if(s.format==='png'&&pixel_width*pixel_height>16000000)throw Error('Layout PNG exceeds 16 million pixels. Reduce cell size or pixel scale.');
    return {width,height,pixel_width,pixel_height,columns,rows,cells:Array.from({length:count},(_,i)=>({
      label:String.fromCharCode(65+i),x:margin+(i%columns)*(s.panel_width+gap),
      y:margin+Math.floor(i/columns)*(s.panel_height+heading+gap),width:s.panel_width,height:s.panel_height,heading}))};
  }
  function create(maxBytes=24000000){
    let panels=[],serial=0;
    return {
      list:()=>panels.slice(),
      add(panel){
        if(panels.length>=4)throw Error('A figure layout holds at most 4 plots. Remove a panel before adding another.');
        const next=P.copy(panel);
        if(!next.record?.figure?.data?.length||typeof next.svg!=='string'||!/^<svg\b/.test(next.svg))throw Error('Capture a rendered plot before adding it.');
        if(enc.encode(JSON.stringify([...panels,next])).length>maxBytes)throw Error('Layout snapshots exceed 24 MB. Remove a panel or use a histogram.');
        next.id='panel-'+(++serial);panels.push(next);return next.id;
      },
      move(index,delta){
        if(!Number.isInteger(index)||![1,-1].includes(delta)||index<0||index>=panels.length||index+delta<0||index+delta>=panels.length)throw Error('Invalid panel move.');
        [panels[index],panels[index+delta]]=[panels[index+delta],panels[index]];
      },
      remove(index){if(!Number.isInteger(index)||index<0||index>=panels.length)throw Error('Invalid panel.');panels.splice(index,1);},
      clear(){panels=[];}
    };
  }
  // Only accepts local Plotly output, never an uploaded SVG. Prefix IDs AND local
  // references, since capturing the same graph twice can otherwise share clip IDs.
  function scopedSVG(svg,prefix,cell,sourceSize){
    const ids=new Map();svg.replace(/\sid="([^"]+)"/g,(_,id)=>{ids.set(id,prefix+id);return _;});
    svg=svg.replace(/\sid="([^"]+)"/g,(_,id)=>` id="${ids.get(id)}"`)
      .replace(/url\((['"]|&quot;|&apos;)?#([^\s)'"<>&;]+)\1\)/g,(_,quote,id)=>`url(#${ids.get(id)||id})`)
      .replace(/(\b(?:xlink:)?href=["'])#([^"']+)(["'])/g,(_,start,id,end)=>start+'#'+(ids.get(id)||id)+end);
    return svg.replace(/^<svg\b[^>]*>/,`<svg x="${cell.x}" y="${cell.y+cell.heading}" width="${cell.width}" height="${cell.height}" viewBox="0 0 ${sourceSize.width} ${sourceSize.height}" preserveAspectRatio="xMidYMid meet">`);
  }
  function compose(panels,input){
    const g=grid(input,panels.length);
    const content=panels.map((p,i)=>{
      const c=g.cells[i],size=p.record.export_settings;
      return `<text x="${c.x+8}" y="${c.y+23}" fill="#4200ac" font-family="Arial, sans-serif" font-size="20" font-weight="bold">${c.label}</text>`+
        scopedSVG(p.svg,`aureka-panel-${i}-`,c,size);
    }).join('');
    return `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${g.width}" height="${g.height}" viewBox="0 0 ${g.width} ${g.height}"><title>Aureka Flow figure layout</title><rect width="100%" height="100%" fill="white"/>${content}</svg>`;
  }
  function record(panels,input,createdAt){
    const s=settings(input),g=grid(s,panels.length);
    return {schema:'aureka-flow-layout/v1',created_at:createdAt,layout_settings:s,width:g.width,height:g.height,image_width:g.pixel_width,image_height:g.pixel_height,
      snapshot_policy:'Frozen rendered plots; axes and populations are independent; no analytical replay.',
      panels:panels.map((p,i)=>({id:p.id,label:p.label,cell:g.cells[i],record:P.copy(p.record)}))};
  }
  function manifest(r){
    return {...r,schema:'aureka-flow-layout-manifest/v1',record_file:'plot-record.json',
      coordinates:'Full rendered coordinates and original display indices are in the ZIP sidecar; keep both files.',
      panels:r.panels.map(p=>({...p,record:Object.fromEntries(Object.entries(p.record).filter(([key])=>key!=='figure'))}))};
  }
  root.AurekaFigureLayout={defaults,settings,grid,create,compose,record,manifest};
})(window);
