import {GameMap, gameRegion} from './map-engine.js?v=2';
import {prepareGames, getRecommendations, getFranchise, matchesFilters, DEFAULT_WEIGHTS, DEFAULT_POPULARITY_WEIGHT, PRESETS, MODEL_VERSION} from './similarity.js?v=2';

const $ = (id) => document.getElementById(id);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const format = (n) => new Intl.NumberFormat('en',{notation:n>=10000?'compact':'standard',maximumFractionDigits:1}).format(n);
const THEMES = {atlas:'Atlas', 'night-city':'Night City', frontier:'Frontier', wasteland:'Wasteland'};
const THEME_DESCRIPTIONS = {atlas:'A little curiosity. A whole world of games.', 'night-city':'Find your next obsession in the neon sprawl.', frontier:'There are still worlds left to discover.', wasteland:'Your next great expedition starts here.'};
let saved={}; try{saved=JSON.parse(localStorage.getItem('waypoint-preferences') || '{}');}catch{}
const savedTheme=saved.theme==='lands-between'?'wasteland':saved.theme;
const state = {
  games:[],selected:null,recommendations:[],weights:{...DEFAULT_WEIGHTS,...saved.weights},
  popularityWeight:typeof saved.popularityWeight==='number'?saved.popularityWeight:DEFAULT_POPULARITY_WEIGHT,
  filters:{platform:'all',minRating:0,minYear:0},theme:THEMES[savedTheme]?savedTheme:'atlas',
  preset:saved.preset || 'balanced',meta:null,layoutRequest:0,showMore:false,
};
let map, worker, layoutTimer, rankingTimer, toastTimer, searchResults=[],searchIndex=-1;

function savePreferences(){try{localStorage.setItem('waypoint-preferences',JSON.stringify({weights:state.weights,popularityWeight:state.popularityWeight,theme:state.theme,preset:state.preset}));}catch{}}
function toast(message){let el=$('app-toast');if(!el){el=document.createElement('div');el.id='app-toast';el.className='app-toast';el.setAttribute('role','status');document.body.appendChild(el);}el.textContent=message;el.classList.add('is-visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('is-visible'),3200);}
function setStatus(text,busy=false){const el=$('layout-status');if(el){el.textContent=text;el.classList.toggle('is-busy',busy);}document.body.classList.toggle('is-reflowing',busy);}
function applyTheme(theme,notify=false){state.theme=THEMES[theme]?theme:'atlas';document.body.dataset.theme=state.theme;document.querySelectorAll('[data-theme-choice]').forEach(b=>{const active=b.dataset.themeChoice===state.theme;b.setAttribute('aria-pressed',String(active));b.classList.toggle('is-active',active);});if($('current-theme'))$('current-theme').textContent=THEMES[state.theme];if($('map-tagline'))$('map-tagline').textContent=THEME_DESCRIPTIONS[state.theme];requestAnimationFrame(()=>map?.updateTheme());savePreferences();if(notify)toast(`${THEMES[state.theme]} theme`);}
function syncControls(){for(const input of document.querySelectorAll('[data-weight]')){const key=input.dataset.weight;input.value=state.weights[key] ?? 0;const label=document.querySelector(`[data-weight-value="${key}"]`);if(label)label.textContent=`${input.value}%`;input.style.setProperty('--range-fill',`${input.value}%`);}const p=$('popularity-weight');if(p){p.value=Math.round(state.popularityWeight*100);p.style.setProperty('--range-fill',`${p.value}%`);}if($('popularity-value'))$('popularity-value').textContent=`${Math.round(state.popularityWeight*100)}%`;document.querySelectorAll('[data-preset]').forEach(b=>{const active=b.dataset.preset===state.preset;b.classList.toggle('is-active',active);b.setAttribute('aria-pressed',String(active));});}
function setPanel(which,open){const panel=$(which+'-panel'),toggle=$(which==='theme'?'themes-toggle':which+'-toggle');if(!panel)return;const next=open??panel.hidden;panel.hidden=!next;panel.classList.toggle('is-open',next);panel.setAttribute('aria-hidden',String(!next));toggle?.setAttribute('aria-expanded',String(next));toggle?.classList.toggle('is-active',next);if(next&&which==='theme')setPanel('refine',false);if(next&&which==='refine')setPanel('theme',false);}
function filtersChanged(){state.filters={platform:$('platform-filter')?.value || 'all',minRating:Number($('reception-filter')?.value || 0),minYear:Number($('year-filter')?.value || 0)};map?.setFilter(g=>matchesFilters(g,state.filters));renderCounts();updateRecommendations();const active=Number(state.filters.platform!=='all')+Number(state.filters.minRating>0)+Number(state.filters.minYear>0);if($('active-filter-count')){$('active-filter-count').hidden=!active;$('active-filter-count').textContent=active;}const count=state.games.filter(g=>matchesFilters(g,state.filters)).length;if(!count)toast('No games match these filters. Try widening your selection.');}
function renderCounts(){const visible=state.games.filter(g=>matchesFilters(g,state.filters)).length;for(const id of ['catalog-count'])if($(id))$(id).textContent=state.games.length.toLocaleString();for(const id of ['visible-count','results-count'])if($(id))$(id).textContent=visible.toLocaleString();const label=$('catalog-caption');if(label)label.textContent=`${state.games.length.toLocaleString()} games. Countless paths.`;}

function cover(game,className='',lazy=true){
  const url=game.cover && /^https:\/\//.test(game.cover)?game.cover:'';
  return url?`<img class="${className}" src="${esc(url)}" alt="" ${lazy?'loading="lazy"':''} decoding="async" referrerpolicy="no-referrer">`:`<div class="${className} cover-placeholder" aria-hidden="true">${esc(game.name.slice(0,1))}</div>`;
}
function attachImageFallbacks(root){root.querySelectorAll('img').forEach(img=>img.addEventListener('error',()=>{img.style.opacity='0';img.parentElement?.classList.add('image-unavailable');},{once:true}));}
function selectGame(game,{focus=true,announce=true}={}){
  if(!game)return;state.selected=game;state.showMore=false;
  const reviews=(game.positive||0)+(game.negative||0),rating=game.rating;
  const tags=[...new Set([...(game.tags||[]),...(game.genres||[])])].slice(0,4);
  $('detail-content').innerHTML=`
    <div class="game-hero">${cover(game,'game-cover',false)}<div class="game-hero-shade"></div><span class="game-cover-title">${esc(game.name)}</span><span class="game-hero-kicker">YOUR WAYPOINT</span></div>
    <div class="game-detail-body">
      <div class="game-eyebrow"><span>${game.year || 'Release year unavailable'}</span><span class="game-rating">${rating==null?'Unrated':`${Math.round(rating)}% positive`}</span></div>
      <h1 class="game-title">${esc(game.name)}</h1>
      <div class="game-meta">${esc(game.developer || 'Independent worlds, shared curiosity')}${reviews?` <span>·</span> ${format(reviews)} reviews`:''}</div>
      <div class="tag-list">${tags.map(t=>`<span class="game-tag">${esc(t)}</span>`).join('')}</div>
      <p class="game-description">${esc(game.description || 'Explore this game through its community tags and nearby discoveries.')}</p>
      <button class="text-button description-toggle" id="description-toggle" type="button">Read more <span aria-hidden="true">↗</span></button>
      <div class="section-heading"><h2>Similar games</h2><span id="recommendation-caption">Popular matches first</span></div>
      <div id="recommendations-list" class="recommendations-list"></div>
      <button class="more-matches" id="more-matches" type="button">Explore more matches <span aria-hidden="true">↓</span></button>
      <section id="franchise-section"><div class="section-heading"><h2>Related installments</h2></div><div id="franchise-list"></div></section>
      <div class="detail-footer">${game.steamId?`<a href="https://store.steampowered.com/app/${Number(game.steamId)}/" target="_blank" rel="noopener noreferrer">View on Steam <span aria-hidden="true">↗</span></a>`:''}<button type="button" id="focus-game">Center on map <span aria-hidden="true">⌖</span></button></div>
    </div>`;
  attachImageFallbacks($('detail-content'));
  $('description-toggle')?.addEventListener('click',e=>{const desc=$('detail-content').querySelector('.game-description');const expanded=desc.classList.toggle('is-expanded');e.currentTarget.innerHTML=expanded?'Read less <span aria-hidden="true">↙</span>':'Read more <span aria-hidden="true">↗</span>';e.currentTarget.setAttribute('aria-expanded',String(expanded));});
  $('focus-game')?.addEventListener('click',()=>map.focusGame(game.id));
  $('more-matches')?.addEventListener('click',()=>{state.showMore=!state.showMore;renderRecommendations();});
  renderFranchise();updateRecommendations();
  if(focus)map.focusGame(game.id);
  $('detail-panel')?.classList.add('is-open');
  if($('mobile-detail-toggle'))$('mobile-detail-toggle').textContent=game.name;
  try{history.replaceState(null,'',`${location.pathname}${location.search}#${encodeURIComponent(game.id)}`);}catch{}
  if(announce&&$('map-announcement'))$('map-announcement').textContent=`Selected ${game.name}. Similar games updated.`;
}
function updateRecommendations(){if(!state.selected||!state.games.length)return;state.recommendations=Object.values(state.weights).some(v=>v>0)?getRecommendations(state.selected,state.games,{weights:state.weights,popularityWeight:state.popularityWeight,filters:state.filters},24):[];renderRecommendations();map.setSelection(state.selected,state.recommendations);}
function renderRecommendations(){const list=$('recommendations-list');if(!list)return;const shown=state.recommendations.slice(0,state.showMore?20:6);list.innerHTML=shown.length?shown.map((r,i)=>`<button type="button" class="recommendation-card" data-game-id="${esc(r.game.id)}" aria-label="Explore ${esc(r.game.name)}"><span class="recommendation-art">${cover(r.game)}</span><span class="recommendation-copy"><span class="recommendation-name">${esc(r.game.name)}</span><span class="recommendation-reason">${esc(r.reasons?.[0] || (r.game.tags||[]).slice(0,2).join(' · ') || 'Shared gameplay')}</span></span><span class="recommendation-rank">${String(i+1).padStart(2,'0')}</span></button>`).join(''):`<p class="empty-state">${Object.values(state.weights).some(v=>v>0)?'No matches with these filters. Widen your filters to find more paths.':'Give at least one similarity factor some importance to discover matches.'}</p>`;list.querySelectorAll('[data-game-id]').forEach(b=>b.addEventListener('click',()=>selectGame(state.games.find(g=>g.id===b.dataset.gameId))));attachImageFallbacks(list);if($('more-matches')){$('more-matches').hidden=state.recommendations.length<=6;$('more-matches').innerHTML=state.showMore?'Show fewer matches <span aria-hidden="true">↑</span>':'Explore more matches <span aria-hidden="true">↓</span>';}if($('recommendation-caption'))$('recommendation-caption').textContent=state.popularityWeight>=.3?'Popular matches first':'Similarity first';}
function renderFranchise(){const f=getFranchise(state.selected);const related=f?state.games.filter(g=>g.id!==state.selected.id&&getFranchise(g)===f).sort((a,b)=>(a.year||0)-(b.year||0)):[];const section=$('franchise-section');if(!related.length){if(section)section.hidden=true;return;}if(section)section.hidden=false;$('franchise-list').innerHTML=related.map(g=>`<button class="franchise-card" type="button" data-game-id="${esc(g.id)}">${cover(g)}<span><strong>${esc(g.name)}</strong><small>${g.year || ''} · ${esc(f)}</small></span><span aria-hidden="true">↗</span></button>`).join('');$('franchise-list').querySelectorAll('[data-game-id]').forEach(b=>b.addEventListener('click',()=>selectGame(state.games.find(g=>g.id===b.dataset.gameId))));attachImageFallbacks($('franchise-list'));}

function search(query){const q=query.trim().toLowerCase();searchIndex=-1;if(!q){searchResults=[];$('search-results').hidden=true;$('search-input').setAttribute('aria-expanded','false');return;}
  const queryWords=q.split(/\s+/);
  searchResults=state.games.map(g=>{const name=g.name.toLowerCase();const exact=name===q?100:name.startsWith(q)?60:name.includes(q)?35:queryWords.every(w=>name.includes(w))?20:0;const tagMatch=!exact&&(g.tags||[]).some(t=>t.toLowerCase().includes(q));return {game:g,rank:exact+(g.popularity||0)*8+(tagMatch?3:0)};}).filter(r=>r.rank>8).sort((a,b)=>b.rank-a.rank).slice(0,7).map(r=>r.game);
  const root=$('search-results');root.hidden=false;$('search-input').setAttribute('aria-expanded','true');root.innerHTML=searchResults.length?`<div class="search-heading">${searchResults.length} paths to explore</div>`+searchResults.map((g,i)=>`<button type="button" class="search-result" role="option" id="search-option-${i}" aria-selected="false" data-result-index="${i}">${cover(g)}<span><strong>${esc(g.name)}</strong><small>${g.year || ''}${g.genres?.length?' · '+esc(g.genres[0]):''}</small></span><span aria-hidden="true">↗</span></button>`).join(''):'<p class="empty-state">No games found. Try another title or a genre.</p>';
  root.querySelectorAll('[data-result-index]').forEach(b=>b.addEventListener('click',()=>chooseSearch(Number(b.dataset.resultIndex))));attachImageFallbacks(root);
}
function chooseSearch(index){const g=searchResults[index];if(!g)return;selectGame(g);$('search-input').value='';$('search-results').hidden=true;$('search-input').setAttribute('aria-expanded','false');$('search-input').removeAttribute('aria-activedescendant');$('search-input').blur();if(innerWidth<1000)setPanel('refine',false);}
function requestLayout(){clearTimeout(layoutTimer);layoutTimer=setTimeout(()=>runLayout(),300);}
function runLayout(){if(!state.games.length)return;const requestId=++state.layoutRequest;worker?.terminate();if(!Object.values(state.weights).some(v=>v>0)){setStatus('Choose a similarity factor to reshape the map');return;}setStatus('Reshaping your world',true);try{worker=new Worker('./layout-worker.js?v=2',{type:'module'});worker.onmessage=({data})=>{if(data.requestId!==state.layoutRequest)return;if(data.type==='layout'){map.setPositions(data);setStatus('Your map, your perspective');setTimeout(()=>{if(requestId===state.layoutRequest)setStatus('Drag to explore · Scroll to zoom');},2200);worker.terminate();}else if(data.type==='error'){setStatus('Map layout unavailable');toast('Could not update the layout. Recommendations are still updated.');}};worker.onerror=(error)=>{console.error('Layout worker error',error);setStatus('Recommendations updated');toast('The map could not rearrange. Your rankings have updated.');};const initialPositions=Object.fromEntries(map.nodes.map(n=>[n.id,[n.x,n.y]]));worker.postMessage({type:'layout',games:state.games,weights:state.weights,requestId,initialPositions});}catch(error){console.error(error);setStatus('Recommendations updated');}}
function resetAll(){state.weights={...DEFAULT_WEIGHTS};state.preset='balanced';state.popularityWeight=DEFAULT_POPULARITY_WEIGHT;state.filters={platform:'all',minRating:0,minYear:0};for(const id of ['platform-filter','reception-filter','year-filter'])if($(id))$(id).value=id==='platform-filter'?'all':'0';syncControls();filtersChanged();savePreferences();map.setPopularityWeight(DEFAULT_POPULARITY_WEIGHT);requestLayout();toast('Back to a balanced perspective');}

function setupSources(){const dialog=$('sources-dialog');if(!dialog)return;const meta=state.meta||{};let content=$('sources-content');if(!content){content=document.createElement('div');content.id='sources-content';dialog.appendChild(content);}content.innerHTML=`<p>Waypoint maps <strong>${state.games.length.toLocaleString()} real games</strong> from a public Steam metadata snapshot.</p><p>Popularity uses review volume. Reception is the share of positive reviews. Similarity uses weighted community tags and game metadata; the map is an approximate projection.</p><p>The first catalog covers Steam releases on Windows, macOS, and Linux. Console exclusives are outside this snapshot. Some franchise relationships and metadata are incomplete.</p><p>Snapshot: ${esc(meta.sourceDate || meta.snapshotDate || meta.snapshot || 'See catalog metadata')}.</p><p><a href="${esc(meta.sourceUrl || 'https://huggingface.co/datasets/FronkonGames/steam-games-dataset')}" target="_blank" rel="noopener noreferrer">Catalog source ↗</a> · <a href="./data/catalog-meta.json" target="_blank" rel="noopener noreferrer">Full provenance ↗</a></p><p>Themes are original interpretations inspired by game map aesthetics. Game titles and artwork belong to their respective owners. Waypoint is an independent project.</p>`;}

async function initialize(){
  applyTheme(state.theme);syncControls();
  const status=document.createElement('div');status.id='layout-status';status.className='layout-status';status.setAttribute('role','status');$('map-stage').appendChild(status);
  const mobileToggle=document.createElement('button');mobileToggle.id='mobile-detail-toggle';mobileToggle.className='mobile-detail-toggle';mobileToggle.type='button';mobileToggle.textContent='Selected game';mobileToggle.setAttribute('aria-label','Expand or collapse selected game details');$('map-stage').appendChild(mobileToggle);
  setPanel('refine',innerWidth>1100);
  const legend=document.querySelector('.map-legend');if(legend)legend.innerHTML='<span class="legend-label">THE LANDSCAPE</span>'+['Action','RPG','Strategy','Adventure','Simulation'].map((label,i)=>`<span><i style="--legend-color:var(--map-cluster-${i})"></i>${label}</span>`).join('')+'<span class="legend-more" title="Also racing, puzzles and horror">+ more</span>';
  map=new GameMap($('map-canvas'),{onSelect:game=>selectGame(game),onCamera:camera=>{if($('zoom-value'))$('zoom-value').textContent=`${Math.round(camera.zoom*100)}%`;}});
  $('map-canvas').setAttribute('aria-label','Interactive game similarity map. Drag to pan, scroll or use plus and minus to zoom. Use search to select any game.');
  $('map-canvas').tabIndex=0;
  for(const theme of document.querySelectorAll('[data-theme-choice]'))theme.addEventListener('click',()=>applyTheme(theme.dataset.themeChoice,true));
  $('refine-toggle')?.addEventListener('click',()=>setPanel('refine'));
  $('themes-toggle')?.addEventListener('click',()=>setPanel('theme'));
  $('close-refine')?.addEventListener('click',()=>setPanel('refine',false));
  $('close-themes')?.addEventListener('click',()=>setPanel('theme',false));
  $('zoom-in')?.addEventListener('click',()=>map.zoom(1.4));$('zoom-out')?.addEventListener('click',()=>map.zoom(1/1.4));$('reset-view')?.addEventListener('click',()=>map.resetView());
  $('reset-filters')?.addEventListener('click',resetAll);
  for(const input of document.querySelectorAll('[data-weight]'))input.addEventListener('input',()=>{state.weights[input.dataset.weight]=Number(input.value);state.preset='custom';syncControls();clearTimeout(rankingTimer);rankingTimer=setTimeout(updateRecommendations,60);savePreferences();requestLayout();});
  $('popularity-weight')?.addEventListener('input',e=>{state.popularityWeight=Number(e.target.value)/100;syncControls();map.setPopularityWeight(state.popularityWeight);clearTimeout(rankingTimer);rankingTimer=setTimeout(updateRecommendations,60);savePreferences();});
  for(const button of document.querySelectorAll('[data-preset]'))button.addEventListener('click',()=>{state.preset=button.dataset.preset;state.weights={...DEFAULT_WEIGHTS,...PRESETS[state.preset]};syncControls();updateRecommendations();savePreferences();requestLayout();});
  for(const id of ['platform-filter','reception-filter','year-filter'])$(id)?.addEventListener('change',filtersChanged);
  $('shuffle-button')?.addEventListener('click',()=>{const pool=state.games.filter(g=>matchesFilters(g,state.filters)&&g.popularity>.45);if(pool.length){const g=pool[Math.floor(Math.random()*pool.length)];selectGame(g);toast(`A new path: ${g.name}`);}});
  $('search-input').addEventListener('input',e=>search(e.target.value));
  $('search-input').addEventListener('keydown',e=>{if(e.key==='Escape'){$('search-results').hidden=true;e.target.setAttribute('aria-expanded','false');e.target.blur();return;}if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!searchResults.length)return;searchIndex=(searchIndex+(e.key==='ArrowDown'?1:-1)+searchResults.length)%searchResults.length;document.querySelectorAll('[data-result-index]').forEach((b,i)=>{b.classList.toggle('is-active',i===searchIndex);b.setAttribute('aria-selected',String(i===searchIndex));});e.target.setAttribute('aria-activedescendant',`search-option-${searchIndex}`);}if(e.key==='Enter'){e.preventDefault();chooseSearch(searchIndex<0?0:searchIndex);}});
  document.addEventListener('click',e=>{if(!e.target.closest('.search-wrap')&&!e.target.closest('.search-container')&&!e.target.closest('#search-results')&&e.target!==$('search-input')){$('search-results').hidden=true;$('search-input').setAttribute('aria-expanded','false');}});
  document.addEventListener('keydown',e=>{if((e.key==='k'&&(e.ctrlKey||e.metaKey))||(e.key==='/'&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName))){e.preventDefault();$('search-input').focus();}if(e.key==='Escape'){setPanel('theme',false);if(innerWidth<1000)setPanel('refine',false);}});
  $('sources-button')?.addEventListener('click',()=>{$('sources-dialog')?.showModal();});
  $('close-sources')?.addEventListener('click',()=>$('sources-dialog')?.close());
  $('sources-dialog')?.addEventListener('click',e=>{if(e.target===$('sources-dialog'))$('sources-dialog').close();});
  $('mobile-detail-toggle')?.addEventListener('click',()=>{const expanded=$('detail-panel')?.classList.toggle('is-expanded');$('mobile-detail-toggle').setAttribute('aria-expanded',String(expanded));});
  $('close-detail')?.addEventListener('click',()=>$('detail-panel')?.classList.remove('is-open'));
  setStatus('Charting the game world',true);
  try{
    const results=await Promise.allSettled([fetch('./data/games.json').then(r=>{if(!r.ok)throw Error('Catalog could not load');return r.json();}),fetch(`./data/layout.json?model=${encodeURIComponent(MODEL_VERSION)}`,{cache:'no-cache'}).then(r=>r.ok?r.json():null),fetch('./data/catalog-meta.json').then(r=>r.ok?r.json():null)]);
    if(results[0].status!=='fulfilled')throw results[0].reason;
    const raw=results[0].value;const games=Array.isArray(raw)?raw:raw.games;if(!games?.length)throw Error('The game catalog is empty');
    state.games=prepareGames(games);state.meta=results[2].status==='fulfilled'?results[2].value:null;
    const layout=results[1].status==='fulfilled'?results[1].value:null;
    map.setData(state.games,layout);map.setFilter(g=>matchesFilters(g,state.filters));map.setPopularityWeight(state.popularityWeight);renderCounts();setupSources();
    const requestedId=decodeURIComponent(location.hash.slice(1));const initial=state.games.find(g=>g.id===requestedId)||state.games.find(g=>g.name.toLowerCase()==='hollow knight')||state.games[0];
    selectGame(initial,{focus:false,announce:false});setStatus('Drag to explore · Scroll to zoom');document.body.classList.add('is-loaded');
    if(!layout || state.preset!=='balanced')requestLayout();
    const loading=$('map-loading');if(loading){loading.classList.add('is-finished');setTimeout(()=>loading.remove(),600);}
  }catch(error){console.error(error);setStatus('Catalog unavailable');const loading=$('map-loading');if(loading){loading.style.pointerEvents='auto';loading.innerHTML='<strong>The world is taking a little longer to load.</strong><p>Please reload to try again.</p><button type="button" onclick="location.reload()">Reload map</button>';}toast('The game catalog could not load. Please reload.');}
}
initialize();
