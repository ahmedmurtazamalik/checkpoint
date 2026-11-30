// These illustrated sheets contain both light and dark details. A fine edge
// separates each category-colored center from the drawing directly beneath it.
const DEFAULT_POINT_STYLE=Object.freeze({outline:'#000000',outlineWidth:0,opacity:.9,dimmedOpacity:.58});
const POINT_STYLES=Object.freeze({
  frontier:Object.freeze({outline:'#fff1cf',outlineWidth:.55,opacity:1,dimmedOpacity:.74}),
  'elden-ring':Object.freeze({outline:'#131a17',outlineWidth:.65,opacity:1,dimmedOpacity:.74}),
  hallownest:Object.freeze({outline:'#02080f',outlineWidth:.65,opacity:1,dimmedOpacity:.74}),
});

export function getPointStyle(theme){return POINT_STYLES[theme]||DEFAULT_POINT_STYLE;}

/** Canvas fallback uses the same fill radius, edge and opacity as GPUPoints. */
export function drawPointGlyph(ctx,{x,y,radius,color,style,square=false,dimmed=false}){
  ctx.globalAlpha=dimmed?style.dimmedOpacity:style.opacity;
  if(style.outlineWidth){
    ctx.fillStyle=style.outline;
    ctx.beginPath();ctx.arc(x,y,radius+style.outlineWidth,0,Math.PI*2);ctx.arc(x,y,radius,0,Math.PI*2,true);ctx.fill('evenodd');
  }
  ctx.fillStyle=color;
  if(square)ctx.fillRect(x-radius*.7,y-radius*.7,radius*1.4,radius*1.4);
  else{ctx.beginPath();ctx.arc(x,y,radius,0,Math.PI*2);ctx.fill();}
}
