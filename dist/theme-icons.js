// Native game emblems stay at screen size, independent of world zoom.
export const THEME_ICON_ASSETS=Object.freeze({
  atlas:'./theme-assets/icons/atlas-icons.png',
  'night-city':'./theme-assets/native-icons/cyberpunk-samurai.png',
  frontier:'./theme-assets/native-icons/rdr2-dead-eye.png',
  wasteland:'./theme-assets/native-icons/fallout-vault-boy.png',
  'elden-ring':'./theme-assets/native-icons/elden-ring-rune.png',
  sheikah:'./theme-assets/native-icons/sheikah-eye.png',
  skyrim:'./theme-assets/native-icons/skyrim-imperial-dragon.png',
  galaxy:'./theme-assets/icons/galaxy.svg',
  tsushima:'./theme-assets/icons/tsushima.svg',
  plain:'./theme-assets/icons/plain.svg',
});
export const THEME_ICON_LAYOUTS=Object.freeze(Object.fromEntries(Object.keys(THEME_ICON_ASSETS).map(theme=>[theme,theme==='atlas'?'sheet':'single'])));
export const THEME_POI_ASSETS=Object.freeze({skyrim:'./theme-assets/native-icons/skyrim-dragon-lair.png'});
export const THEME_PIN_OFFSET=42;
const SHADOW_PADDING=8;

function paintIcon(ctx,image,source,x,y,theme,selected){
  const {sx,sy,sw,sh,w,h}=source;
  ctx.save();
  ctx.globalAlpha=1;ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';
  ctx.filter=theme==='elden-ring'?'brightness(3)':'none';
  ctx.shadowColor='#000a';ctx.shadowBlur=selected?3:2;ctx.shadowOffsetY=1;
  ctx.drawImage(image,sx,sy,sw,sh,x-w/2,y-h/2,w,h);
  ctx.restore();
}

export class ThemeIcons{
  constructor({redraw=()=>{},imageFactory=()=>new Image(),canvasFactory=()=>typeof document==='undefined'?null:document.createElement('canvas')}={}){
    this.redraw=redraw;this.imageFactory=imageFactory;this.canvasFactory=canvasFactory;this.images=new Map();this.poiImages=new Map();this.theme=null;this.destroyed=false;
  }
  setTheme(theme){
    this.theme=theme;if(this.destroyed||!THEME_ICON_ASSETS[theme])return;
    const load=(cache,url)=>{
      if(!url||cache.has(theme))return;
      const image=this.imageFactory(),entry={image,status:'loading'};cache.set(theme,entry);image.decoding='async';
      image.onload=()=>{if(this.destroyed)return;entry.status=image.naturalWidth&&image.naturalHeight?'ready':'failed';if(this.theme===theme)this.redraw();};
      image.onerror=()=>{if(this.destroyed)return;entry.status='failed';if(this.theme===theme)this.redraw();};
      image.src=url;
    };
    load(this.images,THEME_ICON_ASSETS[theme]);load(this.poiImages,THEME_POI_ASSETS[theme]);
  }
  raster(entry,theme,source,cell,size,selected,dpr){
    if(entry.rasterDpr!==dpr){entry.rasterDpr=dpr;entry.rasters=new Map();}
    const key=`${cell}:${size}:${selected}`;
    if(!entry.rasters.has(key)){
      const canvas=this.canvasFactory();
      let raster=null;
      if(canvas){
        // Bake the source resampling, tint and shadow at the map's backing scale.
        const pixels=Math.ceil(size*dpr+SHADOW_PADDING*2*Math.max(1,dpr));
        canvas.width=canvas.height=pixels;
        const ctx=canvas.getContext?.('2d');
        if(ctx?.setTransform&&ctx.drawImage){
          ctx.setTransform(dpr,0,0,dpr,pixels/2,pixels/2);
          paintIcon(ctx,entry.image,source,0,0,theme,selected);
          raster={canvas,extent:pixels/dpr};
        }
      }
      entry.rasters.set(key,raster);
    }
    return entry.rasters.get(key);
  }
  draw(ctx,theme,x,y,size,variant=0,selected=false,dpr){
    const poi=!selected&&this.poiImages.get(theme),entry=poi?.status==='ready'?poi:this.images.get(theme);if(entry?.status!=='ready')return false;
    const image=entry.image,sheet=THEME_ICON_LAYOUTS[theme]==='sheet',cell=sheet?(selected?3:((variant%3)+3)%3):0;
    const sw=image.naturalWidth/(sheet?2:1),sh=image.naturalHeight/(sheet?2:1),scale=size/Math.max(sw,sh),w=sw*scale,h=sh*scale;
    const source={sx:cell%2*sw,sy:Math.floor(cell/2)*sh,sw,sh,w,h};
    const raster=Number.isFinite(dpr)&&dpr>0&&Number.isFinite(size)&&size>0?this.raster(entry,theme,source,cell,size,selected,dpr):null;
    if(!raster){paintIcon(ctx,image,source,x,y,theme,selected);return true;}
    const {canvas,extent}=raster;
    ctx.save();
    ctx.globalAlpha=1;ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='low';
    ctx.filter='none';ctx.shadowColor='transparent';
    ctx.drawImage(canvas,x-extent/2,y-extent/2,extent,extent);
    ctx.restore();return true;
  }
  destroy(){this.destroyed=true;for(const cache of [this.images,this.poiImages]){for(const {image} of cache.values()){image.onload=null;image.onerror=null;}cache.clear();}}
}

export const intersectsIcon=(a,b,pad=5)=>a.x<b.x+b.w+pad&&a.x+a.w>b.x-pad&&a.y<b.y+b.h+pad&&a.y+a.h>b.y-pad;

// Pins may be omitted when crowded; real game positions are never shifted.
export function placeThemeIcons(markers,toScreen,{width,height,obstacles=[],limit=24}={}){
  if(!Number.isFinite(limit)||limit<=0||!Number.isFinite(width)||!Number.isFinite(height))return [];
  const occupied=[...obstacles],placed=[];
  for(const marker of markers){
    if(!Number.isFinite(marker.x)||!Number.isFinite(marker.y)||(marker.purity??1)<.6)continue;
    const point=toScreen(marker.x,marker.y),size=marker.category?30:26;
    if(!Number.isFinite(point?.x)||!Number.isFinite(point?.y))continue;
    const y=point.y-THEME_PIN_OFFSET,rect={x:point.x-size/2,y:y-size/2,w:size,h:size};
    if(rect.x<12||rect.x+size>width-12||rect.y<83||rect.y+size>height-42||occupied.some(other=>intersectsIcon(rect,other)))continue;
    occupied.push(rect);placed.push({x:point.x,y,size,variant:marker.i??placed.length,rect,marker});if(placed.length>=limit)break;
  }
  return placed;
}
