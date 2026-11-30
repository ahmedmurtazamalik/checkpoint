import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {inflateSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';
import {THEME_COPY} from '../dist/theme-copy.js';
import {RASTER_THEMES,RASTER_ASSETS,AMBIENCE_ASSETS,ThemeCartography} from '../dist/theme-cartography.js';
import {CLASSIC_THEMES,ClassicCartography} from '../dist/classic-cartography.js';
import * as themeIconModule from '../dist/theme-icons.js';
const {ThemeIcons,THEME_ICON_ASSETS,THEME_ICON_LAYOUTS,THEME_POI_ASSETS={}}=themeIconModule;

const root=fileURLToPath(new URL('../',import.meta.url));
const source=path.join(root,'dist'),client=path.join(source,'client');
const read=(base,name)=>fs.readFileSync(path.join(base,name));
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const localPath=(base,url)=>{
  assert(!/^(?:[a-z]+:|\/\/)/i.test(url),`Theme asset must be hosted locally: ${url}`);
  const filename=path.resolve(base,url.split(/[?#]/)[0]);
  assert(filename.startsWith(base+path.sep),`Theme URL escapes its deployment: ${url}`);
  return filename;
};
const copied=name=>{
  const original=read(source,name),compiled=read(client,name);
  assert.equal(sha(compiled),sha(original),`Production copy is missing or stale: ${name}`);
  return original;
};

// A valid stylesheet must point to complete, licensed local font software.
const css=copied('theme-fonts.css').toString();
const fontSources=JSON.parse(copied('fonts/sources.json'));
const fontDocs=copied('fonts/README.md').toString();
const licensedFamilies=new Set(fontSources.map(entry=>entry.family));
const listedFonts=new Map();
for(const entry of fontSources){
  assert.equal(entry.license,'SIL Open Font License 1.1',entry.family);
  assert.equal(new URL(entry.license_source).protocol,'https:');
  assert.equal(new URL(entry.stylesheet_source).protocol,'https:');
  const slug=path.basename(path.dirname(new URL(entry.license_source).pathname));
  const license=copied(`fonts/${slug}-OFL.txt`).toString();
  assert.match(license,/SIL OPEN FONT LICENSE Version 1\.1/i,`${entry.family} license text`);
  assert.match(license,/copyright/i,`${entry.family} copyright notice`);
  assert(fontDocs.includes(entry.family),`${entry.family} must have documented attribution`);
  for(const asset of entry.assets){
    assert.equal(new URL(asset.source).protocol,'https:');
    const bytes=copied(`fonts/${asset.file}`);
    assert.equal(bytes.subarray(0,4).toString(),'wOF2',`${asset.file} is a WOFF2 font`);
    assert.equal(bytes.length,asset.bytes,`${asset.file} recorded length`);
    assert.equal(sha(bytes),asset.sha256,`${asset.file} upstream integrity`);
    listedFonts.set(`fonts/${asset.file}`,entry.family);
  }
}
const rules=[...css.replace(/\/\*[\s\S]*?\*\//g,'').matchAll(/([^{}]+)\{([^{}]*)\}/g)];
const faces=rules.filter(([,selector])=>selector.trim()==='@font-face');
assert(faces.length>0,'Theme typography needs local @font-face declarations');
for(const [,,declarations] of faces){
  const family=/font-family:\s*['"]([^'"]+)['"]/.exec(declarations)?.[1];
  assert(licensedFamilies.has(family),`Unlicensed or undocumented font face: ${family}`);
  const urls=[...declarations.matchAll(/url\(([^)]+)\)/g)].map(([,url])=>url.replace(/^['"]|['"]$/g,''));
  assert(urls.length>0,`${family} requires a font source`);
  for(const url of urls){
    const relative=path.relative(source,localPath(source,url));
    assert.equal(listedFonts.get(relative),family,`${url} must be covered by its family's source/license record`);
  }
}
for(const theme of Object.keys(THEME_COPY)){
  const bodyRule=rules.find(([,selector])=>selector.split(',').some(part=>part.replace(/['"]/g,'').trim()===`body[data-theme=${theme}]`));
  assert(bodyRule,`${theme} needs a font assignment`);
  for(const variable of ['--font-ui','--font-display']){
    const family=new RegExp(`${variable}:\\s*['"]([^'"]+)['"]`).exec(bodyRule[2])?.[1];
    assert(licensedFamilies.has(family),`${theme} ${variable} must use a bundled licensed family`);
  }
}
assert.equal(Object.keys(THEME_COPY).length,8,'All eight map themes need typography');

// Exercise both image loaders' actual requests, then verify the shipped files.
const requested=[];let loadingTheme;
const imageFactory=()=>({set src(url){requested.push({theme:loadingTheme,url});}});
const terrain=new ThemeCartography({imageFactory});
assert.deepEqual([...RASTER_THEMES].sort(),['elden-ring','sheikah','skyrim','hallownest','frontier'].sort(),'Illustrated map themes must expose all five backgrounds for packaging checks');
assert.deepEqual(Object.keys(AMBIENCE_ASSETS),['hallownest'],'Only Hallownest should request a separate native background');
assert.match(AMBIENCE_ASSETS.hallownest,/\/hallownest-greenpath\.png$/);
for(const theme of RASTER_THEMES){
  loadingTheme=theme;const start=requested.length;terrain.setTheme(theme);
  assert.deepEqual(requested.slice(start).map(asset=>asset.url).sort(),[RASTER_ASSETS[theme],AMBIENCE_ASSETS[theme]].filter(Boolean).sort(),`${theme} must request its own map and any declared ambience`);
}
assert.equal(requested.length,6,'Selecting Hallownest must download only its main map and one native background');
loadingTheme='hallownest';terrain.setTheme(loadingTheme);
const pendingScene={theme:loadingTheme,camera:{x:0,y:0,zoom:1}};
for(const [width,height] of [[1440,900],[390,844],[320,568],[1874,921],[900,900]]){
  assert.equal(terrain.drawBackground({}, {...pendingScene,width,height}),false,'Loading background images must not be drawn');
  assert.equal(requested.length,6,'Every viewport orientation must reuse the same native background request');
}
assert.equal(terrain.ambienceImages.size,1,'Only one native environment image should be cached');
const city=new ClassicCartography({imageFactory});
city.setBaseline([{x:-100,y:-100,region:0},{x:100,y:100,region:1}]);
for(const theme of CLASSIC_THEMES){loadingTheme=theme;city.setTheme(theme);}
assert.equal(requested.length,7,'Package six registered maps plus the one native Hallownest background');
assert(requested.some(asset=>asset.theme==='night-city'&&/\/night-city-map\.png$/.test(asset.url)),'Night City must load its generated map image');
assert(requested.some(asset=>asset.theme==='hallownest'&&/\/hallownest-map\.png$/.test(asset.url)),'Hallownest must load the actual map-style asset rather than the retired ambience');
assert(requested.some(asset=>asset.theme==='hallownest'&&asset.url===AMBIENCE_ASSETS.hallownest),'Hallownest must request its original game environment');
assert(!requested.some(asset=>/\/hallownest-(?:backdrop|scene-(?:landscape|portrait))\.png$/.test(asset.url)),'Retired generated backgrounds must not be requested');
assert.equal(new Set(requested.map(asset=>asset.url)).size,requested.length,'Map images must be distinct local assets');
const prompts=JSON.parse(copied('theme-assets/prompts.json'));
const nativeBackground=JSON.parse(copied('theme-assets/hallownest-greenpath-provenance.json'));
assert.deepEqual(nativeBackground,prompts.hallownest_native_background,'Both provenance files must describe the same original game background');
assert.equal(nativeBackground.kind,'native-game-artwork');assert.equal(nativeBackground.rights_holder,'Team Cherry');
assert.equal(new URL(nativeBackground.source_page).protocol,'https:');assert.equal(new URL(nativeBackground.asset_url).protocol,'https:');
assert(nativeBackground.rights_note.length>80&&nativeBackground.modifications.length>40,'Native art needs copyright and unchanged-source provenance');
assert(nativeBackground.runtime.crop.length>40&&nativeBackground.runtime.matte.length>40,'Document the runtime cover crop and contrast matte separately from the unchanged asset');
assert(!('hallownest_scene_redesign' in prompts),'Rejected generated scenes must not remain active provenance');
for(const key of ['hallownest-backdrop','hallownest-scene-landscape','hallownest-scene-portrait','hallownest-voidheart','hallownest-greenpath'])assert(!(key in prompts.prompts),'The native background must not be mislabeled as generated artwork');
for(const {theme,url} of requested){
  const relative=path.relative(source,localPath(source,url)),bytes=copied(relative);
  assert.deepEqual([...bytes.subarray(0,8)],[137,80,78,71,13,10,26,10],`${url} PNG header`);
  const width=bytes.readUInt32BE(16),height=bytes.readUInt32BE(20);
  assert(Math.min(width,height)>=768&&Math.max(width,height)>=1024,`${url} should retain useful image resolution`);
  if(url===AMBIENCE_ASSETS[theme]){
    assert.equal(nativeBackground.file,path.basename(url));assert.deepEqual(nativeBackground.dimensions,[width,height]);
    assert(width>=1920&&height>=1080,'The native Greenpath environment must retain its original useful resolution');
    assert.equal(nativeBackground.bytes,bytes.length);assert.equal(nativeBackground.sha256,sha(bytes),`${url} must preserve the exact downloaded source bytes`);
  }else{
    assert.equal(typeof prompts.prompts[theme],'string',`${url} must retain its full generation/source prompt`);
    assert(prompts.prompts[theme].length>100,`${url} needs a complete generation/source prompt`);
  }
}
for(const base of [source,client])for(const file of ['hallownest-backdrop.png','hallownest-scene-landscape.png','hallownest-scene-portrait.png','hallownest-scene-provenance.json','hallownest-voidheart.png','hallownest-voidheart-provenance.json'])assert(!fs.existsSync(path.join(base,`theme-assets/${file}`)),'Retired background assets must remain outside the deployment');
terrain.destroy();city.destroy();

// These measurements are bound to the exact map pixels and production points.
// A different image or layout needs a fresh analysis rather than stale approval.
const connectedMap=JSON.parse(copied('theme-assets/hallownest-map-analysis.json'));
const hallownestPNG=copied(path.relative(source,localPath(source,RASTER_ASSETS.hallownest)));
const runtimeManifest=JSON.parse(read(client,'runtime-manifest.json'));
const runtimeMap=read(client,runtimeManifest.mapUrl.replace(/^\//,''));
assert.equal(connectedMap.pngSha256,sha(hallownestPNG),'Connectivity measurements must describe the actual shipped Hallownest PNG');
assert.equal(connectedMap.sourceRuntimeMapSha256,sha(runtimeMap),'Room coverage must use the current production game positions');
assert.equal(connectedMap.pointCount,runtimeManifest.count,'Room coverage must include the full catalog');
assert.match(connectedMap.sourceGuideSha256,/^[a-f0-9]{64}$/,'Retain the distribution-guide provenance without shipping the large point guide');
assert.deepEqual(connectedMap.dimensions,[hallownestPNG.readUInt32BE(16),hallownestPNG.readUInt32BE(20)]);
const conservative=connectedMap.thresholds.conservative;
assert.equal(connectedMap.connectivity,8);
assert.equal(conservative.meaningfulComponentCount,1,'Room art must retain one connected network');
assert(conservative.largestPixelFraction>=.99&&conservative.largestCoveredPointFraction>=.99,'The connected network must contain essentially all meaningful room pixels and covered game centers');
assert(conservative.allGameCoverageFraction>=.95,'Room fills plus outlines must cover at least 95% of game centers');
assert.equal(conservative.passesConnectivityCriterion,true);
assert(Math.abs(conservative.coveredPointCount/connectedMap.pointCount-conservative.allGameCoverageFraction)<1e-12,'Coverage must remain numerically consistent');

// Decode alpha samples so an opaque PNG cannot pass as a transparent icon sheet.
function spriteInfo(bytes){
  assert.deepEqual([...bytes.subarray(0,8)],[137,80,78,71,13,10,26,10]);
  const width=bytes.readUInt32BE(16),height=bytes.readUInt32BE(20);
  assert(width===height&&width>=512&&width<=4096&&width%2===0,'A sprite needs four equal square cells');
  assert.equal(bytes[24],8);assert.equal(bytes[25],6,'Sprite PNGs must contain real RGBA alpha');assert.equal(bytes[28],0);
  const chunks=[];
  for(let at=8;at<bytes.length;){const length=bytes.readUInt32BE(at),type=bytes.toString('ascii',at+4,at+8);if(type==='IDAT')chunks.push(bytes.subarray(at+8,at+8+length));at+=length+12;}
  const raw=inflateSync(Buffer.concat(chunks)),stride=width*4+1;
  assert.equal(raw.length,stride*height);
  let previous=new Uint8Array(width),transparent=0;const filled=[0,0,0,0];
  const paeth=(a,b,c)=>{const p=a+b-c,da=Math.abs(p-a),db=Math.abs(p-b),dc=Math.abs(p-c);return da<=db&&da<=dc?a:db<=dc?b:c;};
  for(let y=0;y<height;y++){
    const filter=raw[y*stride],row=new Uint8Array(width);assert(filter<=4);
    for(let x=0;x<width;x++){
      const left=x?row[x-1]:0,up=previous[x],upperLeft=x?previous[x-1]:0;
      const predictor=filter===1?left:filter===2?up:filter===3?Math.floor((left+up)/2):filter===4?paeth(left,up,upperLeft):0;
      const alpha=row[x]=(raw[y*stride+1+x*4+3]+predictor)&255;
      if(alpha===0)transparent++;if(alpha>=128)filled[(y>=height/2?2:0)+(x>=width/2?1:0)]++;
    }
    previous=row;
  }
  assert(transparent>width*height*.1,'A transparent sprite needs substantial empty alpha, not a solid background');
  assert(filled.every(count=>count>100),'Every sprite quadrant needs a visible pictogram');
  return {width,height};
}
const atlasProvenance=JSON.parse(copied('theme-assets/icons/prompts-atlas.json'));
const nativeSources=['fantasy','classic','menu'].map(group=>JSON.parse(copied(`theme-assets/native-icons/sources-${group}.json`)));
const nativeRecords=new Map(nativeSources.flatMap(manifest=>manifest.assets).map(record=>[record.file,record]));
assert.equal(nativeRecords.size,nativeSources.reduce((sum,manifest)=>sum+manifest.assets.length,0),'Each original native asset needs one unambiguous provenance record');
assert.deepEqual(Object.keys(THEME_ICON_ASSETS).sort(),Object.keys(THEME_COPY).sort(),'Every theme must have its own icon');
assert.deepEqual(Object.keys(THEME_ICON_LAYOUTS).sort(),Object.keys(THEME_COPY).sort(),'The loader must declare each icon layout');
for(const theme of Object.keys(THEME_COPY))assert.equal(THEME_ICON_LAYOUTS[theme],theme==='atlas'?'sheet':'single',`${theme} must use the actual icon layout rather than a generated quadrant`);
function nativeIconInfo(bytes){
  assert.deepEqual([...bytes.subarray(0,8)],[137,80,78,71,13,10,26,10],'Native icon must remain an original PNG');
  const width=bytes.readUInt32BE(16),height=bytes.readUInt32BE(20),colorType=bytes[25],chunks=[];
  assert(width>0&&height>0,'Native icon must contain usable pixels');
  for(let at=8;at<bytes.length;){const length=bytes.readUInt32BE(at);chunks.push(bytes.toString('ascii',at+4,at+8));at+=length+12;}
  assert(colorType===4||colorType===6||chunks.includes('tRNS'),'Native icon must retain original transparency, including palette/tRNS and grayscale-alpha formats');
  return {width,height};
}
function verifyNativeIcon(url,theme,role){
  const relative=path.relative(source,localPath(source,url));
  assert(relative.startsWith('theme-assets/native-icons/'),`${theme} must use native game artwork`);
  const record=nativeRecords.get(path.basename(relative));assert(record,`${url} requires source attribution`);
  assert.equal(record.theme,theme);assert.equal(record.role,role);
  const bytes=copied(relative),info=nativeIconInfo(bytes);
  assert.equal(bytes.length,record.bytes,`${url} must preserve the validated native asset length`);
  assert.equal(sha(bytes),record.sha256,`${url} must match its validated source-manifest asset byte for byte`);
  assert.deepEqual(record.dimensions,[info.width,info.height],`${url} must preserve native dimensions`);
  assert.equal(new URL(record.source_page).protocol,'https:');assert.equal(new URL(record.asset_url).protocol,'https:');
  assert(record.rights_holder?.length>0&&record.rights_note?.length>40,`${url} needs honest copyright and source notes`);
  return record;
}
// Hash checks preserve the reviewed original pixels; compact framing keeps
// menu tiles from regressing to a source poster or labeled HUD screenshot.
const menuSources=nativeSources.find(manifest=>manifest.menu);
assert.deepEqual(Object.keys(menuSources?.menu??{}).sort(),['frontier','night-city'],'Only the two poorly framed menu icons need native replacements');
const menuOverrides=Object.fromEntries(Object.entries(menuSources.menu).map(([theme,file])=>[theme,`./theme-assets/native-icons/${file}`]));
for(const [theme,url] of Object.entries(menuOverrides)){
  const record=verifyNativeIcon(url,theme,'menu'),[width,height]=record.dimensions;
  assert(width/height>=.75&&width/height<=4/3,'Menu icons must fit a roughly square tile without poster framing');
  assert.notEqual(url,THEME_ICON_ASSETS[theme],'Replacing a menu tile must preserve its existing selected-map emblem');
  assert(record.transformations?.some(text=>/exact original/i.test(text)&&/no crop/i.test(text)),'Menu icons must document untouched native raster artwork');
}
const iconRequests=[],iconLoader=new ThemeIcons({imageFactory:()=>({set src(url){iconRequests.push(url);}})});
for(const theme of Object.keys(THEME_ICON_ASSETS)){
  const before=iconRequests.length;iconLoader.setTheme(theme);const url=THEME_ICON_ASSETS[theme];
  assert(iconRequests.slice(before).includes(url),`${theme} must load its declared icon`);
  if(theme==='atlas'){
    const bytes=copied(path.relative(source,localPath(source,url))),info=spriteInfo(bytes),record=atlasProvenance.themes.atlas;
    const prompt=record.attempts.find(attempt=>attempt.selected)?.prompt;
    assert.equal(path.basename(record.output),path.basename(url));assert.deepEqual([record.width,record.height],[info.width,info.height]);
    assert(typeof prompt==='string'&&prompt.length>100,'Retained Atlas sheet must preserve its original generation prompt');
    if(record.sha256)assert.equal(sha(bytes),record.sha256,'Atlas sheet provenance hash');
  }else{
    const record=verifyNativeIcon(url,theme,'emblem');
    const manifest=nativeSources.find(manifest=>manifest.primary?.[theme]);
    assert.equal(manifest?.primary[theme],record.file,`${theme} must use the sourced primary icon`);
  }
  const poi=[THEME_POI_ASSETS[theme]].flat().filter(Boolean);
  for(const asset of poi)verifyNativeIcon(asset,theme,'poi');
  assert(iconRequests.slice(before).every(asset=>asset===url||poi.includes(asset)),`${theme} must not request a retired generated game-icon sheet`);
}
iconLoader.destroy();
for(const entry of fs.readdirSync(path.join(source,'theme-assets/native-icons'),{withFileTypes:true})){
  assert(entry.isFile(),'Native icon assets should be regular deployment files');
  copied(`theme-assets/native-icons/${entry.name}`);
}

// Follow the entry point rather than assuming that copied modules are loaded.
const html=copied('index.html').toString(),reachable=new Set();
const styles=[...html.matchAll(/<link\b[^>]*>/g)].filter(([tag])=>/\brel=["'][^"']*\bstylesheet\b[^"']*["']/.test(tag)).map(([tag])=>{
  const href=/\bhref=["']([^"']+)["']/.exec(tag)?.[1];
  assert(href,'Every linked stylesheet needs a URL');
  return href;
});
assert(styles.length>0,'Production needs linked stylesheets');
for(const url of styles){
  copied(path.relative(source,localPath(source,url)));
}
const styleNames=styles.map(url=>path.basename(url.split(/[?#]/)[0]));
const classicStyle=styleNames.indexOf('classic-game-themes.css'),fontStyle=styleNames.indexOf('theme-fonts.css');
assert(classicStyle>=0,'Production must load the classic game map styles');
assert(fontStyle>classicStyle,'Theme fonts must load after the classic styles to preserve licensed font assignments');
assert(styleNames.includes('theme-icons.css'),'The theme picker must load its game icon styles');
const iconCSS=copied('theme-icons.css').toString(),iconURLs=[...iconCSS.matchAll(/url\(([^)]+)\)/g)].map(([,url])=>url.replace(/^['"]|['"]$/g,''));
const menuAssets={...THEME_ICON_ASSETS,...menuOverrides};
assert.deepEqual([...new Set(iconURLs)].sort(),Object.values(menuAssets).sort(),'Picker previews must use the two compact native replacements and preserve the other six theme icons');
const previewClasses={atlas:'atlas','night-city':'night',frontier:'frontier',wasteland:'wasteland','elden-ring':'elden-ring',sheikah:'sheikah',skyrim:'skyrim',hallownest:'hallownest'};
const iconRules=[...iconCSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)];
for(const [theme,className] of Object.entries(previewClasses)){
  const declaration=iconRules.filter(([,selector])=>selector.split(',').some(part=>part.trim()===`.theme-preview-${className}`)).at(-1)?.[2];
  const url=/--theme-icons:\s*url\(([^)]+)\)/.exec(declaration??'')?.[1]?.replace(/^['"]|['"]$/g,'');
  assert.equal(url,menuAssets[theme],`${theme} must display its own sourced picker artwork`);
}
for(const url of iconURLs)copied(path.relative(source,localPath(source,url)));
function inspectModule(url,from=source){
  const filename=localPath(from,url),relative=path.relative(source,filename);
  if(reachable.has(relative))return;
  reachable.add(relative);
  const text=copied(relative).toString();
  for(const [,dependency] of text.matchAll(/\bfrom\s+['"]([^'"]+)['"]/g)){
    if(dependency.startsWith('.'))inspectModule(dependency,path.dirname(filename));
  }
}
const entry=[...html.matchAll(/<script\b[^>]*\btype="module"[^>]*\bsrc="([^"]+)"/g)];
assert(entry.length>0,'Production needs a module entry point');
for(const [,url] of entry)inspectModule(url);
for(const required of ['theme-copy.js','theme-cartography.js','classic-cartography.js','theme-icons.js','raster-clarity.js','map-bounds.js'])assert(reachable.has(required),`${required} must be reachable from the production entry point`);
assert(!reachable.has('hallownest-geometry.js'),'Retired generated-room geometry must not remain in the production module graph');

// The Sites limit applies to the complete expanded upload, including metadata.
let totalBytes=0;
function countFiles(directory){
  for(const entry of fs.readdirSync(directory,{withFileTypes:true})){
    const filename=path.join(directory,entry.name);
    if(entry.isDirectory())countFiles(filename);
    else{assert(entry.isFile(),`Unsupported deployment entry: ${filename}`);totalBytes+=fs.statSync(filename).size;}
  }
}
countFiles(client);countFiles(path.join(source,'.openai'));
totalBytes+=fs.statSync(path.join(root,'.openai/hosting.json')).size;
assert(totalBytes<=256*1024*1024,`Expanded deployment exceeds the 256 MiB hosting limit: ${totalBytes} bytes`);
console.log(`Theme asset checks passed: 8 licensed font mappings, ${listedFonts.size} font files, ${requested.length} map images, 7 original game emblems, 2 compact native menu replacements and the retained Atlas sheet with provenance, production module/CSS integration, and ${(totalBytes/1024/1024).toFixed(2)} MiB expanded deployment.`);
