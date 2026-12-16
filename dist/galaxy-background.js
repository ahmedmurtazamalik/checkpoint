// Keep the photographic texture and instrument markings below the live stars.
export const GALAXY_BACKGROUND_ASSET='./theme-assets/galaxy.webp';
const TAU=2*Math.PI;

function drawOrbits(ctx){
  const point=(r,t)=>[Math.cos(t)*r,Math.sin(t)*r*.728];
  const ellipse=(r,start,end,color,width=1)=>{
    ctx.beginPath();ctx.ellipse(0,0,r,r*.728,0,start,end);
    ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();
  };
  for(let i=1;i<=7;i++)ellipse(i*111,0,TAU,'#91cde62f');
  for(let i=0;i<16;i++){
    const angle=i/16*TAU;
    ctx.beginPath();ctx.moveTo(...point(100,angle));ctx.lineTo(...point(773,angle));
    ctx.strokeStyle=i%4?'#91cde61c':'#91cde642';ctx.stroke();
  }
  for(let i=0;i<12;i++){
    const a=i/12*TAU;
    ellipse(566,a+.012,a+TAU/12-.012,'#abdcff52',1.25);
    if(i%3===1)ellipse(570,a+.025,a+.12,'#adddff55',2);
  }
  for(let i=0;i<240;i++){
    const a=i/240*TAU;
    ctx.beginPath();ctx.moveTo(...point(556,a));
    ctx.lineTo(...point(i%10===0?541:i%5===0?546:551,a));
    ctx.strokeStyle=i%10===0?'#bdeaff94':'#90caff57';ctx.lineWidth=1;ctx.stroke();
  }
}

export class GalaxyBackground{
  constructor({redraw=()=>{},imageFactory=()=>new Image()}={}){
    this.redraw=redraw;this.imageFactory=imageFactory;
  }
  draw(ctx,map,rect){
    if(map.theme!=='galaxy'||!map.width||!map.height)return;
    if(!this.image){
      const image=this.image=this.imageFactory();
      image.decoding='async';
      image.onload=()=>{
        this.ready=true;
        this.key=null;
        if(map.theme==='galaxy')this.redraw();
      };
      image.onerror=()=>{
        // Retry a transient failure once, even if the camera is stationary.
        image.onerror=null;
        this.retryTimer=setTimeout(()=>{image.src=GALAXY_BACKGROUND_ASSET;},500);
      };
      image.src=GALAXY_BACKGROUND_ASSET;
    }
    // A streamed WebP exposes its dimensions before drawImage can paint it.
    // Wait for load so an empty chart never enters the offscreen cache.
    if(!this.ready)return;
    const {width:w,height:h}=map;
    const x=rect?(rect.left+rect.right)/2:w/2,y=rect?(rect.top+rect.bottom)/2:h/2;
    const scale=Math.min(map.dpr||1,1.5,Math.sqrt(3000000/(w*h)));
    const key=[w,h,scale,x,y].join(':');
    if(this.key!==key){
      const surface=this.canvas??=document.createElement('canvas');
      surface.width=Math.ceil(w*scale);surface.height=Math.ceil(h*scale);
      const c=surface.getContext('2d');
      c.scale(scale,scale);
      // The luminous core sits at (43.9%,49%) on the source plate.
      const aspect=this.image.naturalWidth/this.image.naturalHeight;
      const width=Math.max(x/.439,(w-x)/.561,aspect*y/.49,aspect*(h-y)/.51);
      c.drawImage(this.image,x-.439*width,y-.49*width/aspect,width,width/aspect);
      const k=Math.max(.3,Math.min(w/850,h/900));
      const haze=c.createRadialGradient(x,y,0,x,y,k*540);
      haze.addColorStop(0,'#070a18db');haze.addColorStop(.24,'#051029b4');
      haze.addColorStop(.58,'#03091555');haze.addColorStop(1,'#020b1b26');
      c.fillStyle=haze;c.fillRect(0,0,w,h);
      c.translate(x,y);c.scale(k,k);drawOrbits(c);
      this.key=key;
    }
    ctx.save();ctx.drawImage(this.canvas,0,0,w,h);
    const detail=Math.log2(map.camera.zoom/(map.overviewZoom||map.camera.zoom));
    ctx.globalAlpha=Math.max(0,Math.min(.62,detail*.23));
    ctx.fillStyle='#030c20';ctx.fillRect(0,0,w,h);ctx.restore();
  }
  destroy(){
    clearTimeout(this.retryTimer);
    if(this.image)this.image.onload=this.image.onerror=null;
    this.ready=false;
    this.canvas=this.image=this.key=null;
  }
}
