const TAU = Math.PI * 2;
const SURFACE_SIZE = 208;
const SURFACE_RADIUS = SURFACE_SIZE / 2 - 1;
const TEXTURE_WIDTH = 480;
const TEXTURE_HEIGHT = 240;
const ATLAS_TEXTURE = new URL('./theme-assets/atlas-background.webp', import.meta.url).href;

function ease(start, end, value) {
  const t = Math.max(0, Math.min(1, (value - start) / (end - start)));
  return t * t * (3 - 2 * t);
}

function direction(longitude, latitude) {
  const parallel = Math.cos(latitude);
  return [parallel * Math.sin(longitude), Math.sin(latitude), parallel * Math.cos(longitude)];
}

function trace(count, pointAt) {
  return Array.from({length: count + 1}, (_, i) => direction(...pointAt(i / count)));
}

function makeLinework() {
  const latitudeLines = [-60, -40, -20, 0, 20, 40, 60].map(degrees =>
    trace(96, t => [t * TAU, degrees * Math.PI / 180]));
  const longitudeLines = Array.from({length: 12}, (_, i) =>
    trace(48, t => [i * TAU / 12, (t - .5) * Math.PI]));
  const coastlines = [];
  const islands = [
    [-.68, .26, .28, .24], [.43, -.32, .39, .30], [1.34, .49, .34, .19],
    [-1.45, -.43, .22, .26], [2.39, -.37, .56, .32], [-2.67, .37, .34, .24],
  ];
  for (const [longitude, latitude, width, height] of islands) {
    for (const size of [1, .82, .65, .48]) {
      coastlines.push(trace(58, t => {
        const angle = t * TAU;
        const outline = size * (1 + .16 * Math.sin(angle * 3 + longitude) +
          .085 * Math.cos(angle * 5 - latitude * 3));
        return [
          longitude + Math.cos(angle) * width * outline,
          latitude + Math.sin(angle) * height * outline,
        ];
      }));
    }
  }

  return {latitudeLines, longitudeLines, coastlines};
}

function makeSurfaceSamples() {
  // Precompute view-space normals and light once, at a bounded resolution.
  const offsets = [];
  const values = [];
  for (let row = 0; row < SURFACE_SIZE; row++) {
    const y = (SURFACE_SIZE / 2 - row - .5) / SURFACE_RADIUS;
    for (let column = 0; column < SURFACE_SIZE; column++) {
      const x = (column + .5 - SURFACE_SIZE / 2) / SURFACE_RADIUS;
      const distanceSquared = x * x + y * y;
      if (distanceSquared > 1) continue;
      const z = Math.sqrt(1 - distanceSquared);
      const light = Math.max(0, -.48 * x + .47 * y + .74 * z);
      const glow = light ** 9;
      const rim = (1 - z) ** 3 * (.45 + .55 * light);
      offsets.push((row * SURFACE_SIZE + column) * 4);
      values.push(x, y, z, .51 + .65 * light, glow, rim);
    }
  }
  return {offsets: Uint32Array.from(offsets), values: Float32Array.from(values)};
}

function wrapTextureSeam(pixels) {
  // The source is a flat illustration. Blend its first and last columns to a
  // common color so the seam stays quiet when it rotates into view.
  const edge = TEXTURE_WIDTH >> 4;
  for (let row = 0; row < TEXTURE_HEIGHT; row++) {
    const first = row * TEXTURE_WIDTH * 4;
    const last = first + (TEXTURE_WIDTH - 1) * 4;
    for (let channel = 0; channel < 3; channel++) {
      const midpoint = (pixels[first + channel] + pixels[last + channel]) * .5;
      for (let i = 0; i < edge; i++) {
        const a = first + i * 4 + channel;
        const b = last - i * 4 + channel;
        const blend = 1 - ease(0, edge, i);
        pixels[a] += (midpoint - pixels[a]) * blend;
        pixels[b] += (midpoint - pixels[b]) * blend;
      }
    }
  }
}

function drawBackdrop(ctx, width, height, cx, cy, radius, palette) {
  const light = ctx.createRadialGradient(cx, cy, 0, cx, cy, Math.max(radius * 1.58, Math.min(width, height) * .68));
  light.addColorStop(0, '#173e4c');
  light.addColorStop(.53, '#10202f');
  light.addColorStop(1, palette?.bg ?? '#0c0f14');
  ctx.fillStyle = light;
  ctx.fillRect(0, 0, width, height);

  // Small fixed flecks suggest a printed survey. Keep them outside the disc
  // and significantly dimmer than game markers.
  ctx.fillStyle = '#c9e6f641';
  for (let i = 0; i < 93; i++) {
    const x = ((i * 79.37 + 19.45) % 151) * width / 151;
    const y = ((i * 47.67 + 29.19) % 147) * height / 147;
    if ((x - cx) ** 2 + (y - cy) ** 2 < radius ** 2 * 1.22) continue;
    const size = i % 11 === 0 ? 1.02 : .56;
    ctx.fillRect(x, y, size, size);
  }
}

function drawLinework(ctx, lines, cx, cy, radius, cyaw, syaw, cpitch, spitch) {
  for (const line of lines) {
    let started = false;
    for (const [x, y, z] of line) {
      const depth = syaw * x + cyaw * z;
      if (cpitch * depth + spitch * y < .012) {
        started = false;
        continue;
      }
      const sx = cx + (cyaw * x - syaw * z) * radius;
      const sy = cy - (cpitch * y - spitch * depth) * radius;
      if (started) ctx.lineTo(sx, sy);
      else ctx.moveTo(sx, sy);
      started = true;
    }
  }
}

function drawRim(ctx, cx, cy, radius, amount, width, height) {
  const halo = ctx.createRadialGradient(cx, cy, radius * .92, cx, cy, radius * 1.24);
  halo.addColorStop(0, '#77dbd900');
  halo.addColorStop(.26, '#70d4d841');
  halo.addColorStop(.58, '#3b93bb13');
  halo.addColorStop(1, '#3b93bb00');
  ctx.fillStyle = halo;
  ctx.fillRect(cx - radius * 1.24, cy - radius * 1.24, radius * 2.48, radius * 2.48);

  ctx.strokeStyle = '#a9f4e6a8';
  ctx.lineWidth = .9;
  ctx.beginPath();
  ctx.arc(cx, cy, radius, 0, TAU);
  ctx.stroke();

  // A calibrated armillary ring belongs to the full view. Keep it clear of
  // the content when the globe is tightly zoomed.
  if (radius > Math.min(width, height) * .63 || radius < 24) return;
  const outer = radius + Math.min(radius * .091, 22);
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(-.26 * (1 - amount));
  ctx.lineWidth = .65;
  ctx.strokeStyle = '#abc6d429';
  ctx.beginPath();
  ctx.arc(0, 0, outer, 0, TAU);
  ctx.stroke();

  ctx.beginPath();
  for (let i = 0; i < 120; i++) {
    const angle = TAU * i / 120;
    const x = Math.cos(angle), y = Math.sin(angle);
    const inner = outer - (i % 10 === 0 ? 6 : i % 5 === 0 ? 3.8 : 1.9);
    ctx.moveTo(x * inner, y * inner);
    ctx.lineTo(x * outer, y * outer);
  }
  ctx.strokeStyle = '#accbd14c';
  ctx.stroke();

  ctx.lineWidth = 1;
  ctx.strokeStyle = '#c2dfae97';
  ctx.beginPath();
  ctx.arc(0, 0, outer + 3, -.92, -.44);
  ctx.moveTo(Math.cos(2.37) * (outer + 3), Math.sin(2.37) * (outer + 3));
  ctx.arc(0, 0, outer + 3, 2.37, 2.63);
  ctx.stroke();
  ctx.restore();
}

function drawSweep(ctx, cx, cy, radius, amount, opacity) {
  if (amount <= .16 || amount >= .93) return;
  const swing = (amount - .16) / .77;
  const pulse = Math.sin(Math.PI * swing);
  const tilt = -.27;
  const y = (swing * 2 - 1) * radius * .94;
  const reach = Math.sqrt(radius * radius - y * y);
  if (reach <= 1) return;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(tilt);
  ctx.globalAlpha = opacity * pulse;
  const line = ctx.createLinearGradient(-reach, 0, reach, 0);
  line.addColorStop(0, '#78ded500');
  line.addColorStop(.45, '#95feeddf');
  line.addColorStop(1, '#78ded500');
  ctx.strokeStyle = line;
  ctx.lineWidth = 1.25;
  ctx.shadowColor = '#80e9d8';
  ctx.shadowBlur = 11;
  ctx.beginPath();
  ctx.moveTo(-reach, y);
  ctx.lineTo(reach, y);
  ctx.stroke();
  ctx.restore();
}

/** The Atlas globe's decoration only. Geometry, game marks, and input live in the map. */
export class AtlasGlobeArt {
  constructor({redraw} = {}) {
    this.redraw = redraw;
  }

  initialize() {
    if (this.surface || typeof document === 'undefined') return;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = SURFACE_SIZE;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    this.surface = {canvas, ctx, image: ctx.createImageData(SURFACE_SIZE, SURFACE_SIZE)};
    this.samples = makeSurfaceSamples();
    this.linework = makeLinework();

    if (typeof Image !== 'function') return;
    const art = this.art = new Image();
    art.decoding = 'async';
    art.onload = () => {
      const texture = document.createElement('canvas');
      texture.width = TEXTURE_WIDTH;
      texture.height = TEXTURE_HEIGHT;
      const paint = texture.getContext('2d', {willReadFrequently: true});
      if (!paint) return;
      paint.drawImage(art, 0, 0, TEXTURE_WIDTH, TEXTURE_HEIGHT);
      try {
        this.texture = paint.getImageData(0, 0, TEXTURE_WIDTH, TEXTURE_HEIGHT).data;
        wrapTextureSeam(this.texture);
      } catch {
        // The sphere still has its lighting and linework if artwork is unavailable.
        return;
      }
      this.orientation = null;
      this.redraw?.();
    };
    art.src = ATLAS_TEXTURE;
  }

  paintSurface(yaw, pitch, cyaw, syaw, cpitch, spitch) {
    if (!this.surface || (yaw === this.orientation?.yaw && pitch === this.orientation?.pitch)) return;

    const {ctx, image} = this.surface;
    const {offsets, values} = this.samples;
    const texture = this.texture;
    const pixels = image.data;
    for (let i = 0, sample = 0; i < offsets.length; i++, sample += 6) {
      const offset = offsets[i];
      const x = values[sample], y = values[sample + 1], z = values[sample + 2];
      const shade = values[sample + 3], gloss = values[sample + 4], rim = values[sample + 5];
      let r = 15, g = 31, b = 43;
      if (texture) {
        const depth = cpitch * z - spitch * y;
        const longitude = Math.atan2(cyaw * x + syaw * depth, -syaw * x + cyaw * depth);
        const latitude = Math.asin(Math.max(-1, Math.min(1, cpitch * y + spitch * z)));
        const u = Math.min(TEXTURE_WIDTH - 1, Math.floor((longitude / TAU + .5) * TEXTURE_WIDTH));
        const v = Math.min(TEXTURE_HEIGHT - 1, Math.floor((.5 - latitude / Math.PI) * TEXTURE_HEIGHT));
        const index = (v * TEXTURE_WIDTH + u) * 4;
        r = 13 + texture[index] * .97;
        g = 23 + texture[index + 1] * 1.2;
        b = 34 + texture[index + 2] * 1.23;
      }
      pixels[offset] = r * shade + gloss * 9 + rim * 13;
      pixels[offset + 1] = g * shade + gloss * 21 + rim * 45;
      pixels[offset + 2] = b * shade + gloss * 21 + rim * 53;
      pixels[offset + 3] = 255;
    }
    ctx.putImageData(image, 0, 0);
    this.orientation = {yaw, pitch};
  }

  draw(ctx, {width, height, cx, cy, radius, yaw = 0, pitch = 0, amount, palette}) {
    if (amount <= 0 || width <= 0 || height <= 0 || radius <= 0) return;
    this.initialize();
    const cyaw = Math.cos(yaw), syaw = Math.sin(yaw);
    const cpitch = Math.cos(pitch), spitch = Math.sin(pitch);
    this.paintSurface(yaw, pitch, cyaw, syaw, cpitch, spitch);

    ctx.save();
    const opacity = ctx.globalAlpha;
    ctx.globalAlpha = opacity * ease(.03, .83, amount);
    drawBackdrop(ctx, width, height, cx, cy, radius, palette);

    const reveal = ease(.12, .91, amount);
    ctx.globalAlpha = opacity * reveal;
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, radius, 0, TAU);
    ctx.clip();
    if (this.surface) {
      const half = radius * SURFACE_SIZE / (2 * SURFACE_RADIUS);
      ctx.imageSmoothingEnabled = true;
      ctx.drawImage(this.surface.canvas, cx - half, cy - half, 2 * half, 2 * half);
    } else {
      ctx.fillStyle = '#142b39';
      ctx.fillRect(cx - radius, cy - radius, 2 * radius, 2 * radius);
    }

    if (this.linework) {
      const {latitudeLines, longitudeLines, coastlines} = this.linework;
      ctx.lineWidth = .62;
      ctx.strokeStyle = '#83c2cf45';
      ctx.beginPath();
      drawLinework(ctx, latitudeLines, cx, cy, radius, cyaw, syaw, cpitch, spitch);
      drawLinework(ctx, longitudeLines, cx, cy, radius, cyaw, syaw, cpitch, spitch);
      ctx.stroke();

      ctx.strokeStyle = '#8ddac66a';
      ctx.beginPath();
      drawLinework(ctx, coastlines, cx, cy, radius, cyaw, syaw, cpitch, spitch);
      ctx.stroke();
    }
    ctx.restore();

    drawRim(ctx, cx, cy, radius, amount, width, height);
    drawSweep(ctx, cx, cy, radius, amount, opacity);
    ctx.restore();
  }

  destroy() {
    if (this.art) this.art.onload = null;
    this.art = this.surface = this.samples = this.texture = this.linework = this.orientation = null;
  }
}
