/* Browser-only layout controls; captured plots stay independent of live gates. */
(function(root){
  'use strict';
  function create({capture,remember,saveFile,run,notice,isBusy}){
    const $=id=>document.getElementById(id),P=root.AurekaPlotExport,L=root.AurekaFigureLayout;
    const panels=L.create(),urls=new Map(),enc=new TextEncoder();
    function input(){return L.settings({schema_version:1,columns:Number($('layout-columns').value),
      panel_width:$('layout-width').valueAsNumber,panel_height:$('layout-height').valueAsNumber,
      format:$('layout-format').value,scale:Number($('layout-scale').value)});}
    function fill(s){for(const [id,key] of [['columns','columns'],['width','panel_width'],['height','panel_height'],['format','format'],['scale','scale']])$('layout-'+id).value=s[key];}
    function updateControls(){
      const count=panels.list().length,busy=isBusy();
      $('open-figure-layout').textContent=`Figure layout · ${count}/4`;
      $('add-layout-panel').textContent=`Add plot to layout · ${count}/4`;
      $('add-layout-panel').disabled=busy||count>=4;
      for(const id of ['layout-columns','layout-width','layout-height','layout-format','layout-scale','save-layout-preset','load-layout-preset','clear-layout','close-layout'])$(id).disabled=busy;
      $('clear-layout').disabled=busy||!count;
      $('layout-panels').style.gridTemplateColumns=`repeat(${$('layout-columns').value},minmax(0,1fr))`;
      for(const button of $('layout-panels').querySelectorAll('button'))button.disabled=busy||button.dataset.edge==='true';
      try{
        const s=input();$('layout-scale').disabled=busy||s.format==='svg';
        if(!count){$('layout-summary').textContent='Add a plot from its Export plot dialog to begin.';$('download-layout').disabled=true;return;}
        const g=L.grid(s,count);$('layout-summary').textContent=`${count} frozen panels · ${g.columns} columns × ${g.rows} rows · ${g.pixel_width} × ${g.pixel_height} ${s.format==='png'?'PNG pixels':'SVG units'}`;
        $('download-layout').disabled=busy;
      }catch(error){$('layout-error').textContent=error.message;$('download-layout').disabled=true;}
    }
    function render(){
      const list=panels.list(),live=new Set(list.map(p=>p.id));
      for(const [id,url] of urls)if(!live.has(id)){URL.revokeObjectURL(url);urls.delete(id);}
      $('layout-panels').replaceChildren();
      list.forEach((p,index)=>{
        const letter=String.fromCharCode(65+index),item=document.createElement('li'),heading=document.createElement('h3');
        heading.textContent=`${letter} · ${p.label}`;item.append(heading);
        if(!urls.has(p.id))urls.set(p.id,URL.createObjectURL(new Blob([p.svg],{type:'image/svg+xml'})));
        const img=document.createElement('img');img.src=urls.get(p.id);img.alt=`Captured plot ${letter} · ${p.label}`;item.append(img);
        const details=document.createElement('p');details.textContent=`Captured ${new Date(p.record.created_at).toLocaleString()} · gate revision ${p.record.calculation.gate_revision} · ${p.record.calculation.sources.length} source(s)`;item.append(details);
        const actions=document.createElement('div');actions.className='layout-panel-actions';
        for(const [text,action,edge] of [['Earlier',()=>panels.move(index,-1),index===0],['Later',()=>panels.move(index,1),index===list.length-1],['Remove',()=>panels.remove(index),false]]){
          const button=document.createElement('button');button.type='button';button.className='button small secondary';button.textContent=text;
          button.setAttribute('aria-label',`${text} panel ${letter}`);button.dataset.edge=String(edge);
          button.onclick=()=>{if(isBusy())return;action();$('layout-error').textContent='';render();};actions.append(button);
        }
        item.append(actions);$('layout-panels').append(item);
      });updateControls();
    }
    function open(){if(isBusy())return;render();$('layout-error').textContent='';$('figure-layout-dialog').showModal();updateControls();}
    async function add(){
      try{
        if(panels.list().length>=4)throw Error('Remove a panel before adding another plot.');
        const {context,settings:s}=capture();if(!context)throw Error('Open the plot export dialog first.');
        const effective=P.settings({...s,format:'svg',scale:1}),figure=P.figure(context.graph,effective,context.caption);
        const url=await Plotly.toImage(figure,{format:'svg',width:effective.width,height:effective.height,scale:1});
        const svg=new TextDecoder().decode(P.imageBytes(url,'svg'));
        const record={...context.record,export_settings:effective,captured_export_settings:s,figure};
        panels.add({record,svg,label:context.caption.title});remember(s);
        $('plot-export-dialog').close();render();$('figure-layout-dialog').showModal();
      }catch(error){$('plot-export-error').textContent=error.message;throw error;}
    }
    async function png(svg,g){
      const url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'})),image=new Image();
      try{
        await new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error('Layout image rendering timed out. Try SVG output.')),20000);
          image.onload=()=>{clearTimeout(timer);resolve();};image.onerror=()=>{clearTimeout(timer);reject(Error('Layout image could not be rendered. Try SVG output.'));};image.src=url;});
        const canvas=document.createElement('canvas');canvas.width=g.pixel_width;canvas.height=g.pixel_height;
        const ctx=canvas.getContext('2d');if(!ctx)throw Error('Canvas rendering is unavailable. Choose SVG.');
        ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(image,0,0,canvas.width,canvas.height);
        return await new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?blob.arrayBuffer().then(b=>resolve(new Uint8Array(b)),reject):reject(Error('PNG rendering failed. Choose SVG.')),'image/png'));
      }finally{image.onload=null;image.onerror=null;URL.revokeObjectURL(url);}
    }
    async function download(){
      try{
        const list=panels.list(),s=input(),g=L.grid(s,list.length),record=L.record(list,s,new Date().toISOString()),svg=L.compose(list,s);
        const image=s.format==='svg'?enc.encode(P.svgRecord(svg,L.manifest(record))):await png(svg,g);
        const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',image)),b=>b.toString(16).padStart(2,'0')).join('');
        const bytes=P.archive([{name:'plot.'+s.format,bytes:image},{name:'plot-record.json',bytes:enc.encode(JSON.stringify({...record,image_sha256:digest},null,2))}]);
        saveFile(bytes,'aureka-layout-'+s.format+'.zip','application/zip');notice('Layout ZIP downloaded. Each panel keeps its captured source, gates, axes and statistics.');
      }catch(error){$('layout-error').textContent=error.message;throw error;}
    }
    $('open-figure-layout').onclick=open;
    $('add-layout-panel').onclick=()=>run(add,'Capturing this plot for the layout…');
    $('download-layout').onclick=()=>run(download,'Exporting the captured figure layout…');
    $('close-layout').onclick=()=>$('figure-layout-dialog').close();
    $('clear-layout').onclick=()=>{if(!isBusy()){panels.clear();render();}};
    for(const id of ['layout-columns','layout-width','layout-height','layout-format','layout-scale'])$(id).oninput=()=>{$('layout-error').textContent='';updateControls();};
    $('save-layout-preset').onclick=()=>{try{saveFile(enc.encode(JSON.stringify(input(),null,2)),'aureka-layout-formatting.json','application/json');}catch(error){$('layout-error').textContent=error.message;}};
    $('load-layout-preset').onclick=()=>$('layout-preset-file').click();
    $('layout-preset-file').onchange=async event=>{
      const file=event.target.files[0];event.target.value='';if(!file)return;
      try{if(file.size>8192)throw Error('Layout presets must be smaller than 8 KiB.');fill(L.settings(JSON.parse(await file.text())));$('layout-error').textContent='';updateControls();}
      catch(error){$('layout-error').textContent=error.message;}
    };
    fill(L.defaults);updateControls();
    return {updateControls,count:()=>panels.list().length,clear(){panels.clear();render();}};
  }
  root.AurekaFigureLayoutUI={create};
})(window);
