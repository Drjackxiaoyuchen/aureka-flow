/* A single figure callout in normalized plot-area coordinates; never detector units. */
(function(root){
  'use strict';
  const clamp=n=>Math.max(0,Math.min(1,n));
  const anchors=(x,y)=>({xanchor:x<.34?'left':x>.66?'right':'center',yanchor:y>=.5?'top':'bottom'});
  function move(start,dx,dy,box){
    if(!(box.width>0&&box.height>0))throw Error('The annotation preview is not ready.');
    return {x:clamp(start.x+dx/box.width),y:clamp(start.y-dy/box.height)};
  }
  function create({label,geometry,read,onChange,canMove}){
    let drag=null;
    const valid=s=>s.enabled&&!!s.text.trim()&&[s.x,s.y].every(n=>Number.isFinite(n)&&n>=0&&n<=1);
    function update(){
      const s=read(),b=geometry(),a=anchors(s.x,s.y);
      label.hidden=!valid(s);label.disabled=!canMove()||!valid(s);label.textContent=s.text;
      label.style.left=(b.left+s.x*b.width)+'px';label.style.top=(b.top+(1-s.y)*b.height)+'px';
      label.style.transform=`translate(${a.xanchor==='left'?0:a.xanchor==='right'?-100:-50}%,${a.yanchor==='top'?0:-100}%)`;
    }
    function change(position){onChange({x:Number(position.x.toFixed(4)),y:Number(position.y.toFixed(4))});update();}
    label.addEventListener('pointerdown',e=>{
      if(e.button!==0||!canMove()||!valid(read()))return;
      const s=read();drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:{x:s.x,y:s.y}};
      label.focus?.({preventScroll:true});label.setPointerCapture?.(e.pointerId);e.preventDefault();
    });
    label.addEventListener('pointermove',e=>{
      if(!drag||e.pointerId!==drag.id||!canMove())return;
      change(move(drag.start,e.clientX-drag.x,e.clientY-drag.y,geometry()));
    });
    label.addEventListener('pointerup',e=>{if(drag&&e.pointerId===drag.id)drag=null;});
    label.addEventListener('pointercancel',()=>{if(drag){const start=drag.start;drag=null;change(start);}});
    label.addEventListener('keydown',e=>{
      if(!canMove()||!valid(read()))return;
      if(e.key==='Escape'&&drag){const start=drag.start;drag=null;change(start);e.preventDefault();return;}
      const deltas={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]},d=deltas[e.key];
      if(d){const s=read(),step=e.shiftKey ? .1 : .01;change({x:clamp(s.x+d[0]*step),y:clamp(s.y+d[1]*step)});e.preventDefault();}
    });
    return {update,cancel(){if(drag){const start=drag.start;drag=null;change(start);}}};
  }
  root.AurekaAnnotationPosition={anchors,move,create};
})(window);
