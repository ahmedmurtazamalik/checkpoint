import {pointRadiusBounds,POINT_REVEAL_FADE_START} from './spatial-index.js?v=5';
import {getPointStyle,MAX_GLOW_WIDTH} from './point-style.js?v=7';
export const ENTRANCE_FLIGHT_SPAN=.66;
const DEFAULT_ENTRANCE_PATTERN=[1,0];
const IDENTITY_LAUNCH_TRANSFORM=[1,1,0,0];
const POINT_FLOATS=10, FLOAT_BYTES=Float32Array.BYTES_PER_ELEMENT;
const POINT_ATTRIBUTES=[['from',2,0],['to',2,2],['popularity',1,4],['region',1,5],['revealZoom',1,6],['flight',3,7]];
const VERTEX=`
precision highp float;
attribute vec2 a_from;
attribute vec2 a_to;
attribute float a_popularity;
attribute float a_region;
attribute float a_revealZoom;
attribute float a_state;
attribute vec3 a_flight;
uniform vec2 u_camera;
uniform vec2 u_viewport;
uniform float u_zoom;
uniform vec2 u_radiusBounds;
uniform mediump float u_dpr;
uniform float u_progress;
uniform float u_entrance;
uniform vec2 u_entrancePattern;
uniform vec4 u_launchTransform;
uniform float u_weight;
uniform float u_selected;
uniform float u_radiusBoost;
uniform mediump float u_outlineWidth;
uniform mediump vec3 u_glow;
uniform vec2 u_opacity;
uniform mediump float u_square;
uniform vec3 u_colors[8];
uniform vec3 u_selection;
varying mediump vec4 v_color;
varying mediump float v_radius;
varying mediump float v_glowWidth;
void main(){
 float reveal=1.;
 if(a_revealZoom>0.&&a_state<.5)reveal=smoothstep(a_revealZoom*${POINT_REVEAL_FADE_START},a_revealZoom,u_zoom);
 if(a_revealZoom<0.||reveal<=0.||(u_entrance>.5&&u_progress<=a_flight.z)){
   gl_Position=vec4(2.,2.,0.,1.);
   gl_PointSize=1.;
   v_color=vec4(0.);
   v_radius=0.;
   v_glowWidth=0.;
   return;
 }
 float progress=u_progress;
 vec2 origin=a_from;
 vec2 bend=vec2(0.);
 if(u_entrance>.5){
   origin=origin*u_launchTransform.xy+u_launchTransform.zw;
   float t=clamp((progress-a_flight.z)/${ENTRANCE_FLIGHT_SPAN},0.,1.);
   progress=t*t*(3.-2.*t);
   float curve=u_entrancePattern.x+u_entrancePattern.y*(1.-2.*progress);
   bend=a_flight.xy*(4.*progress*(1.-progress)*curve);
 }
 vec2 screen=(mix(origin,a_to,progress)+bend-u_camera)*u_zoom+u_viewport*.5;
 gl_Position=vec4(screen/u_viewport*vec2(2.,-2.)+vec2(-1.,1.),0.,1.);
 float radius=clamp((.65+pow(max(0.,a_popularity),.8)*1.7*(.35+u_weight*1.1))*sqrt(u_zoom+.12),u_radiusBounds.x,u_radiusBounds.y);
 radius+=a_state>3.5?0.:a_state>2.5?.9:a_state>1.5?1.8:a_state>.5?.7:0.;
 radius=radius*(u_square>.5?.7:1.)+u_radiusBoost;
 v_glowWidth=min(${MAX_GLOW_WIDTH}.,max(u_glow.x,(radius-.5)*u_glow.z));
 gl_PointSize=max(1.,(radius+u_outlineWidth+v_glowWidth)*2.*u_dpr);
 vec3 color=u_colors[0];
 for(int i=0;i<8;i++){if(abs(a_region-float(i))<.5)color=u_colors[i];}
 if(a_state>1.5&&a_state<2.5)color=u_selection;
 v_color=vec4(color,reveal*(u_selected>.5&&(a_state<.5||a_state>3.5)?u_opacity.y:u_opacity.x));
 v_radius=radius;
}`;
const FRAGMENT=`
precision mediump float;
varying mediump vec4 v_color;
varying mediump float v_radius;
varying mediump float v_glowWidth;
uniform mediump float u_square;
uniform mediump float u_outlineWidth;
uniform mediump vec3 u_glow;
uniform mediump float u_dpr;
uniform vec3 u_outline;
void main(){
 vec2 p=gl_PointCoord*2.-1.;
 float d=u_square>.5?max(abs(p.x),abs(p.y)):length(p);
 float alpha=1.-smoothstep(.72,1.,d);
 vec3 color=v_color.rgb;
 if(u_glow.z>0.&&u_outlineWidth==0.){
   float radial=d*(v_radius+v_glowWidth);
   float offset=radial-v_radius;
   float aa=.5/u_dpr;
   float falloff=1.-clamp(offset/v_glowWidth,0.,1.);
   alpha=mix(1.,u_glow.y*falloff*falloff,smoothstep(-aa,aa,offset));
   color=mix(color,vec3(1.),.46*(1.-smoothstep(0.,v_radius,radial)));
 }else if(u_glow.x>0.){
   float edge=v_radius+u_outlineWidth;
   float distanceFromEdge=d*(edge+v_glowWidth)-edge;
   float aa=.5/u_dpr;
   float center=1.-smoothstep(-aa,aa,distanceFromEdge+u_outlineWidth);
   float rim=1.-smoothstep(-aa,aa,distanceFromEdge);
   float glow=u_glow.y*(1.-smoothstep(0.,v_glowWidth,distanceFromEdge));
   alpha=mix(glow,1.,rim);
   color=mix(color,u_outline,(1.-center)*rim/max(alpha,.001));
 }else if(u_outlineWidth>0.){
   float outerRadius=v_radius+u_outlineWidth;
   float radialDistance=d*outerRadius;
   color=mix(color,u_outline,smoothstep(v_radius-.15,v_radius+.15,radialDistance));
   alpha=1.-smoothstep(outerRadius-.4/u_dpr,outerRadius,radialDistance);
 }
 if(alpha<.01)discard;
 gl_FragColor=vec4(color,v_color.a*alpha);
}`;
function colorRGB(css){
  const match=/^#([a-f\d]{3}|[a-f\d]{6})$/i.exec(css);
  if(match){let hex=match[1];if(hex.length===3)hex=hex.split('').map(c=>c+c).join('');return [0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)/255);}
  const values=css.match(/[\d.]+/g);return values?.length>=3?values.slice(0,3).map(Number).map(n=>n/255):[.4,.6,.5];
}
/** GPU owns only point glyphs; terrain, text, paths and interactions remain on Canvas 2D. */
export class GPUPoints {
  constructor(canvas,{onAvailability=()=>{}}={}){
    this.canvas=canvas;this.onAvailability=onAvailability;this.available=false;this.data=null;this.states=new Float32Array();
    this.contextLost=e=>{e.preventDefault();this.available=false;this.onAvailability(false);};
    this.contextRestored=()=>{this.initialize();if(this.data)this.upload(this.data);this.onAvailability(this.available);};
    canvas.addEventListener('webglcontextlost',this.contextLost);canvas.addEventListener('webglcontextrestored',this.contextRestored);
    this.initialize();
  }
  initialize(){
    try{
      const gl=this.gl=this.canvas.getContext('webgl',{alpha:true,antialias:false,premultipliedAlpha:true,preserveDrawingBuffer:false,depth:false,stencil:false,powerPreference:'low-power'});
      if(!gl)return;
      const compile=(type,source)=>{const shader=gl.createShader(type);gl.shaderSource(shader,source);gl.compileShader(shader);if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw new Error(gl.getShaderInfoLog(shader));return shader;};
      const program=this.program=gl.createProgram();const vertex=compile(gl.VERTEX_SHADER,VERTEX),fragment=compile(gl.FRAGMENT_SHADER,FRAGMENT);
      gl.attachShader(program,vertex);gl.attachShader(program,fragment);gl.linkProgram(program);gl.deleteShader(vertex);gl.deleteShader(fragment);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));
      this.attributes=Object.fromEntries([...POINT_ATTRIBUTES.map(([key])=>key),'state'].map(k=>[k,gl.getAttribLocation(program,`a_${k}`)]));
      this.uniforms=Object.fromEntries(['camera','viewport','zoom','radiusBounds','dpr','progress','entrance','entrancePattern','launchTransform','weight','selected','colors','selection','square','outline','outlineWidth','opacity','radiusBoost','glow'].map(k=>[k,gl.getUniformLocation(program,`u_${k}${k==='colors'?'[0]':''}`)]));
      this.buffer=gl.createBuffer();this.stateBuffer=gl.createBuffer();gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);this.available=true;
    }catch(error){console.warn('GPU map unavailable; using Canvas rendering.',error);this.available=false;}
  }
  setNodes(nodes){
    this.count=nodes.length;this.data=new Float32Array(nodes.length*POINT_FLOATS);this.states=new Float32Array(nodes.length);this.stateIndices=[];
    this.updateNodes(nodes);
  }
  updateNodes(nodes){
    if(!this.data)return;
    for(let i=0;i<nodes.length;i++){
      const n=nodes[i],j=i*POINT_FLOATS;
      this.data[j]=n.fromX;this.data[j+1]=n.fromY;
      this.data[j+2]=n.targetX;this.data[j+3]=n.targetY;
      this.data[j+4]=n.popularity;this.data[j+5]=n.region;this.data[j+6]=n.visible?(n.revealZoom??0):-1;
      this.data[j+7]=n.flight?.bendX??0;this.data[j+8]=n.flight?.bendY??0;this.data[j+9]=n.flight?.delay??0;
    }
    this.upload(this.data);
  }
  upload(data){
    if(!this.available)return;const gl=this.gl;
    gl.bindBuffer(gl.ARRAY_BUFFER,this.buffer);gl.bufferData(gl.ARRAY_BUFFER,data,gl.DYNAMIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.stateBuffer);gl.bufferData(gl.ARRAY_BUFFER,this.states,gl.DYNAMIC_DRAW);
  }
  setStates(entries){
    const old=this.stateIndices||[];const changed=new Set([...old,...entries.map(e=>e[0])]);
    for(const i of old)this.states[i]=0;for(const [i,state] of entries)this.states[i]=state;this.stateIndices=entries.map(e=>e[0]);
    if(this.available){const gl=this.gl;gl.bindBuffer(gl.ARRAY_BUFFER,this.stateBuffer);for(const i of changed)gl.bufferSubData(gl.ARRAY_BUFFER,i*4,this.states.subarray(i,i+1));}
  }
  draw({camera,width,height,dpr,palette,theme,progress=1,entrance=false,entrancePattern=DEFAULT_ENTRANCE_PATTERN,launchTransform=IDENTITY_LAUNCH_TRANSFORM,weight=.58,selected=false}){
    if(!this.available||!this.data)return false;
    const gl=this.gl,u=this.uniforms;gl.viewport(0,0,this.canvas.width,this.canvas.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.useProgram(this.program);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.buffer);
    for(const [key,size,offset] of POINT_ATTRIBUTES){const a=this.attributes[key];gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,size,gl.FLOAT,false,POINT_FLOATS*FLOAT_BYTES,offset*FLOAT_BYTES);}
    gl.bindBuffer(gl.ARRAY_BUFFER,this.stateBuffer);gl.enableVertexAttribArray(this.attributes.state);gl.vertexAttribPointer(this.attributes.state,1,gl.FLOAT,false,0,0);
    gl.uniform2f(u.camera,camera.x,camera.y);gl.uniform2f(u.viewport,width,height);gl.uniform1f(u.zoom,camera.zoom);gl.uniform1f(u.dpr,dpr);gl.uniform1f(u.progress,progress);gl.uniform1f(u.weight,weight);gl.uniform1f(u.selected,selected?1:0);
    gl.uniform1f(u.entrance,entrance?1:0);
    if(entrance){
      gl.uniform2f(u.entrancePattern,...entrancePattern);
      gl.uniform4f(u.launchTransform,...launchTransform);
    }
    gl.uniform2f(u.radiusBounds,...pointRadiusBounds(camera.zoom));
    const style=getPointStyle(theme);
    gl.uniform1f(u.radiusBoost,style.radiusBoost);gl.uniform3f(u.glow,style.glowWidth,style.glowOpacity,style.glowScale);
    gl.uniform3fv(u.outline,colorRGB(style.outline));gl.uniform1f(u.outlineWidth,style.outlineWidth);gl.uniform2f(u.opacity,style.opacity,style.dimmedOpacity);
    gl.uniform3fv(u.colors,palette.clusters.flatMap(colorRGB));gl.uniform3fv(u.selection,colorRGB(palette.selection));gl.uniform1f(u.square,theme==='night-city'||theme==='wasteland'||theme==='plain'?1:0);
    gl.drawArrays(gl.POINTS,0,this.count);return true;
  }
  destroy(){
    this.canvas.removeEventListener('webglcontextlost',this.contextLost);this.canvas.removeEventListener('webglcontextrestored',this.contextRestored);
    if(this.available){this.gl.deleteBuffer(this.buffer);this.gl.deleteBuffer(this.stateBuffer);this.gl.deleteProgram(this.program);}this.canvas.remove();
  }
}
