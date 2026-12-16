// The daily report can change between map releases. Never mix catalogs.
const dailyFeed = 'https://raw.githubusercontent.com/ahmedmurtazamalik/checkpoint/checkpoint-updates/updates.json';
const groups = [
  ['next', 'Coming to Checkpoint', 'These games qualify for review. We’ll add them once we’ve checked their summaries and map positions.'],
  ['added', 'Added to the map', 'Select a game to explore its neighbors.'],
  ['upcoming', 'Upcoming releases', 'These are planned release dates. We’ll check each game for the map after launch.'],
  ['pending', 'Under review', 'We’re checking reviews and gameplay details before adding these games.'],
];

const dailyDate = new Intl.DateTimeFormat('en-US', {dateStyle:'long',timeZone:'UTC'});
const launchDate = new Intl.DateTimeFormat('en-US', {dateStyle:'medium',timeZone:'UTC'});
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon = name => `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;

function isDay(value) {
  if (typeof value!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value);
  return Number.isFinite(+date) && date.toISOString().startsWith(value);
}

export function updateDays(feed) {
  if (!Array.isArray(feed?.days)) throw Error('Missing update history');
  const days = feed.days.filter(day=>isDay(day?.date));
  if (!days.length && feed.days.length) throw Error('Invalid update dates');
  return days.sort((a,b)=>b.date.localeCompare(a.date));
}

async function readFeed(url,signal) {
  const result = await fetch(url,{signal,cache:'no-cache',credentials:'omit',referrerPolicy:'no-referrer'});
  if (!result.ok) throw Error('Feed unavailable');
  return result.json();
}

export async function loadHistory(hostname,signal,display) {
  const remote = hostname==='findmynextgame.app' ? readFeed(dailyFeed,signal).catch(()=>null) : null;
  const bundled = await readFeed('./updates.json',signal);
  if (signal.aborted) return;
  const localDays = updateDays(bundled);
  display(localDays);
  const daily = await remote;
  if (signal.aborted || !daily || !/^[a-f0-9]{64}$/.test(bundled.catalogSha256) ||
      daily.catalogSha256!==bundled.catalogSha256) return;
  let current;
  try { current = updateDays(daily); } catch { return; }
  if (!current.length || (localDays.length && current[0].date<localDays[0].date)) return;
  display(current);
}

function https(value,artwork=false) {
  if (typeof value!=='string') return '';
  try {
    const url = new URL(value);
    if (url.protocol!=='https:' || url.username || url.password || url.port) return '';
    const allowed = artwork ? /(^|\.)(steamstatic\.com|images\.igdb\.com)$/
      : /^(store\.steampowered\.com|(?:www\.)?igdb\.com|www\.wikidata\.org|en\.wikipedia\.org)$/;
    return allowed.test(url.hostname) ? esc(url.href) : '';
  } catch { return ''; }
}

function entry(game,key) {
  const id = key==='added' && typeof game.id==='string' && /^[\w.:-]+$/.test(game.id) && game.id;
  const href = id ? '#'+encodeURIComponent(id) : https(game.url);
  const link = id ? `data-update-game="${esc(id)}"` : 'target="_blank" rel="noopener noreferrer"';
  const cover = https(game.cover,true);
  const image = cover ? `<img src="${cover}" loading="lazy" decoding="async" alt="" referrerpolicy="no-referrer">` : '';
  const date = game.releaseDate;
  const launch = isDay(date) ? `<time datetime="${date}">${launchDate.format(new Date(date))}</time>`
    : esc(typeof date==='string' && date.trim() ? date : 'To be announced');
  const row = `${image}<span class="updates-name">${esc(game.name)}</span>
    ${key==='upcoming' ? `<span class="updates-launch">${launch}</span>` : ''}
    ${id ? `<span class="updates-open">View on map</span>${icon('arrow')}` : href ? icon('external') : ''}`;
  return href ? `<li><a href="${href}" ${link}>${row}</a></li>` : `<li><div>${row}</div></li>`;
}

export function updateMarkup(day) {
  const sections = groups.map(([key,title,caption])=>{
    const games = Array.isArray(day[key]) ? day[key].filter(game=>typeof game?.name==='string' && game.name.trim()) : [];
    const count = Math.max(games.length, Number.isSafeInteger(day.counts?.[key]) ? day.counts[key] : 0);
    if (!count) return '';
    const limit = key==='pending' ? 3 : 5;
    const list = rows => rows.length ? `<ul>${rows.map(game=>entry(game,key)).join('')}</ul>` : '';
    const more = games.length-limit;
    const total = count>games.length ? `${games.length} of ${count}` : count;
    return `<section class="updates-group updates-${key}">
      <h3>${title} <span>${total}</span></h3>
      <p>${caption}</p>
      ${list(games.slice(0,limit))}
      ${more>0 ? `<details><summary><span class="updates-expand">Show ${more} more</span><span class="updates-collapse">Show fewer</span>${icon('chevron')}</summary>${list(games.slice(limit))}</details>` : ''}
    </section>`;
  }).join('');
  const summary = typeof day.summary==='string' && day.summary.trim()
    ? `<p class="updates-summary">${esc(day.summary)}</p>` : '';
  return summary+sections || '<p>No changes to the map or release list on this date.</p>';
}

export function installUpdates(selectGame) {
  const dialog = document.getElementById('updates-dialog');
  const button = document.getElementById('updates-button');
  const archive = dialog.querySelector('.updates-archive');
  const entries = dialog.querySelector('#updates-content');
  const status = dialog.querySelector('#updates-status');
  const date = dialog.querySelector('#updates-date');
  const picker = dialog.querySelector('#updates-history');
  const older = dialog.querySelector('#updates-older');
  const newer = dialog.querySelector('#updates-newer');
  let days, request, previousHash;

  function showDay(index) {
    const day = days[index];
    date.dateTime = day.date;
    date.textContent = dailyDate.format(new Date(day.date));
    picker.selectedIndex = index;
    older.disabled = index===days.length-1;
    newer.disabled = index===0;
    entries.innerHTML = updateMarkup(day);
    entries.scrollTop = 0;
    status.textContent = 'Updates for '+date.textContent;
  }

  function display(history) {
    // Leave readers on the day they chose if the daily feed arrives later.
    const prior = !archive.hidden && picker.selectedIndex>0 ? picker.value : null;
    days = history;
    if (!days.length) {
      entries.textContent = status.textContent = 'Daily updates will appear here once the first games are tracked.';
      return;
    }
    picker.replaceChildren(...days.map(day=>new Option(dailyDate.format(new Date(day.date)),day.date)));
    archive.hidden = false;
    date.hidden = days.length>1;
    picker.hidden = older.parentElement.hidden = days.length===1;
    showDay(Math.max(0,days.findIndex(day=>day.date===prior)));
  }

  async function load() {
    request?.abort();
    const controller = request = new AbortController();
    archive.hidden = true;
    entries.textContent = status.textContent = 'Loading updates…';
    try {
      await loadHistory(location.hostname,controller.signal,display);
    } catch {
      if (controller.signal.aborted) return;
      archive.hidden = true;
      entries.textContent = status.textContent = 'Couldn’t load daily updates. ';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.textContent = 'Try again';
      retry.addEventListener('click',load);
      entries.append(retry);
    }
  }

  function open() {
    if (dialog.open) return;
    previousHash = location.hash==='#updates' ? '' : location.hash;
    history.replaceState(null,'','#updates');
    dialog.showModal();
    load();
  }

  button.addEventListener('click',open);
  dialog.querySelector('#close-updates').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('click',event=>{if (event.target===dialog) dialog.close();});
  dialog.addEventListener('close',()=>{
    request?.abort();
    if (location.hash==='#updates') history.replaceState(null,'',location.pathname+location.search+previousHash);
  });
  older.addEventListener('click',()=>showDay(picker.selectedIndex+1));
  newer.addEventListener('click',()=>showDay(picker.selectedIndex-1));
  picker.addEventListener('change',()=>showDay(picker.selectedIndex));
  entries.addEventListener('error',event=>{if (event.target.tagName==='IMG') event.target.remove();},true);
  entries.addEventListener('click',event=>{
    const link = event.target.closest('a[data-update-game]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button!==0) return;
    event.preventDefault();
    dialog.close();
    selectGame(link.dataset.updateGame);
  });
  if (location.hash==='#updates') open();
}
