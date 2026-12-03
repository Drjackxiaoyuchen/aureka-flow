/* Unsaved geometry only. Saving uses the existing revision-bound gate editor. */
window.AurekaGateEditing = (() => {
  const G=window.AurekaGateDrawing;
  const clone=g=>g.kind==='polygon'?{kind:g.kind,vertices:g.vertices.map(p=>[...p])}:{kind:g.kind,bounds:[...g.bounds]};
  const isRange=g=>g.kind==='range'||(g.kind==='rectangle'&&g.bounds?.[2]===null&&g.bounds?.[3]===null);
  function valid(g) {
    if(g?.kind==='polygon')return Array.isArray(g.vertices)&&g.vertices.length<=1000&&g.vertices.every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite))&&G.validPolygon(g.vertices);
    if(!['range','rectangle','ellipse'].includes(g?.kind)||g.bounds?.length!==4)return false;
    const b=g.bounds;
    return b.slice(0,2).every(Number.isFinite)&&b[0]<b[1]&&Number.isFinite(b[1]-b[0])&&
      (isRange(g)?b[2]===null&&b[3]===null:(b.slice(2).every(Number.isFinite)&&b[2]<b[3]&&Number.isFinite(b[3]-b[2])));
  }
  function vertices(g) {
    if(g.kind==='polygon')return g.vertices.map(p=>[...p]);
    const b=g.bounds;
    return isRange(g)?[[b[0],0],[b[1],0]]:[[b[0],b[2]],[b[1],b[2]],[b[1],b[3]],[b[0],b[3]]];
  }
  function move(g,dx,dy) {
    const result=clone(g);
    if(g.kind==='polygon')result.vertices=result.vertices.map(p=>[p[0]+dx,p[1]+dy]);
    else result.bounds=result.bounds.map((v,i)=>v===null?null:v+(i<2?dx:dy));
    return result;
  }
  function resize(g,index,point) {
    const result=clone(g);
    if(g.kind==='polygon')result.vertices[index]=[...point];
    else if(isRange(g))result.bounds[index]=point[0];
    else {
      const opposite=vertices(g)[(index+2)%4];
      result.bounds=[Math.min(point[0],opposite[0]),Math.max(point[0],opposite[0]),Math.min(point[1],opposite[1]),Math.max(point[1],opposite[1])];
    }
    return result;
  }
  function create({plot,svg,onChange,canEdit=()=>true}) {
    let geometry=null,pointer=null;
    const layout=()=>plot._fullLayout;
    const point=event=>{const r=svg.getBoundingClientRect();return [event.clientX-r.left,event.clientY-r.top];};
    function sync() {
      const l=layout();if(!geometry||!l?.xaxis?.range||!l?.yaxis?.range){svg.innerHTML='';return;}
      const r=plot.getBoundingClientRect();svg.setAttribute('viewBox',`0 0 ${r.width} ${r.height}`);
      const x=l.xaxis,y=l.yaxis,range=isRange(geometry);
      const points=vertices(geometry).map(p=>G.pixels(l,p));
      if(range)for(const p of points)p[1]=y._offset+y._length/2;
      let shape;
      if(geometry.kind==='polygon')shape=`<path d="${points.map((p,i)=>`${i?'L':'M'} ${p[0]} ${p[1]}`).join(' ')} Z"/>`;
      else {
        const a=points[0],b=range?[points[1][0],y._offset+y._length]:points[2];
        const left=Math.min(a[0],b[0]),top=range?y._offset:Math.min(a[1],b[1]);
        const width=Math.abs(b[0]-a[0]),height=range?y._length:Math.abs(b[1]-a[1]);
        shape=geometry.kind==='ellipse'?`<ellipse cx="${left+width/2}" cy="${top+height/2}" rx="${width/2}" ry="${height/2}"/>`:
          `<rect x="${left}" y="${top}" width="${width}" height="${height}"/>`;
      }
      // Limit hit testing to the actual plot area; out-of-window geometry stays intact.
      svg.innerHTML=`<defs><clipPath id="gate-editor-clip"><rect x="${x._offset}" y="${y._offset}" width="${x._length}" height="${y._length}"/></clipPath></defs>`+
        `<g clip-path="url(#gate-editor-clip)"><g data-move="true" class="editable-gate">${shape}</g>`+
        points.map((p,i)=>`<circle class="gate-edit-handle" data-handle="${i}" cx="${p[0]}" cy="${p[1]}" r="6"/>`).join('')+'</g>';
    }
    function set(g){if(!valid(g))throw new Error('Plot editing needs finite, ordered bounds or a non-collinear polygon. Use the numeric editor for unbounded gates.');geometry=clone(g);sync();}
    function release(){const p=pointer;pointer=null;if(p&&svg.hasPointerCapture(p.id))svg.releasePointerCapture(p.id);}
    function cancelDrag(){if(!pointer)return;geometry=pointer.original;release();onChange(clone(geometry));sync();}
    svg.addEventListener('pointerdown',event=>{
      if(!geometry||event.button!==0||!canEdit())return;
      const l=layout(),p=point(event),x=l?.xaxis,y=l?.yaxis;
      if(!x||p[0]<x._offset||p[0]>x._offset+x._length||p[1]<y._offset||p[1]>y._offset+y._length)return;
      const target=event.target.closest?.('[data-handle], [data-move]');if(!target)return;
      const handle=target.getAttribute('data-handle');
      pointer={id:event.pointerId,start:G.coordinates(l,p),original:clone(geometry),index:handle===null?null:Number(handle)};
      event.preventDefault();svg.focus({preventScroll:true});svg.setPointerCapture(event.pointerId);
    });
    function update(event){
      if(!pointer||pointer.id!==event.pointerId||!canEdit())return;
      event.preventDefault();const p=G.coordinates(layout(),point(event)),before=pointer.original;
      const next=pointer.index===null?move(before,p[0]-pointer.start[0],isRange(before)?0:p[1]-pointer.start[1]):resize(before,pointer.index,p);
      if(valid(next)){geometry=next;onChange(clone(next));sync();}
    }
    svg.addEventListener('pointermove',update);
    svg.addEventListener('pointerup',event=>{if(pointer?.id!==event.pointerId)return;update(event);release();sync();});
    svg.addEventListener('pointercancel',cancelDrag);
    svg.addEventListener('lostpointercapture',cancelDrag);
    svg.addEventListener('keydown',event=>{if(event.key==='Escape'&&pointer){event.preventDefault();event.stopPropagation();cancelDrag();}});
    new ResizeObserver(sync).observe(plot);
    return {set,sync,clear(){release();geometry=null;svg.innerHTML='';},get geometry(){return geometry?clone(geometry):null;}};
  }
  return {create,valid,isRange,vertices,move,resize};
})();
