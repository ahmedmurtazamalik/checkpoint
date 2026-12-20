import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {inflateSync} from 'node:zlib';
import {fileURLToPath} from 'node:url';
import {THEME_COPY} from '../dist/theme-copy.js';
import {RASTER_THEMES,RASTER_ASSETS,ThemeCartography} from '../dist/theme-cartography.js';
import {CLASSIC_THEMES,CLASSIC_BACKGROUND_ASSETS,ClassicCartography} from '../dist/classic-cartography.js';
import {ATLAS_BACKGROUND_ASSET,AtlasBackground} from '../dist/atlas-background.js';
import {GALAXY_BACKGROUND_ASSET,GalaxyBackground} from '../dist/galaxy-background.js';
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
assert.equal(Object.keys(THEME_COPY).length,10,'All ten map themes need typography');

// Exercise the actual lazy loader for each theme and verify production assets.
const requested=[];let loadingTheme;
const imageFactory=()=>({set src(url){requested.push({theme:loadingTheme,url});}});
const terrain=new ThemeCartography({imageFactory});
assert.deepEqual([...RASTER_THEMES].sort(),['elden-ring','sheikah','skyrim','frontier'].sort());
for(const theme of RASTER_THEMES){
  loadingTheme=theme;const start=requested.length;terrain.setTheme(theme);
  assert.deepEqual(requested.slice(start).map(asset=>asset.url),[RASTER_ASSETS[theme]],`${theme} must request its own artwork once`);
}
const classic=new ClassicCartography({imageFactory});
classic.setBaseline([{x:-100,y:-100,region:0},{x:100,y:100,region:1}]);
for(const theme of CLASSIC_THEMES){loadingTheme=theme;classic.setTheme(theme);}
const atlas=new AtlasBackground({imageFactory});
loadingTheme='atlas';atlas.loadImage({theme:loadingTheme});
{
  const image=imageFactory(),plates=[];
  let redraws=0;
  const galaxy=new GalaxyBackground({imageFactory:()=>image,redraw:()=>redraws++});
  const view={save(){},restore(){},drawImage(){},fillRect(){}};
  const brush={
    drawImage(...args){plates.push(args);},
    createRadialGradient(){return {addColorStop(){}};},
    scale(){},translate(){},beginPath(){},ellipse(){},moveTo(){},lineTo(){},stroke(){},fillRect(){},
  };
  globalThis.document={createElement(){return {getContext:()=>brush};}};
  const map={theme:'atlas',width:1440,height:900,camera:{x:0,y:0,zoom:1},overviewZoom:1,dpr:2};
  galaxy.draw(view,map);
  assert.equal(requested.length,7,'Mass Effect must load only when selected');
  loadingTheme=map.theme='galaxy';
  galaxy.draw(view,map);
  assert.equal(plates.length,0,'The chart must wait for the galaxy image to load');
  Object.assign(image,{naturalWidth:1586,naturalHeight:992});
  galaxy.draw(view,map);
  assert.equal(plates.length,0,'A partially downloaded WebP can have dimensions before it can be painted');
  image.onload();
  assert.equal(redraws,1,'Decoding the active chart must trigger a redraw');
  for(const [width,height] of [[1440,900],[390,844],[320,568],[1874,921],[900,900]]){
    Object.assign(map,{width,height});
    const before=plates.length;
    galaxy.draw(view,map);
    const [source,x,y,w,h]=plates.at(-1);
    assert.equal(source,image);
    assert(x<=0 && y<=0 && x+w>=width-1e-6 && y+h>=height-1e-6,'The galaxy must fill the viewport');
    assert(Math.abs(w/h-1586/992)<1e-8,'Mass Effect must preserve the original proportions');
    map.camera.zoom=16;
    galaxy.draw(view,map);
    assert.equal(plates.length,before+1,'A zoom must reuse the existing chart');
    map.camera.zoom=1;
  }
  galaxy.destroy();
  assert.equal(image.onload,null,'Destroy must detach callbacks');
  assert.equal(image.onerror,null,'Destroy must detach the retry handler');
  delete globalThis.document;
}
const backgroundURLs={...RASTER_ASSETS,...CLASSIC_BACKGROUND_ASSETS,atlas:ATLAS_BACKGROUND_ASSET,galaxy:GALAXY_BACKGROUND_ASSET};
assert.equal(requested.length,8,'Each illustrated theme must request its background only once');
assert.deepEqual(Object.fromEntries(requested.map(({theme,url})=>[theme,url])),backgroundURLs);
assert.deepEqual(Object.keys(THEME_COPY).filter(theme=>!(theme in backgroundURLs)),['tsushima','plain'],'Tsushima paints its landscape on canvas and Plain draws only a grid');
assert.equal(new Set(requested.map(asset=>asset.url)).size,requested.length,'Map images must be distinct local assets');
const {approved_expansion:{assets}}=JSON.parse(copied('theme-assets/prompts.json'));
for(const {theme,url} of requested){
  const relative=path.relative(source,localPath(source,url)),bytes=copied(relative);
  assert.equal(bytes.toString('ascii',0,4),'RIFF',`${url} container`);
  assert.equal(bytes.toString('ascii',8,16),'WEBPVP8 ',`${url} opaque WebP image`);
  assert.deepEqual([...bytes.subarray(23,26)],[157,1,42],`${url} frame signature`);
  const dimensions=[bytes.readUInt16LE(26)&0x3fff,bytes.readUInt16LE(28)&0x3fff];
  assert.deepEqual(dimensions,theme==='galaxy'?[1586,992]:[1536,1024],`${url} must retain the approved native resolution`);
  assert.deepEqual(assets[theme].dimensions,dimensions);
  assert.equal(assets[theme].file,path.basename(url));
  assert.equal(assets[theme].sha256,sha(bytes),`${url} must match the approved encoding`);
  assert.match(assets[theme].previewSha256,/^[a-f0-9]{64}$/,'Track the exact source preview');
  assert(assets[theme].brief.length>70,`${url} needs a descriptive generation brief`);
}
terrain.destroy();classic.destroy();atlas.destroy();

// Decode alpha samples so an opaque PNG cannot pass as transparent artwork.
function rgbaAlphaInfo(bytes){
  assert.deepEqual([...bytes.subarray(0,8)],[137,80,78,71,13,10,26,10]);
  const width=bytes.readUInt32BE(16),height=bytes.readUInt32BE(20);
  assert(width>0&&height>0,'Artwork must contain usable pixels');
  assert.equal(bytes[24],8);assert.equal(bytes[25],6,'The PNG must contain real RGBA alpha');assert.equal(bytes[28],0);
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
  return {width,height,transparent,filled};
}
function spriteInfo(bytes){
  const {width,height,transparent,filled}=rgbaAlphaInfo(bytes);
  assert(width===height&&width>=512&&width<=4096&&width%2===0,'A sprite needs four equal square cells');
  assert(transparent>width*height*.1,'A transparent sprite needs substantial empty alpha');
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
  }else if(theme==='galaxy'||theme==='tsushima'||theme==='plain'){
    assert.equal(url,`./theme-assets/icons/${theme}.svg`);
    const artwork=copied(url.slice(2)).toString();
    assert.match(artwork,/<svg\b[^>]*\bviewBox=/);
    assert.match(artwork,/<path\b/);
    assert.doesNotMatch(artwork,/<(?:script|image|foreignObject)\b/i,'Custom emblems should be standalone vectors');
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
  if(entry.name.startsWith('hallownest-'))continue;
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
assert.deepEqual([...new Set(iconURLs)].sort(),Object.values(menuAssets).sort(),'Picker previews must match each theme emblem or its compact menu replacement');
const previewClasses={atlas:'atlas','night-city':'night',frontier:'frontier',wasteland:'wasteland','elden-ring':'elden-ring',sheikah:'sheikah',skyrim:'skyrim',galaxy:'galaxy',tsushima:'tsushima',plain:'plain'};
assert.deepEqual([...html.matchAll(/data-theme-choice="([^"]+)"/g)].map(m=>m[1]).sort(),Object.keys(previewClasses).sort(),'The picker must offer all active themes exactly once');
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
for(const required of ['theme-copy.js','theme-cartography.js','classic-cartography.js','theme-icons.js','raster-clarity.js','map-bounds.js','registered-background.js','galaxy-background.js','tsushima-background.js','theme-waypoints.js'])assert(reachable.has(required),`${required} must be reachable from the production entry point`);

const registeredSource=path.join(source,'theme-assets/registered/manifest.json');
if(fs.existsSync(registeredSource)){
  const descriptor=JSON.parse(copied('theme-assets/registered/manifest.json'));
  const manifest=JSON.parse(fs.readFileSync(path.join(client,'runtime-manifest.json')));
  const mapBytes=fs.readFileSync(path.join(client,manifest.mapUrl));
  const mapSha256=crypto.createHash('sha256').update(mapBytes).digest('hex');
  if(descriptor.mapSha256===mapSha256){
    assert.deepEqual(manifest.registeredBackgrounds,{...descriptor,themes:Object.fromEntries(
      Object.entries(descriptor.themes).map(([theme,url])=>[theme,`${url}?v=${manifest.version}`]),
    )},'The runtime must attach the theme sheets for the exact packed map');
    const registeredThemes=Object.keys(previewClasses).filter(theme=>theme!=='galaxy'&&theme!=='tsushima'&&theme!=='plain');
    assert.deepEqual(Object.keys(descriptor.themes).sort(),registeredThemes.sort());
    const artworkHashes=new Set();
    for(const url of Object.values(descriptor.themes)){
      const bytes=copied(url.slice(2));
      assert.equal(bytes.toString('ascii',8,12),'WEBP','Each registered style must have a WebP sheet');
      artworkHashes.add(crypto.createHash('sha256').update(bytes).digest('hex'));
    }
    assert.equal(artworkHashes.size,registeredThemes.length,'Registered sheets must be distinct');
  }else assert.equal(manifest.registeredBackgrounds,undefined,'A mismatched theme sheet must fall back to the scenic backgrounds');
}

// The Sites limit applies to the complete expanded upload, including metadata.
let totalBytes=0;
function countFiles(directory){
  for(const entry of fs.readdirSync(directory,{withFileTypes:true})){
    assert(!/^hallownest[-.]/.test(entry.name),`Retired theme resources must not ship: ${entry.name}`);
    const filename=path.join(directory,entry.name);
    if(entry.isDirectory())countFiles(filename);
    else{assert(entry.isFile(),`Unsupported deployment entry: ${filename}`);totalBytes+=fs.statSync(filename).size;}
  }
}
countFiles(client);countFiles(path.join(source,'.openai'));
totalBytes+=fs.statSync(path.join(root,'.openai/hosting.json')).size;
assert(totalBytes<=256*1024*1024,`Expanded deployment exceeds the 256 MiB hosting limit: ${totalBytes} bytes`);
console.log(`Theme asset checks passed: 9 licensed font mappings, ${listedFonts.size} font files, ${requested.length} map images, 6 native game emblems, 2 custom vector emblems, 2 compact native menu replacements and the retained Atlas sheet with provenance, production module/CSS integration, and ${(totalBytes/1024/1024).toFixed(2)} MiB expanded deployment.`);
