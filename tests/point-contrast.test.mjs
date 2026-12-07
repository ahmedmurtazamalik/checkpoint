import assert from 'node:assert/strict';
import fs from 'node:fs';
import {getPointStyle,drawPointGlyph} from '../dist/point-style.js';
import {GPUPoints} from '../dist/gpu-points.js';

const css=['styles.css','game-themes.css','classic-game-themes.css'].map(name=>fs.readFileSync(new URL(`../dist/${name}`,import.meta.url),'utf8')).join('\n');
const rgb=hex=>[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255);
const luminance=hex=>rgb(hex).reduce((sum,c,i)=>sum+[.2126,.7152,.0722][i]*(c<=.04045?c/12.92:((c+.055)/1.055)**2.4),0);
const contrast=(a,b)=>(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
function palette(theme){
  const rules=[...css.matchAll(new RegExp(`body\\[data-theme=${theme}\\]\\{([^}]+)\\}`,'g'))];
  return Array.from({length:8},(_,i)=>rules.flatMap(([,body])=>[...body.matchAll(new RegExp(`--map-cluster-${i}:(#[a-f\\d]{6})`,'g'))].map(([,color])=>color)).at(-1));
}

// Both land and ink lines appear under dots. Across the entire luminance range,
// either the colored center or its edge must retain at least 3:1 contrast.
for(const theme of ['frontier','elden-ring','hallownest']){
  const style=getPointStyle(theme),colors=palette(theme);
  assert.equal(style.opacity,1,`${theme} category centers must remain opaque`);
  assert(style.outlineWidth>0&&style.outlineWidth<1,`${theme} needs a thin separating edge`);
  assert.equal(new Set(colors).size,8,`${theme} must retain eight distinct category hues`);
  for(const color of colors){
    const center=luminance(color),edge=luminance(style.outline);
    for(let level=0;level<=255;level++){
      const byte=level.toString(16).padStart(2,'0'),backdrop=luminance(`#${byte}${byte}${byte}`);
      assert(Math.max(contrast(center,backdrop),contrast(edge,backdrop))>=3,`${theme} ${color} loses its center and edge on background luminance ${backdrop}`);
    }
  }
}

// Canvas must retain the logical dot radius and category/selection color, with
// a separate ring so dimmed centers never blend against the outline first.
const events=[],ctx={beginPath(){},arc(x,y,radius){events.push({kind:'arc',x,y,radius});},fill(rule){events.push({kind:'fill',color:this.fillStyle,alpha:this.globalAlpha,rule});},fillRect(...args){events.push({kind:'rect',args,color:this.fillStyle,alpha:this.globalAlpha});}};
for(const theme of ['frontier','elden-ring','hallownest']){
  events.length=0;const style=getPointStyle(theme);
  drawPointGlyph(ctx,{x:30,y:40,radius:.65,color:'#ffbb66',style,dimmed:true});
  assert.deepEqual(events.filter(e=>e.kind==='arc').map(e=>e.radius),[.65+style.outlineWidth,.65,.65]);
  const fills=events.filter(e=>e.kind==='fill');
  assert.equal(fills[0].rule,'evenodd','The outline must have an empty center');
  assert.equal(fills[0].color,style.outline);assert.equal(fills[1].color,'#ffbb66');
  assert(fills.every(e=>e.alpha===style.dimmedOpacity),'Both renderers must use the same dimming');
}
for(const theme of ['atlas','night-city','wasteland','sheikah','skyrim']){
  const style=getPointStyle(theme);assert.equal(style.outlineWidth,0);assert.equal(style.opacity,.9);assert.equal(style.dimmedOpacity,.58);
  events.length=0;drawPointGlyph(ctx,{x:30,y:40,radius:2,color:'#112233',style,square:theme==='night-city'||theme==='wasteland'});
  if(theme==='night-city'||theme==='wasteland')assert.deepEqual(events[0].args,[28.6,38.6,2.8,2.8]);
  else assert.equal(events.filter(e=>e.kind==='arc').length,1);
}

// Theme changes must replace the GPU uniforms instead of leaving an edge or
// extra opacity behind when returning to an unchanged theme.
const uniforms=new Map(),attributes=new Map(),gl={viewport(){},clearColor(){},clear(){},useProgram(){},bindBuffer(){},enableVertexAttribArray(){},vertexAttribPointer(key,...args){attributes.set(key,args);},uniform1f(key,value){uniforms.set(key,value);},uniform2f(key,...value){uniforms.set(key,value);},uniform3fv(key,value){uniforms.set(key,value);},drawArrays(){}};
const gpu=Object.create(GPUPoints.prototype);
Object.assign(gpu,{available:true,canvas:{width:600,height:400},gl,attributes:{from:0,to:1,popularity:2,region:3,visible:4,state:5,flight:6},uniforms:Object.fromEntries(['camera','viewport','zoom','radiusBounds','dpr','progress','entrance','entrancePattern','weight','selected','colors','selection','square','outline','outlineWidth','opacity'].map(name=>[name,name])),upload(){}});
const node={fromX:10,fromY:20,targetX:30,targetY:40,popularity:.5,region:2,visible:true};
gpu.setNodes([{...node,flight:{bendX:-12,bendY:6,delay:.25}},node]);
assert.deepEqual([...gpu.data],[10,20,30,40,.5,2,1,-12,6,.25,10,20,30,40,.5,2,1,0,0,0]);
const drawOptions={camera:{x:0,y:0,zoom:.5},width:600,height:400,dpr:2,palette:{clusters:palette('hallownest'),selection:'#fff0a6'},selected:true};
const entranceOptions={...drawOptions,theme:'hallownest',entrance:true,progress:.4};
const entrancePattern=[-.6,1.35];
assert.equal(gpu.draw({...entranceOptions,entrancePattern}),true);
assert.equal(uniforms.get('entrance'),1);
assert.equal(uniforms.get('progress'),.4);
assert.deepEqual(uniforms.get('entrancePattern'),entrancePattern,'An entrance must use the chosen shared curve');
assert.deepEqual(attributes.get(gpu.attributes.flight),[3,gl.FLOAT,false,40,28]);
assert.equal(gpu.draw(entranceOptions),true);
assert.deepEqual(uniforms.get('entrancePattern'),[1,0],'The default entrance must use a single arc');
for(const theme of ['frontier','elden-ring','hallownest','atlas','wasteland']){
  assert.equal(gpu.draw({...drawOptions,theme}),true);
  const style=getPointStyle(theme);
  assert.equal(uniforms.get('entrance'),0,'Normal drawing must switch off the entrance path');
  assert.equal(uniforms.get('outlineWidth'),style.outlineWidth);
  assert.deepEqual(uniforms.get('outline'),rgb(style.outline));
  assert.deepEqual(uniforms.get('opacity'),[style.opacity,style.dimmedOpacity]);
}
console.log('Point contrast checks passed: eight category hues remain visible over light and dark artwork, Canvas rings preserve color, and GPU flight paths and theme changes receive their drawing data.');
