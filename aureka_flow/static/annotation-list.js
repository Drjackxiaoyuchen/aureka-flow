/* Four bounded callout slots; the current form edits only the selected slot. */
(function(root){
  'use strict';
  function create({onChange,isBusy}){
    const P=root.AurekaPlotExport,$=id=>document.getElementById(id);
    const fields={annotation_enabled:'plot-annotation-enabled',annotation_text:'plot-annotation-text',
      annotation_x:'plot-annotation-x',annotation_y:'plot-annotation-y',annotation_arrow_enabled:'plot-arrow-enabled',
      annotation_target_x:'plot-arrow-x',annotation_target_y:'plot-arrow-y'};
    let notes=[],selected=0;
    function save(){notes[selected]=Object.fromEntries(Object.entries(fields).map(([key,id])=>{
      const e=$(id);return [key,e.type==='checkbox'?e.checked:e.type==='number'?e.valueAsNumber:e.value];}));}
    function load(){for(const [key,id] of Object.entries(fields)){const e=$(id);if(e.type==='checkbox')e.checked=notes[selected][key];else e.value=notes[selected][key];}}
    function controls(){
      $('plot-annotation-select').disabled=isBusy();$('add-plot-annotation').disabled=isBusy()||notes.length>=4;
      $('remove-plot-annotation').disabled=isBusy();
    }
    function choices(){
      $('plot-annotation-select').replaceChildren(...notes.map((_,i)=>{const o=document.createElement('option');o.value=String(i);o.textContent=`Annotation ${i+1}`;return o;}));
      $('plot-annotation-select').value=String(selected);controls();
    }
    function read(){save();return {...P.copy(notes[0]),annotation_items:P.copy(notes.slice(1))};}
    function fill(s){notes=P.annotations(s);selected=0;choices();load();}
    $('plot-annotation-select').onchange=()=>{if(isBusy())return;save();selected=Number($('plot-annotation-select').value);load();onChange();};
    $('add-plot-annotation').onclick=()=>{
      if(isBusy())return;
      try{
        P.settings(read());if(notes.length>=4)throw Error('A plot holds at most four annotations.');
        const empty=notes.length===1&&!notes[0].annotation_enabled&&!notes[0].annotation_text;
        selected=empty?0:notes.length;
        const n={...P.noteDefaults,annotation_enabled:true,annotation_text:'New annotation',annotation_x:.1+selected*.2,annotation_y:.9-selected*.2};
        if(empty)notes[0]=n;else notes.push(n);choices();load();onChange();$('plot-annotation-text').focus();
      }catch(error){$('plot-export-error').textContent=error.message;}
    };
    $('remove-plot-annotation').onclick=()=>{
      if(isBusy())return;save();if(notes.length===1){notes=[P.copy(P.noteDefaults)];selected=0;}
      else{notes.splice(selected,1);selected=Math.min(selected,notes.length-1);}
      choices();load();onChange();
    };
    fill(P.defaults);return {read,fill,controls,index:()=>selected};
  }
  root.AurekaAnnotationList={create};
})(window);
