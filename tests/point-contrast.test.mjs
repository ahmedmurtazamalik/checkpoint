import assert from 'node:assert/strict';
import fs from 'node:fs';
import {getPointStyle,drawPointGlyph,pointGlowWidth,MAX_GLOW_WIDTH} from '../dist/point-style.js';
import {GPUPoints} from '../dist/gpu-points.js';
import {AtlasGlobeView} from '../dist/atlas-globe-view.js';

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
const litThemes=['skyrim','night-city','frontier','sheikah'];
const outlinedThemes=[...litThemes,'elden-ring','tsushima'];
for(const theme of outlinedThemes){
  const style=getPointStyle(theme),colors=palette(theme);
  assert.equal(style.opacity,1,`${theme} category centers must remain opaque`);
  assert(style.outlineWidth>0&&style.outlineWidth<1,`${theme} needs a thin separating edge`);
  assert.equal(new Set(colors).size,8,`${theme} must retain eight distinct category hues`);
  for(const color of colors){
    if(litThemes.includes(theme)){
      const channels=rgb(color);
      assert(Math.max(...channels)-Math.min(...channels)>.25,`${theme} ${color} needs visible color even on small dots`);
    }
    const center=luminance(color),edge=luminance(style.outline);
    for(let level=0;level<=255;level++){
      const byte=level.toString(16).padStart(2,'0'),backdrop=luminance(`#${byte}${byte}${byte}`);
      assert(Math.max(contrast(center,backdrop),contrast(edge,backdrop))>=3,`${theme} ${color} loses its center and edge on background luminance ${backdrop}`);
    }
  }
}

// The edge and glow must leave the center empty, even for dimmed squares.
const events=[],ctx={
  beginPath(){},arc(x,y,radius){events.push({kind:'arc',x,y,radius});},
  createRadialGradient(x,y,inner,cx,cy,outer){
    assert.equal(x,cx);assert.equal(y,cy);
    return {inner,outer,stops:[],addColorStop(offset,color){this.stops.push([offset,color]);}};
  },
  rect(x,y,width,height){assert.equal(width,height);events.push({kind:'square',radius:width/2});},
  fill(rule){events.push({kind:'fill',color:this.fillStyle,alpha:this.globalAlpha,rule});},
  fillRect(...args){events.push({kind:'rect',args,color:this.fillStyle,alpha:this.globalAlpha});},
};
for(const theme of outlinedThemes){
  events.length=0;const style=getPointStyle(theme);
  const square=theme==='night-city',core=.65*(square?.7:1)+style.radiusBoost,edge=core+style.outlineWidth;
  drawPointGlyph(ctx,{x:30,y:40,radius:.65,color:'#ffbb66',style,square,dimmed:true,opacity:.5});
  const radii=square?[edge,core]:[edge,core,core];
  const fills=events.filter(e=>e.kind==='fill'||e.kind==='rect');
  if(litThemes.includes(theme)){
    assert(core>.8&&style.glowWidth>0&&style.glowWidth<2);
    radii.unshift(edge+style.glowWidth,edge);
    const glow=fills.shift();
    assert.equal(glow.rule,'evenodd');assert.equal(glow.color,'#ffbb66');
    assert(glow.alpha>0&&glow.alpha<fills[0].alpha*.25);
  }
  assert.deepEqual(events.filter(e=>e.kind===(square?'square':'arc')).map(e=>e.radius),radii);
  if(square)assert.deepEqual(fills[1].args,[30-core,40-core,2*core,2*core]);
  assert.equal(fills[0].rule,'evenodd');
  assert.equal(fills[0].color,style.outline);assert.equal(fills[1].color,'#ffbb66');
  assert(fills.every(e=>e.alpha===style.dimmedOpacity*.5),'Reveal and selection dimming must combine');
}
{
  const style=getPointStyle('wasteland');assert.equal(style.outlineWidth,0);assert.equal(style.opacity,.9);assert.equal(style.dimmedOpacity,.58);
  assert.equal(style.glowWidth,0);assert.equal(style.radiusBoost,0);
  events.length=0;drawPointGlyph(ctx,{x:30,y:40,radius:2,color:'#112233',style,square:true});
  assert.deepEqual(events[0].args,[28.6,38.6,2.8,2.8]);
}

// Skyrim keeps the dark separation between the category color and the halo.
const skyrim=getPointStyle('skyrim');
let previousWidth=pointGlowWidth(skyrim,1);
assert.equal(previousWidth,skyrim.glowWidth);
for(const radius of [2,5,10,14]){
  events.length=0;
  const core=radius+skyrim.radiusBoost,edge=core+skyrim.outlineWidth;
  const width=pointGlowWidth(skyrim,core);
  assert(width>previousWidth&&width<=MAX_GLOW_WIDTH,'Skyrim glow should grow until capped');
  previousWidth=width;
  drawPointGlyph(ctx,{x:30,y:40,radius,color:'#d1afff',style:skyrim,dimmed:true,opacity:.5});
  const fills=events.filter(e=>e.kind==='fill');
  assert.equal(fills.length,3);
  const [halo,rim,center]=fills;
  assert.equal(halo.color.inner,edge);
  assert.equal(halo.color.outer,edge+width);
  assert.equal(halo.alpha,skyrim.dimmedOpacity*.5*skyrim.glowOpacity);
  assert.equal(rim.color,skyrim.outline);
  assert.equal(center.color,'#d1afff');
  assert.equal(center.alpha,skyrim.dimmedOpacity*.5);
}
assert.equal(pointGlowWidth(skyrim,100),MAX_GLOW_WIDTH);

const atlas=getPointStyle('atlas');
assert.equal(atlas.opacity,1);
assert(pointGlowWidth(atlas,1)>0&&pointGlowWidth(atlas,1)<2,'Keep the overview glow compact');
assert.equal(pointGlowWidth(atlas,100),MAX_GLOW_WIDTH,'Deep zoom must bound the halo');
for(const radius of [2,5,10]){
  events.length=0;
  drawPointGlyph(ctx,{x:30,y:40,radius,color:'#bc9cf0',style:atlas,dimmed:true,opacity:.5});
  const [halo,core,light]=events.filter(e=>e.kind==='fill');
  assert.equal(halo.color.inner,radius);
  assert.equal(halo.color.outer,radius+pointGlowWidth(atlas,radius));
  assert(halo.color.outer>radius*2,'A zoomed Atlas dot must retain a visible halo');
  assert.equal(halo.rule,'evenodd');
  assert.equal(halo.alpha,atlas.dimmedOpacity*.5*atlas.glowOpacity);
  assert.equal(core.color,'#bc9cf0');
  assert.equal(core.alpha,atlas.dimmedOpacity*.5);
  assert.equal(light.color.outer,radius);
}

// Theme changes must replace the GPU uniforms instead of leaving an edge or
// extra opacity behind when returning to an unchanged theme.
const uniforms=new Map(),attributes=new Map(),gl={viewport(){},clearColor(){},clear(){},useProgram(){},bindBuffer(){},enableVertexAttribArray(){},vertexAttribPointer(key,...args){attributes.set(key,args);},uniform1f(key,value){uniforms.set(key,value);},uniform2f(key,...value){uniforms.set(key,value);},uniform3f(key,...value){uniforms.set(key,value);},uniform4f(key,...value){uniforms.set(key,value);},uniform3fv(key,value){uniforms.set(key,value);},drawArrays(){}};
const gpu=Object.create(GPUPoints.prototype);
Object.assign(gpu,{available:true,canvas:{width:600,height:400},gl,attributes:{from:0,to:1,popularity:2,region:3,revealZoom:4,state:5,flight:6},uniforms:Object.fromEntries(['camera','viewport','zoom','radiusBounds','dpr','progress','entrance','entrancePattern','launchTransform','weight','selected','colors','selection','square','outline','outlineWidth','opacity','radiusBoost','glow'].map(name=>[name,name])),upload(){}});
const node={fromX:10,fromY:20,targetX:30,targetY:40,popularity:.5,region:2,visible:true,revealZoom:1.25};
gpu.setNodes([{...node,flight:{bendX:-12,bendY:6,delay:.25}},{...node,visible:false}]);
assert.deepEqual([...gpu.data],[10,20,30,40,.5,2,1.25,-12,6,.25,10,20,30,40,.5,2,-1,0,0,0]);
const drawOptions={camera:{x:0,y:0,zoom:.5},width:600,height:400,dpr:2,palette:{clusters:palette('tsushima'),selection:'#fff0a6'},selected:true};
const entranceOptions={...drawOptions,theme:'tsushima',entrance:true,progress:.4};
const entrancePattern=[-.6,1.35],launchTransform=[1.25,.8,-75,42];
assert.equal(gpu.draw({...entranceOptions,entrancePattern,launchTransform}),true);
assert.deepEqual(uniforms.get('launchTransform'),launchTransform,'WebGL must use the reframed launch positions');
assert.equal(uniforms.get('entrance'),1);
assert.equal(uniforms.get('progress'),.4);
assert.deepEqual(uniforms.get('entrancePattern'),entrancePattern,'An entrance must use the chosen shared curve');
assert.deepEqual(attributes.get(gpu.attributes.flight),[3,gl.FLOAT,false,40,28]);
assert.equal(gpu.draw(entranceOptions),true);
assert.deepEqual(uniforms.get('launchTransform'),[1,1,0,0],'A fresh entrance must clear the previous launch transform');
assert.deepEqual(uniforms.get('entrancePattern'),[1,0],'The default entrance must use a single arc');
for(const theme of [...outlinedThemes,'atlas','galaxy','wasteland']){
  assert.equal(gpu.draw({...drawOptions,theme}),true);
  const style=getPointStyle(theme);
  assert.equal(uniforms.get('entrance'),0,'Normal drawing must switch off the entrance path');
  assert.equal(uniforms.get('outlineWidth'),style.outlineWidth);
  assert.equal(uniforms.get('radiusBoost'),style.radiusBoost);
  assert.deepEqual(uniforms.get('glow'),[style.glowWidth,style.glowOpacity,style.glowScale]);
  assert.equal(uniforms.get('square'),Number(theme==='night-city'||theme==='wasteland'));
  assert.deepEqual(uniforms.get('outline'),rgb(style.outline));
  assert.deepEqual(uniforms.get('opacity'),[style.opacity,style.dimmedOpacity]);
}

// The globe uses a separate Canvas layer. All passes should batch by color
// and depth, and fade together near the horizon or when a game is selected.
const passes=[],globeCtx={
  save(){},restore(){},beginPath(){this.radii=[];},moveTo(){},
  arc(x,y,r){this.radii.push(r);},
  fill(){passes.push({blend:this.globalCompositeOperation,alpha:this.globalAlpha,radii:this.radii});},
};
const globe=Object.assign(Object.create(AtlasGlobeView.prototype),{ctx:globeCtx,amount:1,zoom:1});
const markers=[1,1,.5].map((opacity,x)=>({node,x,y:2,radius:1,opacity}));
for(const selectedId of [null,'other']){
  passes.length=0;
  globe.drawMarkers({palette:drawOptions.palette,selectedId},markers);
  const [center,limb,glow,limbGlow]=passes;
  assert.equal(passes.length,4,'Two depth batches should cost four fills');
  assert.deepEqual(center.radii,[1,1]);
  assert.equal(center.alpha,selectedId?atlas.dimmedOpacity:1);assert.equal(limb.alpha,center.alpha*.5);
  assert.equal(glow.blend,'lighter');assert(glow.alpha>0&&glow.alpha<center.alpha*.25);
  assert.equal(limbGlow.alpha,glow.alpha*.5);
  assert(glow.radii.every(r=>r>1&&r<3));
  assert.equal(globeCtx.globalCompositeOperation,'source-over','Selection rings must draw normally');
}
globe.zoom=40;
for(const selectedId of [null,'other']){
  passes.length=0;
  globe.drawMarkers({palette:drawOptions.palette,selectedId},markers.map(marker=>({...marker,radius:4})));
  const [outer,outerLimb,middle,,inner,,center,,light]=passes;
  assert.equal(passes.length,10,'Zoomed globe lighting must stay batched by depth');
  assert(outer.radii.every(r=>r>8),'Globe glow should grow with the projected dot');
  assert(outer.radii[0]>middle.radii[0]&&middle.radii[0]>inner.radii[0]);
  assert(outer.alpha<middle.alpha&&middle.alpha<inner.alpha,'The glow fades outwards');
  assert.equal(outerLimb.alpha,outer.alpha*.5);
  assert.equal(center.blend,'source-over');assert.deepEqual(center.radii,[4,4]);
  assert.equal(light.blend,'lighter');assert(light.radii[0]>4);
  assert.equal(outer.alpha,center.alpha*.045,'Selection dimming must apply to the entire halo');
}
console.log('Point contrast checks passed for category colors, Canvas and GPU glyphs, zoom fades and batched globe lighting.');
