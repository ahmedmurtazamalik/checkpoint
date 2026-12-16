const clamp = (value, minimum, maximum) => Math.max(minimum, Math.min(value, maximum));
const mix = (from, to, progress) => from + (to - from) * progress;

function ease(elapsed, start, duration) {
  const t = clamp((elapsed - start) / duration, 0, 1);
  return t * t * (3 - 2 * t);
}

export function createFocusMotion(fromZoom, toZoom, distance, minimumZoom) {
  // Measure travel in viewport lengths. Pull back enough to make a distant
  // move legible, and stay at the current scale for nearby moves.
  const travelZoom = Math.min(fromZoom, toZoom, Math.max(minimumZoom, 1 / distance));
  const zoomOutStops = Math.log2(fromZoom / travelZoom);
  const zoomInStops = Math.log2(toZoom / travelZoom);
  const zoomOutTime = Math.min(830, 170 * Math.min(1, zoomOutStops) + 95 * zoomOutStops);
  const zoomInTime = Math.min(990, 260 * Math.min(1, zoomInStops) + 108 * zoomInStops);
  const panStart = zoomOutTime * .65;
  const screenDistance = distance * travelZoom;
  const panTime = distance > 0 ? Math.min(340 + 155 * screenDistance, 590) : 0;
  const zoomInStart = Math.max(zoomOutTime, panStart + panTime * .72 * Math.min(1, screenDistance));

  return {
    fromZoom, travelZoom, toZoom, zoomOutTime, zoomInStart, zoomInTime, panStart, panTime,
    duration: Math.max(panStart + panTime, zoomInStart + zoomInTime), elapsed: 0, lastFrame: null,
  };
}

export function stepFocusMotion(motion, time) {
  const {fromZoom, travelZoom, toZoom, zoomOutTime, zoomInStart, zoomInTime, panStart, panTime} = motion;
  motion.lastFrame ??= time;
  // A stalled frame should not skip the visible camera movement.
  motion.elapsed += clamp(time - motion.lastFrame, 0, 100);
  motion.lastFrame = time;
  if (motion.elapsed >= motion.duration) return {pan: 1, zoom: toZoom, done: true};
  if (motion.elapsed === 0) return {pan: 0, zoom: fromZoom, done: false};

  const pan = panTime ? ease(motion.elapsed, panStart, panTime) : 1;
  const zoomingOut = motion.elapsed < zoomOutTime;
  const zoomProgress = zoomingOut ? ease(motion.elapsed, 0, zoomOutTime)
    : zoomInTime ? ease(motion.elapsed, zoomInStart, zoomInTime) : 1;
  // Equal fractions of motion should change the scale by equal ratios.
  const startZoom = zoomingOut ? fromZoom : travelZoom;
  const endZoom = zoomingOut ? travelZoom : toZoom;
  const zoom = Math.exp(mix(Math.log(startZoom), Math.log(endZoom), zoomProgress));
  return {pan, zoom, done: false};
}
