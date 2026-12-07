/* Local image/preset export. Analytical event selection is never changed here. */
(function(root){
  'use strict';
  const defaults={schema_version:1,format:'svg',width:1400,height:1000,scale:1.5,font_size:12,title:'',note:''};
  const copy=value=>ArrayBuffer.isView(value)?Array.from(value):Array.isArray(value)?value.map(copy):
    value&&typeof value==='object'?Object.fromEntries(Object.entries(value).map(([k,v])=>[k,copy(v)])):value;
  const escape=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
  function settings(input){
    if(!input||typeof input!=='object'||Array.isArray(input)||Object.keys(input).some(k=>!Object.hasOwn(defaults,k)))throw Error('Choose an Aureka plot export preset.');
    const s={...defaults,...input};
    if(s.schema_version!==1||!['png','svg'].includes(s.format))throw Error('Unsupported plot export preset version or format.');
    for(const [key,min,max] of [['width',800,2400],['height',700,1800],['font_size',10,24]])
      if(!Number.isInteger(s[key])||s[key]<min||s[key]>max)throw Error(`${key} must be an integer from ${min} to ${max}.`);
    if(![1,1.5,2,3].includes(s.scale))throw Error('PNG scale must be 1, 1.5, 2 or 3.');
    if(s.format==='png'&&s.width*s.height*s.scale*s.scale>16000000)throw Error('PNG exceeds 16 million pixels. Reduce size or scale.');
    for(const [key,max] of [['title',120],['note',240]])
      if(typeof s[key]!=='string'||s[key].length>max||/[\x00-\x1f]/.test(s[key]))throw Error(`${key} must be one line, up to ${max} characters.`);
    return s;
  }
  function figure(graph,input,caption){
    const s=settings(input),data=copy(graph.data),layout=copy(graph.layout);
    if(!data?.length)throw Error('There is no plotted data to export.');
    // Convert only the exported display sample. Keep on-screen WebGL performance.
    if(s.format==='svg')for(const trace of data)if(trace.type==='scattergl')trace.type='scatter';
    layout.width=s.width;layout.height=s.height;layout.autosize=false;
    layout.font={...layout.font,size:s.font_size};
    for(const axis of ['xaxis','yaxis'])if(layout[axis]){
      layout[axis].tickfont={...layout[axis].tickfont,size:s.font_size};
      layout[axis].title={...layout[axis].title,font:{...layout[axis].title?.font,size:s.font_size+2}};
    }
    const wrap=(text,size)=>{
      const limit=Math.max(16,Math.floor((s.width-160)/(size*.8))),lines=[];let line='';
      for(const word of String(text).split(/\s+/)){
        const chars=Array.from(word);
        for(let i=0;i<chars.length;i+=limit){const part=chars.slice(i,i+limit).join('');
          if(line&&Array.from(line+' '+part).length>limit){lines.push(line);line='';}
          line+=(line?' ':'')+part;}
      }
      if(line)lines.push(line);return {html:lines.map(escape).join('<br>'),lines:lines.length};
    };
    const title=wrap(s.title||caption.title,s.font_size+5),subtitle=wrap(caption.subtitle,s.font_size),
      footer=wrap(caption.footer,10),note=wrap(s.note,s.font_size);
    const lineHeight=size=>Math.ceil(size*1.3),footerHeight=footer.lines*lineHeight(10),
      noteHeight=note.lines*lineHeight(s.font_size);
    layout.margin={...layout.margin,t:Math.max(120,35+title.lines*lineHeight(s.font_size+5)+subtitle.lines*lineHeight(s.font_size)),
      b:88+footerHeight+noteHeight};
    if(s.height-layout.margin.t-layout.margin.b<240)throw Error('Text leaves too little plot space. Increase height or reduce font/text.');
    const plotHeight=s.height-layout.margin.t-layout.margin.b;
    layout.title={text:`${title.html}<br><sup>${subtitle.html}</sup>`,
      x:.06,xanchor:'left',font:{size:s.font_size+5,color:'#33266c'}};
    layout.legend={...layout.legend,y:1.08,font:{...layout.legend?.font,size:s.font_size}};
    // Place captions in reserved pixel space below the axes, independently of plot height.
    layout.annotations=[...(layout.annotations||[]),{xref:'paper',yref:'paper',x:0,y:-64/plotHeight,xanchor:'left',yanchor:'top',
      text:footer.html,align:'left',showarrow:false,font:{size:10,color:'#77718b'}},
      ...(s.note?[{xref:'paper',yref:'paper',x:0,y:-(64+footerHeight+10)/plotHeight,xanchor:'left',yanchor:'top',align:'left',text:note.html,showarrow:false,font:{size:s.font_size,color:'#33266c'}}]:[])];
    return {data,layout};
  }
  function svgRecord(svg,record){
    if(!/^\s*(?:<\?xml[^>]*>\s*)?<svg\b/.test(svg))throw Error('Plot renderer returned invalid SVG.');
    return svg.replace(/<svg\b[^>]*>/,match=>match+`<metadata id="aureka-flow-plot-record">${escape(JSON.stringify(record))}</metadata>`);
  }
  function imageBytes(url,format){
    const prefix=format==='svg'?'data:image/svg+xml':'data:image/png';
    if(!url.startsWith(prefix)||!url.includes(','))throw Error('Unexpected image returned by plot renderer.');
    const [head,...body]=url.split(','),payload=body.join(',');
    if(head.endsWith(';base64'))return Uint8Array.from(atob(payload),c=>c.charCodeAt(0));
    if(format==='svg')return new TextEncoder().encode(decodeURIComponent(payload));
    throw Error('Expected a base64 PNG.');
  }
  // ZIP store method: two bounded UTF-8 files, CRC-32 and standard central directory.
  function archive(files){
    if(files.length!==2||new Set(files.map(f=>f.name)).size!==2||!files.some(f=>f.name==='plot-record.json'))throw Error('A plot package contains an image and its record.');
    const enc=new TextEncoder(),parts=[],central=[];let offset=0,total=0;
    function crc(bytes){let n=0xffffffff;for(const b of bytes){n^=b;for(let i=0;i<8;i++)n=(n>>>1)^((n&1)?0xedb88320:0);}return (n^0xffffffff)>>>0;}
    function header(length,signature){const b=new Uint8Array(length);new DataView(b.buffer).setUint32(0,signature,true);return b;}
    for(const file of files){
      if(!/^plot\.(?:svg|png)$|^plot-record\.json$/.test(file.name))throw Error('Invalid plot package member.');
      const name=enc.encode(file.name),bytes=file.bytes;total+=bytes.length;
      if(total>32000000)throw Error('Plot package exceeds 32 MB. Reduce image size.');
      const sum=crc(bytes),local=header(30,0x04034b50),lv=new DataView(local.buffer);
      lv.setUint16(4,20,true);lv.setUint16(6,0x800,true);lv.setUint16(12,33,true);
      lv.setUint32(14,sum,true);lv.setUint32(18,bytes.length,true);lv.setUint32(22,bytes.length,true);lv.setUint16(26,name.length,true);
      const entry=header(46,0x02014b50),cv=new DataView(entry.buffer);
      cv.setUint16(4,20,true);cv.setUint16(6,20,true);cv.setUint16(8,0x800,true);cv.setUint16(14,33,true);
      cv.setUint32(16,sum,true);cv.setUint32(20,bytes.length,true);cv.setUint32(24,bytes.length,true);cv.setUint16(28,name.length,true);cv.setUint32(42,offset,true);
      parts.push(local,name,bytes);central.push(entry,name);offset+=30+name.length+bytes.length;
    }
    const size=central.reduce((n,b)=>n+b.length,0),end=header(22,0x06054b50),ev=new DataView(end.buffer);
    ev.setUint16(8,files.length,true);ev.setUint16(10,files.length,true);ev.setUint32(12,size,true);ev.setUint32(16,offset,true);
    const result=new Uint8Array(offset+size+end.length);let index=0;
    for(const part of [...parts,...central,end]){result.set(part,index);index+=part.length;}return result;
  }
  root.AurekaPlotExport={defaults,settings,figure,svgRecord,imageBytes,archive,copy};
})(window);
