// Image magnification is measured in CSS pixels per original source pixel.
// Canvas DPR affects the crisp overlay, not the amount of detail in a bitmap.
export const RASTER_DETAIL_FULL=1.25;
export const RASTER_DETAIL_GONE=4;

export function rasterDetailOpacity(world,image,camera){
  if(!world||!image||!camera)return 0;
  const values=[world.width,world.height,image.naturalWidth,image.naturalHeight,camera.zoom];
  if(values.some(n=>!Number.isFinite(n)||n<=0))return 0;
  const magnification=Math.max(camera.zoom*world.width/image.naturalWidth,camera.zoom*world.height/image.naturalHeight);
  if(magnification<=RASTER_DETAIL_FULL)return 1;
  if(magnification>=RASTER_DETAIL_GONE)return 0;
  const t=(magnification-RASTER_DETAIL_FULL)/(RASTER_DETAIL_GONE-RASTER_DETAIL_FULL);
  return 1-t*t*(3-2*t);
}
