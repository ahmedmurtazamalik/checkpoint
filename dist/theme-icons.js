// Native game emblems stay at screen size, independent of world zoom.
export const THEME_ICON_ASSETS=Object.freeze({
  atlas:'./theme-assets/icons/atlas-icons.png',
  'night-city':'./theme-assets/native-icons/cyberpunk-samurai.png',
  frontier:'./theme-assets/native-icons/rdr2-dead-eye.png',
  wasteland:'./theme-assets/native-icons/fallout-vault-boy.png',
  'elden-ring':'./theme-assets/native-icons/elden-ring-rune.png',
  sheikah:'./theme-assets/native-icons/sheikah-eye.png',
  skyrim:'./theme-assets/native-icons/skyrim-imperial-dragon.png',
  hallownest:'./theme-assets/native-icons/hallownest-knight-map-pin.png',
});
export const THEME_ICON_LAYOUTS=Object.freeze(Object.fromEntries(Object.keys(THEME_ICON_ASSETS).map(theme=>[theme,theme==='atlas'?'sheet':'single'])));
export const THEME_POI_ASSETS=Object.freeze({skyrim:'./theme-assets/native-icons/skyrim-dragon-lair.png'});

export class ThemeIcons{
  constructor({redraw=()=>{},imageFactory=()=>new Image()}={}){this.redraw=redraw;this.imageFactory=imageFactory;this.images=new Map();this.poiImages=new Map();this.theme=null;this.destroyed=false;}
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
  draw(ctx,theme,x,y,size,variant=0,selected=false){
    const poi=!selected&&this.poiImages.get(theme),entry=poi?.status==='ready'?poi:this.images.get(theme);if(entry?.status!=='ready')return false;
    const image=entry.image,sheet=THEME_ICON_LAYOUTS[theme]==='sheet',cell=selected?3:((variant%3)+3)%3;
    const sw=image.naturalWidth/(sheet?2:1),sh=image.naturalHeight/(sheet?2:1),scale=size/Math.max(sw,sh),w=sw*scale,h=sh*scale;
    ctx.save();ctx.globalAlpha=1;ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality='high';ctx.filter=theme==='elden-ring'?'brightness(3)':'none';
    ctx.shadowColor='#000a';ctx.shadowBlur=selected?3:2;ctx.shadowOffsetY=1;
    ctx.drawImage(image,sheet?(cell%2)*sw:0,sheet?Math.floor(cell/2)*sh:0,sw,sh,x-w/2,y-h/2,w,h);ctx.restore();return true;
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
    const rect={x:point.x-size/2,y:point.y-42-size/2,w:size,h:size};
    if(rect.x<12||rect.x+size>width-12||rect.y<83||rect.y+size>height-42||occupied.some(other=>intersectsIcon(rect,other)))continue;
    occupied.push(rect);placed.push({x:point.x,y:point.y-42,size,variant:marker.i??placed.length,rect});if(placed.length>=limit)break;
  }
  return placed;
}
