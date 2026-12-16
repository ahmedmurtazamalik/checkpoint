export function chooseDrawing(value) {
  return value < .55 ? 'gamepad' : value < .9 ? 'orbit' : 'egg';
}

export function installSkywriting(symbol, launch) {
  let clicks = 0, lastClick = 0, flying = false;
  document.addEventListener('click', event => {
    if (clicks && !symbol.contains(event.target)) clicks = 0;
  }, true);
  symbol.addEventListener('click', async event => {
    if (event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.defaultPrevented) {
      clicks = 0;
      return;
    }
    event.preventDefault();
    if (flying) return;
    clicks = event.timeStamp - lastClick > 2000 ? 1 : clicks + 1;
    lastClick = event.timeStamp;
    if (clicks !== 7) return;
    clicks = 0;
    flying = true;
    try {
      await launch(symbol, chooseDrawing(Math.random()));
    } finally {
      flying = false;
    }
  });
}

export function ease(t, start, end) {
  const x = Math.max(0, Math.min(1, (t - start) / (end - start)));
  return x * x * (3 - 2 * x);
}

// The arrow settles before the flourish. Let the smoke lift first, then
// finish bringing the live map back while the drawing is already invisible.
export function skywritingFrame(t) {
  return {
    arrow: ease(t, 0, .08) * (1 - ease(t, 4.78, 4.94)),
    flight: ease(t, .23, .63) * (1 - ease(t, 4.18, 4.78)),
    ink: 1 - ease(t, 5.65, 7),
    shade: ease(t, .08, .94) * (1 - ease(t, 5.84, 7.25)),
  };
}

export async function playSkywriting(symbol, drawing, map) {
  // Keep all path sampling, canvas allocation and drawing code off the startup path.
  const {createScene} = await import('./skywriting-art.js?v=3');
  if (document.hidden || !symbol.isConnected) return;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const reduced = motion.matches;
  const layer = document.createElement('div');
  layer.className = 'skywriting';
  layer.dataset.drawing = drawing;
  layer.setAttribute('aria-hidden', 'true');
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  layer.append(canvas);
  const arrow = symbol.querySelector('svg path:nth-child(2)');
  const rect = arrow.getBoundingClientRect();
  // Tsushima has a crest instead of the usual compass. Its center still
  // anchors both ends of the flight without displacing the crest.
  const box = rect.width ? rect : symbol.getBoundingClientRect();
  const home = {x: box.left + box.width / 2, y: box.top + box.height / 2};
  layer.style.setProperty('--home-x', home.x + 'px');
  layer.style.setProperty('--home-y', home.y + 'px');
  layer.style.setProperty('--map-bg', map.palette.bg);
  const draw = createScene(ctx, {
    drawing, map, home, arrow, arrowWidth: rect.width, width: innerWidth, height: innerHeight,
  });
  const listeners = new AbortController();
  const {signal} = listeners;
  const originalOpacity = arrow.style.opacity;
  let frame, elapsed = 0, last, ending;
  document.body.append(layer);
  try {
    await new Promise((resolve, reject) => {
      function dismiss() { ending ??= elapsed; }
      window.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
          event.stopPropagation();
          dismiss();
        }
      }, {capture:true, signal});
      function dismissOutside(event) {
        if (!symbol.contains(event.target)) dismiss();
      }
      window.addEventListener('pointerdown', dismissOutside, {capture:true, signal});
      window.addEventListener('click', dismissOutside, {capture:true, signal});
      window.addEventListener('resize', dismiss, {signal});
      window.addEventListener('pagehide', () => resolve(), {signal});
      document.addEventListener('visibilitychange', () => { if (document.hidden) resolve(); }, {signal});
      motion.addEventListener('change', dismiss, {signal});
      function tick(now) {
        try {
          // Limit the distance travelled in one frame after a main-thread stall.
          elapsed += Math.min(64, now - (last ?? now)) / 1000;
          last = now;
          const fade = ending === undefined ? 1 : 1 - ease(elapsed, ending, ending + .38);
          if (elapsed >= (reduced ? 2.5 : 7.25) || !fade) return resolve();
          if (reduced) {
            if (!elapsed) {
              layer.style.setProperty('--shade', '.76');
              draw(5.6, skywritingFrame(5.6));
            }
            layer.style.opacity = fade * ease(elapsed, 0, .45) * (1 - ease(elapsed, 1.55, 2.5));
          } else {
            const state = skywritingFrame(elapsed);
            layer.style.setProperty('--shade', .76 * state.shade);
            layer.classList.toggle('is-dimmed', state.shade * fade > .45);
            // Fade the entire drawing together. Individual translucent puffs
            // otherwise leave brighter patches where their edges overlap.
            canvas.style.opacity = state.ink;
            if (ending !== undefined) layer.style.opacity = fade;
            // Swap at identical coordinates, with a short crossfade on touchdown.
            arrow.style.opacity = 1 - fade * state.arrow;
            draw(elapsed, state);
          }
          frame = requestAnimationFrame(tick);
        } catch (error) { reject(error); }
      }
      frame = requestAnimationFrame(tick);
    });
  } finally {
    cancelAnimationFrame(frame);
    listeners.abort();
    arrow.style.opacity = originalOpacity;
    layer.remove();
  }
}
