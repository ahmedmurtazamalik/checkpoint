// These illustrated sheets contain both light and dark details. A fine edge
// separates each category-colored center from the drawing directly beneath it.
const DEFAULT_POINT_STYLE=Object.freeze({
  outline:'#000000',outlineWidth:0,opacity:.9,dimmedOpacity:.58,
  radiusBoost:0,glowWidth:0,glowOpacity:0,glowScale:0,
});
const outlined=(outline,outlineWidth,options={})=>Object.freeze({
  ...DEFAULT_POINT_STYLE,outline,outlineWidth,opacity:1,dimmedOpacity:.74,...options,
});
const POINT_STYLES=Object.freeze({
  atlas:Object.freeze({...DEFAULT_POINT_STYLE,opacity:1,dimmedOpacity:.70,glowWidth:1.35,glowScale:1.65,glowOpacity:.48}),
  sheikah:outlined('#020812',.95,{radiusBoost:.34,glowWidth:1.45,glowOpacity:.20,dimmedOpacity:.82}),
  frontier:outlined('#fffbed',.78,{radiusBoost:.22,glowWidth:1.2,glowOpacity:.12}),
  skyrim:outlined('#050f19',.6,{radiusBoost:.2,glowWidth:1.5,glowScale:1.5,glowOpacity:.24,dimmedOpacity:.64}),
  'night-city':outlined('#020813',.55,{radiusBoost:.36,glowWidth:1.6,glowOpacity:.30,dimmedOpacity:.64}),
  'elden-ring':outlined('#131a17',.65),
  galaxy:Object.freeze({...DEFAULT_POINT_STYLE,opacity:1,dimmedOpacity:.7,radiusBoost:.22,glowWidth:2.5,glowScale:2.1,glowOpacity:.66}),
  tsushima:outlined('#fffbec',.55,{radiusBoost:.47}),
  plain:outlined('#000000',.8,{radiusBoost:.3,dimmedOpacity:.5}),
});

export function getPointStyle(theme){return POINT_STYLES[theme]||DEFAULT_POINT_STYLE;}

// Let the halo grow with the dot without expanding the hit target.
export const MAX_GLOW_WIDTH=16;
export function pointGlowWidth(style,radius){
  return Math.min(MAX_GLOW_WIDTH,Math.max(style.glowWidth,(radius-.5)*style.glowScale));
}

function fillRing(ctx,x,y,inner,outer,square){
  ctx.beginPath();
  if(square){
    ctx.rect(x-outer,y-outer,outer*2,outer*2);
    ctx.rect(x-inner,y-inner,inner*2,inner*2);
  }else{
    ctx.arc(x,y,outer,0,Math.PI*2);
    ctx.arc(x,y,inner,0,Math.PI*2,true);
  }
  ctx.fill('evenodd');
}

/** All radii and decorative widths are in CSS pixels. */
export function drawPointGlyph(ctx,{x,y,radius,color,style,square=false,dimmed=false,opacity=1}){
  const alpha=(dimmed?style.dimmedOpacity:style.opacity)*opacity;
  const core=radius*(square?.7:1)+style.radiusBoost;
  const edge=core+style.outlineWidth;
  if(style.glowScale&&core>1.5){
    const outer=edge+pointGlowWidth(style,core);
    const halo=ctx.createRadialGradient(x,y,edge,x,y,outer);
    halo.addColorStop(0,color);
    if(!style.outlineWidth)halo.addColorStop(.5,color+'40');
    halo.addColorStop(1,color+'00');
    ctx.fillStyle=halo;
    ctx.globalAlpha=alpha*style.glowOpacity;
    fillRing(ctx,x,y,edge,outer,false);
  }else if(style.glowWidth){
    // Tiny dots and fixed-width glows only need one translucent band.
    ctx.globalAlpha=alpha*style.glowOpacity*.5;
    ctx.fillStyle=color;
    fillRing(ctx,x,y,edge,edge+style.glowWidth,square);
  }
  ctx.globalAlpha=alpha;
  if(style.outlineWidth){
    ctx.fillStyle=style.outline;
    fillRing(ctx,x,y,core,edge,square);
  }
  ctx.fillStyle=color;
  if(square)ctx.fillRect(x-core,y-core,core*2,core*2);
  else{ctx.beginPath();ctx.arc(x,y,core,0,Math.PI*2);ctx.fill();}
  if(style.glowScale&&core>1.5&&!style.outlineWidth){
    const light=ctx.createRadialGradient(x,y,0,x,y,core);
    light.addColorStop(0,'#ffffff75');
    light.addColorStop(1,'#ffffff00');
    ctx.fillStyle=light;
    ctx.fill();
  }
}
