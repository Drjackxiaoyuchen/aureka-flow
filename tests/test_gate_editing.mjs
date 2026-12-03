import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const context={window:{},ResizeObserver:class{constructor(fn){this.fn=fn;}observe(){this.fn();}}};
for(const f of ['gating.js','gate-editing.js'])vm.runInNewContext(fs.readFileSync('aureka_flow/static/'+f,'utf8'),context);
const E=context.window.AurekaGateEditing,plain=x=>JSON.parse(JSON.stringify(x));
const box={kind:'rectangle',bounds:[30,70,-20,20]},triangle={kind:'polygon',vertices:[[20,-10],[60,-10],[20,30]]};
assert.ok(E.valid(box));assert.ok(E.valid(triangle));
for(const bad of [null,{kind:'boolean'}, {...box,bounds:[null,70,-20,20]}, {...box,bounds:[70,30,-20,20]},
  {kind:'range',bounds:[0,2,0,2]},{kind:'polygon',vertices:[[1,1],[2,2],[3,3]]},{kind:'polygon',vertices:[null]}])assert.equal(E.valid(bad),false);
assert.deepEqual(plain(E.move(triangle,10,-5)),{kind:'polygon',vertices:[[30,-15],[70,-15],[30,25]]});
const layout={xaxis:{_offset:100,_length:400,range:[10,110]},yaxis:{_offset:50,_length:200,range:[-50,50]}};
function canvas(){return {style:{},handlers:{},capture:new Set(),innerHTML:'',
  getBoundingClientRect:()=>({left:0,top:0,width:600,height:300}),setAttribute(){},focus(){},
  addEventListener(name,fn){this.handlers[name]=fn;},setPointerCapture(id){this.capture.add(id);},
  hasPointerCapture(id){return this.capture.has(id);},releasePointerCapture(id){this.capture.delete(id);}};}
function target(index=null){return {closest(){return {getAttribute:()=>index===null?null:String(index)};}};}
function event(x,y,index=null,extra={}){return {clientX:x,clientY:y,button:0,pointerId:1,target:target(index),preventDefault(){},...extra};}
const svg=canvas(),plot={_fullLayout:layout,getBoundingClientRect:svg.getBoundingClientRect};
let change,enabled=true;
const editor=E.create({plot,svg,onChange:g=>change=plain(g),canEdit:()=>enabled});
editor.set(box);
assert.match(svg.innerHTML,/data-handle="3"/);assert.match(svg.innerHTML,/clipPath/);
// Body movement preserves width/height and never mutates the saved input object.
svg.handlers.pointerdown(event(260,150));svg.handlers.pointermove(event(300,130));svg.handlers.pointerup(event(300,130));
assert.deepEqual(change,{kind:'rectangle',bounds:[40,80,-10,30]});assert.deepEqual(box.bounds,[30,70,-20,20]);
const copy=editor.geometry;copy.bounds[0]=99;assert.equal(editor.geometry.bounds[0],40);
// Each corner is tied to its opposite original corner, including a crossing drag.
editor.set(box);svg.handlers.pointerdown(event(180,190,0));svg.handlers.pointerup(event(220,180,0));
assert.deepEqual(change,{kind:'rectangle',bounds:[40,70,-15,20]});
editor.set({...box,kind:'ellipse'});svg.handlers.pointerdown(event(340,110,2));svg.handlers.pointerup(event(380,90,2));
assert.deepEqual(change,{kind:'ellipse',bounds:[30,80,-20,30]});assert.match(svg.innerHTML,/<ellipse/);
editor.set(box);svg.handlers.pointerdown(event(180,190,0));svg.handlers.pointerup(event(380,90,0));
assert.deepEqual(change.bounds,[70,80,20,30]);
// Range gestures retain null Y boundaries. Counts never become gate dimensions.
const range={kind:'range',bounds:[20,80,null,null]};editor.set(range);
svg.handlers.pointerdown(event(260,150));svg.handlers.pointerup(event(300,80));
assert.deepEqual(change,{kind:'range',bounds:[30,90,null,null]});
editor.set(range);svg.handlers.pointerdown(event(140,150,0));svg.handlers.pointerup(event(180,220,0));
assert.deepEqual(change.bounds,[30,80,null,null]);
// A vertex gesture changes just that vertex; cancellation restores the last draft.
editor.set(triangle);svg.handlers.pointerdown(event(140,90,2));svg.handlers.pointerup(event(180,70,2));
assert.deepEqual(change.vertices,[[20,-10],[60,-10],[30,40]]);
const draft=plain(editor.geometry);
svg.handlers.pointerdown(event(200,140));svg.handlers.pointermove(event(240,120));svg.handlers.pointercancel();
assert.deepEqual(change,draft);assert.equal(svg.capture.size,0);
svg.handlers.pointerdown(event(200,140));svg.handlers.pointermove(event(240,120));
let escaped=false;svg.handlers.keydown({key:'Escape',preventDefault(){},stopPropagation(){escaped=true;}});
assert.equal(escaped,true);assert.deepEqual(change,draft);
// Busy/right-click/unrelated pointer events cannot change a draft.
enabled=false;svg.handlers.pointerdown(event(200,140));svg.handlers.pointerup(event(240,120));assert.deepEqual(plain(editor.geometry),draft);
enabled=true;svg.handlers.pointerdown(event(200,140,null,{button:2}));assert.equal(svg.capture.size,0);
svg.handlers.pointerdown(event(200,140));svg.handlers.pointermove(event(240,120,null,{pointerId:99}));assert.deepEqual(plain(editor.geometry),draft);svg.handlers.pointercancel();
// Transformed/zoomed coordinates map independently of the full data's raw units.
plot._fullLayout={xaxis:{_offset:100,_length:400,range:[.2,.8]},yaxis:{_offset:50,_length:200,range:[-.1,.9]}};
editor.set({kind:'rectangle',bounds:[.35,.65,.2,.6]});
svg.handlers.pointerdown(event(300,150));svg.handlers.pointerup(event(340,130));
for(const [i,expected] of [.41,.71,.3,.7].entries())assert.ok(Math.abs(change.bounds[i]-expected)<1e-12);
assert.throws(()=>editor.set({...box,bounds:[null,70,-20,20]}),/unbounded/);
editor.clear();assert.equal(editor.geometry,null);assert.equal(svg.innerHTML,'');
console.log('Saved-gate editing checks passed: moves, corners, ellipse, range, vertices, cancellation, isolation, busy guards and transformed coordinates.');
