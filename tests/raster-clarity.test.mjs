import assert from 'node:assert/strict';
import {rasterDetailOpacity,RASTER_DETAIL_FULL,RASTER_DETAIL_GONE} from '../dist/raster-clarity.js';

const world=Object.freeze({x:50,y:-80,width:1536,height:1024}),image=Object.freeze({naturalWidth:1536,naturalHeight:1024});
const opacity=zoom=>rasterDetailOpacity(world,image,{zoom});
assert.equal(RASTER_DETAIL_FULL,1.25);assert.equal(RASTER_DETAIL_GONE,4);
for(const zoom of [.005,.25,1,1.25])assert.equal(opacity(zoom),1,'Native-sized and modestly magnified pixels must retain the original artwork');
assert.equal(opacity((RASTER_DETAIL_FULL+RASTER_DETAIL_GONE)/2),.5,'The shared smooth fade must have a predictable midpoint');
assert.equal(rasterDetailOpacity(world,image,{zoom:3},3),1,'A large sheet must retain its full art at the opening zoom');
assert.equal(rasterDetailOpacity(world,image,{zoom:256},3),0,'Opening coverage still allows a complete fade at deep zoom');
for(const zoom of [4,8,256,1e10])assert.equal(opacity(zoom),0,'Raster detail must disappear completely before source pixels become giant blocks');
let previous=1;
for(let n=0;n<=1000;n++){
  const value=opacity(.005+n*.01);
  assert(Number.isFinite(value)&&value>=0&&value<=1);
  assert(value<=previous+1e-12,'Increasing magnification must never bring lost raster detail back');previous=value;
}
const epsilon=1e-4;
assert(1-opacity(RASTER_DETAIL_FULL+epsilon)<epsilon*epsilon,'The fade must enter with a flat, continuous slope');
assert(opacity(RASTER_DETAIL_GONE-epsilon)<epsilon*epsilon,'The fade must end with a flat, continuous slope');
const bigger={naturalWidth:image.naturalWidth*2,naturalHeight:image.naturalHeight*2};
for(const zoom of [.5,1.25,2.1,4,6])assert.equal(rasterDetailOpacity(world,bigger,{zoom:zoom*2}),opacity(zoom),'Doubling genuine source resolution must double the usable zoom, independently of the canvas');
assert.equal(rasterDetailOpacity({width:200,height:800},{naturalWidth:200,naturalHeight:200},{zoom:.25}),1);
assert(rasterDetailOpacity({width:200,height:800},{naturalWidth:200,naturalHeight:200},{zoom:.5})<1,'The more stretched source axis must govern clarity');
assert.equal(rasterDetailOpacity({width:200,height:800},{naturalWidth:200,naturalHeight:200},{zoom:1}),0);
const reference=rasterDetailOpacity(world,image,{x:0,y:0,zoom:2.2,dpr:1});
for(const dpr of [1,2,4])assert.equal(rasterDetailOpacity({...world,x:1e10,y:-1e10},image,{x:-1e10,y:1e10,zoom:2.2,dpr}),reference,'Pan, placement, and device pixel ratio must not pretend a bitmap contains new detail');
for(const args of [[null,image,{zoom:1}],[world,null,{zoom:1}],[world,image,null],[{width:0,height:1},image,{zoom:1}],[world,{naturalWidth:0,naturalHeight:1024},{zoom:1}],[world,image,{zoom:NaN}],[world,image,{zoom:Infinity}],[world,image,{zoom:-1}]])assert.equal(rasterDetailOpacity(...args),0,'Unavailable or invalid image dimensions must fail quietly without invalid opacity');
console.log('Raster clarity checks passed: native CSS-pixel thresholds, smooth monotonic fade to zero, genuine-resolution scaling, worst-axis handling, pan/DPR independence, and invalid-input safety.');
