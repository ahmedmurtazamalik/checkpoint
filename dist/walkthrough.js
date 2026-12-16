const $ = selector => document.querySelector(selector);
const dialog = $('#walkthrough-dialog');
const card = $('.walkthrough-card');
const spotlight = $('#walkthrough-spotlight');
const skip = $('#walkthrough-skip');
const finish = $('#walkthrough-finish');
const about = $('#sources-dialog');
const replay = $('#replay-walkthrough');
const search = $('#search-input');
const results = $('#search-results');
const storageKey = 'checkpoint-walkthrough-seen';
const steps = [
  ['zoom', 'Zoom in', 'Each dot is a game. Press + to take a closer look.'],
  ['pan', 'Move the map', 'Drag the map in any direction, or use an arrow key.'],
  ['search', 'Find a game you love', 'Type a game title in the search box. Try “Portal” if you need an idea.'],
  ['matches', 'Follow a connection', 'Pick a title under Similar Games to open its own list of matches.'],
  ['refine', 'Personalize your matches', 'Open Refine map using the sliders button at the top.'],
  ['weights', 'What matters to you?', 'Move any slider to change how much that trait counts toward your matches.'],
  ['themes', 'Make the map yours', 'Open Themes using the layers button at the top.'],
  ['choose', 'Try a new theme', 'Select a different theme to change how the map looks.'],
];

let seen = false;
try { seen = localStorage.getItem(storageKey) === '1'; } catch {}
let previousFocus, restoreRefine, step, target, tourEvents;
let disabled = [];
let stepEvents;
const resize = new ResizeObserver(positionGuide);

function instruct(title, description) {
  $('#walkthrough-title').textContent = title;
  $('#walkthrough-description').textContent = description;
}

// Leave just the path to the real control active, including its scroll containers.
function isolate(node, active) {
  if (node === active || node.inert) return;
  if (node.contains(active)) {
    for (const child of node.children) isolate(child, active);
  } else if (node instanceof HTMLElement) {
    node.inert = true;
    disabled.push(node);
  }
}

function releaseTarget() {
  for (const node of disabled) node.inert = false;
  disabled = [];
  resize.disconnect();
  target = null;
}

function guide(node, focus = node, active = node) {
  releaseTarget();
  target = node;
  isolate($('.app-header'), active);
  isolate($('#map-stage'), active);
  resize.observe(card);
  if (node) resize.observe(node);
  if (focus && active) {
    const original = focus.getAttribute('aria-describedby');
    focus.setAttribute('aria-describedby', 'walkthrough-title walkthrough-description');
    stepEvents.signal.addEventListener('abort', () => {
      if (original) focus.setAttribute('aria-describedby', original);
      else focus.removeAttribute('aria-describedby');
    });
  }
  focus.focus({preventScroll: true});
  positionGuide();
}

function positionGuide() {
  if (!dialog.open) return;
  const view = window.visualViewport;
  const x = view?.offsetLeft ?? 0, y = view?.offsetTop ?? 0;
  const width = view?.width ?? innerWidth, height = view?.height ?? innerHeight;
  const gap = 16;
  dialog.classList.toggle('compact', height < 350 && (step === 'search' || step === 'pan'));
  const {offsetWidth: w, offsetHeight: h} = card;
  let cx = x + (width - w) / 2, cy = y + (height - h) / 2;
  spotlight.hidden = !target;
  if (target) {
    let {left, top, right, bottom} = target.getBoundingClientRect();
    if (step === 'search' && !results.hidden) {
      // The on-screen keyboard may occupy most of the layout viewport.
      const room = y + height - results.getBoundingClientRect().top - h - gap - 12;
      results.style.maxHeight = `${Math.max(80, Math.min(370, room))}px`;
      const list = results.getBoundingClientRect();
      left = Math.min(left, list.left);
      right = Math.max(right, list.right);
      bottom = list.bottom;
    }
    // Only illuminate the visible part of a scrollable list.
    const panel = target.closest('#detail-content, #refine-panel, #theme-panel');
    if (panel) {
      const bounds = panel.getBoundingClientRect();
      if (target.id === 'recommendations-list') top -= 32;
      top = Math.max(top, bounds.top);
      bottom = Math.min(bottom, bounds.bottom);
      if (top >= bottom) {
        top = bounds.top;
        bottom = bounds.bottom;
      }
    }
    if (step === 'pan') {
      left = 16;
      right = innerWidth - 16;
      top = y + h + gap * 2;
      bottom = $('.map-navigation').getBoundingClientRect().top - gap;
    }
    Object.assign(spotlight.style, {
      left: `${left - 5}px`, top: `${top - 5}px`,
      width: `${right - left + 10}px`, height: `${Math.max(0, bottom - top) + 10}px`,
    });
    const roomRight = x + width - right, roomLeft = left - x;
    if (Math.max(roomLeft, roomRight) >= w + gap * 2 && step !== 'search') {
      cx = roomLeft > roomRight ? left - w - gap : right + gap;
      cy = (top + bottom - h) / 2;
    } else {
      cx = (left + right - w) / 2;
      cy = top - y > y + height - bottom ? top - gap - h : bottom + gap;
    }
  }
  card.style.left = `${Math.max(x + 10, Math.min(cx, x + width - w - 10))}px`;
  card.style.top = `${Math.max(y + 10, Math.min(cy, y + height - h - 10))}px`;
}

function guideSearch(next, signal, prompt) {
  guide($('.search-wrap'), search);
  resize.observe(results);
  let choosing = false;
  const observer = new MutationObserver(() => {
    const ready = !results.hidden && !!results.querySelector('[data-result-index]');
    if (choosing !== ready) {
      choosing = ready;
      if (ready) instruct('Pick a search result', 'Select a game from the list, or press Enter to open the first result.');
      else prompt();
    }
    results.querySelector('[aria-selected="true"]')?.scrollIntoView({block: 'nearest'});
    positionGuide();
  });
  observer.observe(results, {childList: true, subtree: true, attributeFilter: ['hidden', 'aria-selected']});
  signal.addEventListener('abort', () => {
    observer.disconnect();
    results.style.removeProperty('max-height');
  });
  search.addEventListener('game-chosen', next, {signal});
}

function guideMatches(next, signal, prompt) {
  const detail = $('#detail-content');
  // A game and its recommendations arrive separately, replacing the list on retry.
  function checkMatches() {
    const list = $('#recommendations-list');
    const match = list?.querySelector('.recommendation-card');
    const retry = $('#retry-detail, #retry-recommendations');
    if (retry) {
      if (target === retry) return;
      instruct('Let’s try that again', 'Press Try again to reload the games.');
      retry.scrollIntoView({block: 'center'});
      guide(retry);
    } else if (!list || list.getAttribute('aria-busy') === 'true') {
      if (target === detail) return;
      instruct('Finding similar games…', 'Your matches will appear here.');
      guide(detail, $('#walkthrough-title'), null);
    } else if (match) {
      if (target === list) return;
      prompt();
      list.scrollIntoView({block: 'start'});
      guide(list, match);
      list.addEventListener('click', event => {
        if (event.target.closest('.recommendation-card')) next();
      }, {signal});
    } else if (list.querySelector('.empty-state')) {
      // Existing filters or zero weights can leave no recommendations on replay.
      const neighbors = $('#map-neighbors');
      neighbors.open = false;
      instruct('Look nearby instead', 'There are no matches with these settings. Open Map neighbors to check for nearby games.');
      guide(neighbors.querySelector('summary'));
      neighbors.addEventListener('toggle', () => { if (neighbors.open) next(); }, {signal});
    }
  }
  const observer = new MutationObserver(checkMatches);
  observer.observe(detail, {childList: true, subtree: true, attributeFilter: ['aria-busy']});
  signal.addEventListener('abort', () => observer.disconnect());
  checkMatches();
}

function showStep(index) {
  stepEvents?.abort();
  stepEvents = new AbortController();
  const {signal} = stepEvents;
  const next = () => { if (!signal.aborted) showStep(index + 1); };
  const [name, title, description] = steps[index] ?? [
    'done', 'You’re ready to explore', 'Select any dot to find more games. You can replay this tour from About.',
  ];
  step = document.body.dataset.tour = name;
  const done = step === 'done';
  skip.hidden = done;
  finish.hidden = !done;
  $('#walkthrough-step').textContent = done ? 'Tour complete' : `Step ${index + 1} of ${steps.length}`;
  $('.walkthrough-progress').style.setProperty('--progress', `${100 * Math.min(index + 1, steps.length) / steps.length}%`);
  const prompt = () => instruct(title, description);
  prompt();
  switch (step) {
    case 'zoom':
      guide($('#zoom-in'));
      target.addEventListener('click', next, {signal});
      break;
    case 'pan':
      guide($('#map-canvas'));
      target.addEventListener('map-pan', next, {signal});
      break;
    case 'search':
      guideSearch(next, signal, prompt);
      break;
    case 'matches':
      guideMatches(next, signal, prompt);
      break;
    case 'refine':
    case 'themes':
      guide($('#' + step + '-toggle'));
      target.addEventListener('click', event => {
        if (event.currentTarget.getAttribute('aria-expanded') === 'true') next();
      }, {signal});
      break;
    case 'weights': {
      $('#map-neighbors').open = false;
      const weights = $('.weight-controls');
      const values = new Map([...weights.querySelectorAll('input')].map(input => [input, input.value]));
      weights.scrollIntoView({block: 'start'});
      guide(weights, weights.querySelector('input'));
      weights.addEventListener('change', event => {
        if (values.get(event.target) === event.target.value) return;
        $('#close-refine').click();
        next();
      }, {signal});
      break;
    }
    case 'choose': {
      const initial = document.body.dataset.theme;
      const choice = $('[data-theme-choice][aria-pressed="false"]');
      choice.scrollIntoView({block: 'nearest'});
      guide($('.theme-options'), choice);
      // Leaving the globe commits the theme only after its transition ends.
      const observer = new MutationObserver(() => {
        if (document.body.dataset.theme === initial) return;
        $('#close-themes').click();
        next();
      });
      observer.observe(document.body, {attributeFilter: ['data-theme']});
      signal.addEventListener('abort', () => observer.disconnect());
      break;
    }
    case 'done':
      guide(null, finish);
      break;
  }
}

function onKey(event) {
  if (event.key === 'Escape' && !event.isComposing) {
    event.preventDefault();
    event.stopPropagation();
    dialog.close();
  }
}

// Inert clicks land on a parent. Keep them from dismissing results or blurring the task.
function guardPointer(event) {
  if (!event.isTrusted || card.contains(event.target) || target?.contains(event.target)) return;
  event.preventDefault();
  event.stopPropagation();
}

function openTour(focusOnClose = document.activeElement) {
  if (dialog.open) return;
  previousFocus = focusOnClose;
  restoreRefine = !$('#refine-panel').hidden;
  if (restoreRefine) $('#close-refine').click();
  if (!$('#theme-panel').hidden) $('#close-themes').click();
  $('.category-legend').open = false;
  $('#map-neighbors').open = false;
  dialog.show();
  showStep(0);
  tourEvents = new AbortController();
  const options = {capture: true, signal: tourEvents.signal};
  document.addEventListener('pointerdown', guardPointer, options);
  document.addEventListener('click', guardPointer, options);
  document.addEventListener('keydown', onKey, options);
  document.addEventListener('scroll', positionGuide, options);
  window.addEventListener('resize', positionGuide, options);
  window.visualViewport?.addEventListener('resize', positionGuide, options);
  window.visualViewport?.addEventListener('scroll', positionGuide, options);
}

dialog.addEventListener('close', () => {
  stepEvents.abort();
  tourEvents.abort();
  releaseTarget();
  delete document.body.dataset.tour;
  if (step === 'search') {
    search.blur();
    search.value = '';
    search.dispatchEvent(new Event('input'));
  }
  seen = true;
  try { localStorage.setItem(storageKey, '1'); } catch {}
  if (restoreRefine && $('#refine-panel').hidden && innerWidth > 1100) $('#refine-toggle').click();
  const focus = step === 'done' ? $('#map-canvas') : previousFocus;
  focus?.focus({preventScroll: true});
});

skip.addEventListener('click', () => dialog.close());
finish.addEventListener('click', () => dialog.close());
replay.addEventListener('click', () => {
  about.close();
  openTour($('#sources-button'));
});

function ready() {
  replay.disabled = false;
  if (seen || dialog.open || $('#updates-dialog').open) return;
  if (about.open) about.addEventListener('close', ready, {once: true});
  else openTour();
}

if (document.body.classList.contains('is-loaded')) ready();
else {
  replay.disabled = true;
  const observer = new MutationObserver(() => {
    if (!document.body.classList.contains('is-loaded')) return;
    observer.disconnect();
    ready();
  });
  observer.observe(document.body, {attributeFilter: ['class']});
}
