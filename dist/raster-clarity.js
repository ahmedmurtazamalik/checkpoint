// Image magnification is measured in CSS pixels per original source pixel.
// Canvas DPR affects the crisp overlay, not the amount of detail in a bitmap.
export const RASTER_DETAIL_FULL=1.25;
export const RASTER_DETAIL_GONE=4;

export function rasterDetailOpacity(world,image,camera,overviewZoom){
  if(!world||!image||!camera)return 0;
  const values=[world.width,world.height,image.naturalWidth,image.naturalHeight,camera.zoom];
  if(values.some(n=>!Number.isFinite(n)||n<=0))return 0;
  const unitsPerPixel=Math.max(world.width/image.naturalWidth,world.height/image.naturalHeight);
  // Large background sheets can exceed native sampling at first render. In
  // that case keep the opening view intact and start fading as the user zooms.
  const samplingZoom=Number.isFinite(overviewZoom)&&overviewZoom>0?Math.min(unitsPerPixel,RASTER_DETAIL_FULL/overviewZoom):unitsPerPixel;
  const magnification=camera.zoom*samplingZoom;
  if(magnification<=RASTER_DETAIL_FULL)return 1;
  if(magnification>=RASTER_DETAIL_GONE)return 0;
  const t=(magnification-RASTER_DETAIL_FULL)/(RASTER_DETAIL_GONE-RASTER_DETAIL_FULL);
  return 1-t*t*(3-2*t);
}
