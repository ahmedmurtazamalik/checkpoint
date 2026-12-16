import {coverImageRect} from './theme-cartography.js?v=17';

const TAU = Math.PI * 2;
const MARGIN = 32;
export const ATLAS_BACKGROUND_ASSET = './theme-assets/atlas-background.webp';

// Atmosphere lives below the game layers. Cache it at a bounded resolution;
// camera movement only shifts the finished sheet, without an animation loop.
export class AtlasBackground {
  constructor({imageFactory=()=>typeof Image==='function'?new Image():null, redraw}={}) {
    this.imageFactory = imageFactory;
    this.redraw = redraw;
  }

  loadImage(map) {
    if (this.image !== undefined) return;
    const image = this.image = this.imageFactory();
    if (!image) return;
    image.onload = () => {
      this.key = null;
      if (map.theme === 'atlas') {
        if (this.redraw) this.redraw();
        else map.needsDraw = true;
      }
    };
    image.decoding = 'async';
    image.src = ATLAS_BACKGROUND_ASSET;
  }

  draw(ctx, map) {
    if (map.theme !== 'atlas' || map.width <= 0 || map.height <= 0) return;
    this.loadImage(map);
    const {width, height} = map;
    const scale = Math.min(map.dpr || 1, 1.5, Math.sqrt(2500000 / ((width + MARGIN * 2) * (height + MARGIN * 2))));
    const key = `${width}:${height}:${scale}`;
    if (this.key !== key) {
      this.canvas ||= document.createElement('canvas');
      this.paint(width + MARGIN * 2, height + MARGIN * 2, scale);
      this.key = key;
    }
    const driftX = Math.tanh(map.camera.x * map.camera.zoom / 1800) * 16;
    const driftY = Math.tanh(map.camera.y * map.camera.zoom / 1800) * 16;
    ctx.save();
    ctx.globalAlpha = 1;
    ctx.drawImage(this.canvas, -MARGIN - driftX, -MARGIN - driftY, width + MARGIN * 2, height + MARGIN * 2);
    ctx.restore();
  }

  paint(width, height, scale) {
    const canvas = this.canvas;
    canvas.width = Math.ceil(width * scale);
    canvas.height = Math.ceil(height * scale);
    const ctx = canvas.getContext('2d');
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    const image = this.image;
    const rect = image && coverImageRect(image.naturalWidth, image.naturalHeight, width, height);
    if (rect) {
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(image, rect.sx, rect.sy, rect.sw, rect.sh, 0, 0, width, height);
      return;
    }
    ctx.fillStyle = '#0a1420';
    ctx.fillRect(0, 0, width, height);

    const glow = (x, y, rx, ry, color) => {
      ctx.save();
      ctx.translate(x * width, y * height);
      ctx.scale(rx * width, ry * height);
      const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
      gradient.addColorStop(0, color);
      gradient.addColorStop(1, 'transparent');
      ctx.fillStyle = gradient;
      ctx.fillRect(-1, -1, 2, 2);
      ctx.restore();
    };
    // Jewel-toned depth, like pigment suspended over a midnight survey sheet.
    // The broad colors remain visible on portrait screens as well as desktops.
    glow(.83, .19, .64, .68, '#236f828f');
    glow(.04, .79, .59, .68, '#5d458d9c');
    glow(.93, .94, .52, .63, '#236c7480');
    glow(.26, .07, .46, .42, '#263c6c6b');
    glow(.94, .05, .27, .37, '#ad84504a');
    glow(.13, .96, .42, .26, '#8061a65c');

    // Curved meridians make this a drawn chart rather than a flat color field.
    ctx.lineWidth = .6;
    ctx.strokeStyle = '#87b8c514';
    for (let i = -3; i <= 5; i++) {
      ctx.beginPath();
      ctx.moveTo(width * (.1 + i * .16), -height * .1);
      ctx.bezierCurveTo(width * (.43 + i * .09), height * .28, width * (.5 + i * .12), height * .74, width * (.14 + i * .2), height * 1.1);
      ctx.stroke();
    }
    for (let i = -1; i <= 7; i++) {
      const y = height * (.04 + i * .16);
      ctx.beginPath();
      ctx.moveTo(-width * .1, y);
      ctx.bezierCurveTo(width * .25, y - height * .15, width * .76, y + height * .13, width * 1.1, y - height * .05);
      ctx.stroke();
    }

    // Long aurora channels join the engraved landforms. Their soft underpainting
    // and narrow veins provide structure without introducing game-like points.
    const current = (offset, broad) => {
      ctx.beginPath();
      ctx.moveTo(-width * .12, height * (.96 + offset));
      ctx.bezierCurveTo(width * .17, height * (1.05 + offset), width * .29, height * (.61 + offset), width * .48, height * (.56 + offset));
      ctx.bezierCurveTo(width * .69, height * (.48 + offset), width * .7, height * (.12 + offset), width * 1.12, height * (.08 + offset));
      ctx.lineWidth = broad ? Math.min(width, height) * .018 : .7;
      ctx.strokeStyle = broad ? '#5f9fbc07' : '#93c8d01a';
      ctx.stroke();
    };
    for (let i = 0; i < 20; i++) current((i - 10) * .011, i % 3 === 0);

    // Layered, irregular coastlines and nested elevations give the Atlas its
    // own illustrated geography. Fixed samples keep paint work predictable.
    const landform = ({x, y, rx, ry, phase, ink, pigment}) => {
      const trace = (level) => {
        ctx.beginPath();
        for (let i = 0; i <= 144; i++) {
          const angle = i * TAU / 144;
          const coast = 1 + Math.sin(angle * 3 + phase) * .17 + Math.cos(angle * 5 - phase * .7) * .095 + Math.sin(angle * 9 + phase * 1.8) * .042;
          const fold = Math.sin(angle * 4 + level * 5 + phase) * .027;
          const radius = level * (coast + fold);
          const px = width * (x + Math.cos(angle) * rx * radius);
          const py = height * (y + Math.sin(angle) * ry * radius);
          if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
        }
        ctx.closePath();
      };
      trace(1);
      const fill = ctx.createLinearGradient(width * (x - rx), height * (y - ry), width * (x + rx), height * (y + ry));
      fill.addColorStop(0, pigment);
      fill.addColorStop(1, '#11202b08');
      ctx.fillStyle = fill;
      ctx.fill();
      for (let i = 0; i < 15; i++) {
        trace(1.08 - i * .059);
        ctx.strokeStyle = `${ink}${i % 4 === 0 ? '36' : '19'}`;
        ctx.lineWidth = i % 4 === 0 ? .85 : .55;
        ctx.stroke();
      }
      // Small sloping engraving strokes provide coast relief, never filled dots.
      ctx.strokeStyle = `${ink}22`;
      ctx.lineWidth = .6;
      for (let i = 0; i < 52; i++) {
        const angle = i * TAU / 52;
        const radius = 1.01 + Math.sin(angle * 3 + phase) * .17 + Math.cos(angle * 5 - phase * .7) * .095 + Math.sin(angle * 9 + phase * 1.8) * .042;
        const px = width * (x + Math.cos(angle) * rx * radius);
        const py = height * (y + Math.sin(angle) * ry * radius);
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px + Math.cos(angle + .3) * rx * width * .037, py + Math.sin(angle + .3) * ry * height * .037);
        ctx.stroke();
      }
    };
    for (const land of [
      {x:.06, y:.24, rx:.22, ry:.31, phase:1.3, ink:'#88a9c8', pigment:'#37557942'},
      {x:.19, y:.86, rx:.25, ry:.25, phase:3.8, ink:'#b7a2d9', pigment:'#70548c58'},
      {x:.94, y:.57, rx:.24, ry:.34, phase:2.4, ink:'#7fc8c4', pigment:'#387f8057'},
      {x:.72, y:1.03, rx:.2, ry:.2, phase:4.7, ink:'#8bb9bb', pigment:'#397f7844'},
    ]) landform(land);

    // A calm central basin keeps the bright game markers and labels foremost.
    glow(.5, .49, .5, .59, '#07111d70');

    // Deterministic fine grain and tiny, dim flecks stay distinct from games.
    let seed = 9471;
    const random = () => {seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296;};
    const grain = document.createElement('canvas');
    grain.width = grain.height = 128;
    const grainCtx = grain.getContext('2d');
    const pixels = grainCtx.createImageData(128, 128);
    for (let i = 0; i < pixels.data.length; i += 4) {
      pixels.data[i] = pixels.data[i + 1] = pixels.data[i + 2] = random() > .5 ? 255 : 0;
      pixels.data[i + 3] = Math.floor(random() * 8);
    }
    grainCtx.putImageData(pixels, 0, 0);
    ctx.fillStyle = ctx.createPattern(grain, 'repeat');
    ctx.fillRect(0, 0, width, height);
    const count = Math.min(150, Math.round(width * height / 10000));
    for (let i = 0; i < count; i++) {
      const x = random() * width, y = random() * height;
      ctx.fillStyle = `rgba(181,210,221,${.07 + random() * .1})`;
      ctx.fillRect(x, y, .65, .65);
    }

    // An armillary globe is the main cartographic landmark. The planetary disc
    // has its own shading and fine graticule, with brass and sea-glass rings.
    const radius = Math.min(width * .21, height * .29);
    ctx.save();
    ctx.translate(width * .86, height * .23);
    const sphere = ctx.createRadialGradient(-radius * .4, -radius * .48, 0, 0, 0, radius);
    sphere.addColorStop(0, '#81a3a02b');
    sphere.addColorStop(.55, '#36747c19');
    sphere.addColorStop(1, '#07131f48');
    ctx.beginPath();
    ctx.arc(0, 0, radius * .88, 0, TAU);
    ctx.fillStyle = sphere;
    ctx.fill();
    ctx.save();
    ctx.clip();
    ctx.strokeStyle = '#a1c1c82a';
    ctx.lineWidth = .55;
    for (let i = -3; i <= 3; i++) {
      ctx.beginPath();
      ctx.ellipse(0, i * radius * .215, radius * .89, radius * (.15 + Math.abs(i) * .012), -.26, 0, TAU);
      ctx.stroke();
    }
    for (const ratio of [.18, .47, .74]) {
      ctx.beginPath();
      ctx.ellipse(0, 0, radius * ratio, radius * .89, -.26, 0, TAU);
      ctx.stroke();
    }
    ctx.restore();
    ctx.strokeStyle = '#a2c5c84a';
    ctx.lineWidth = .65;
    for (const factor of [.88, 1, 1.055]) {
      ctx.beginPath();
      ctx.arc(0, 0, radius * factor, 0, TAU);
      ctx.stroke();
    }
    ctx.strokeStyle = '#c3aa7652';
    for (let i = 0; i < 120; i++) {
      const angle = i * TAU / 120, inner = radius * (i % 10 ? .982 : .936);
      ctx.beginPath();
      ctx.moveTo(Math.cos(angle) * inner, Math.sin(angle) * inner);
      ctx.lineTo(Math.cos(angle) * radius, Math.sin(angle) * radius);
      ctx.stroke();
    }
    ctx.strokeStyle = '#a7d0ce4a';
    ctx.beginPath();
    ctx.ellipse(0, 0, radius * 1.38, radius * .34, -.55, 0, TAU);
    ctx.stroke();
    ctx.strokeStyle = '#c3aa7630';
    ctx.beginPath();
    ctx.ellipse(0, 0, radius * 1.38, radius * .36, -.55, 0, TAU);
    ctx.stroke();
    ctx.setLineDash([2, 7]);
    ctx.strokeStyle = '#a2c5c82a';
    ctx.beginPath();
    ctx.arc(0, 0, radius * 1.21, -.45, Math.PI * 1.4);
    ctx.stroke();
    ctx.restore();

    // A second, cropped survey rose balances the globe across the composition.
    ctx.save();
    ctx.translate(width * .07, height * .91);
    const rose = Math.min(width * .13, height * .18);
    ctx.strokeStyle = '#b2a1d33b';
    ctx.lineWidth = .7;
    for (const factor of [1, 1.08, 1.5]) {
      ctx.beginPath();
      ctx.arc(0, 0, rose * factor, 0, TAU);
      ctx.stroke();
    }
    for (let i = 0; i < 16; i++) {
      const angle = i * TAU / 16 - Math.PI / 2;
      const length = rose * (i % 4 === 0 ? .93 : i % 2 === 0 ? .67 : .42);
      ctx.beginPath();
      ctx.moveTo(Math.cos(angle - .09) * rose * .15, Math.sin(angle - .09) * rose * .15);
      ctx.lineTo(Math.cos(angle) * length, Math.sin(angle) * length);
      ctx.lineTo(Math.cos(angle + .09) * rose * .15, Math.sin(angle + .09) * rose * .15);
      ctx.closePath();
      ctx.fillStyle = i % 2 === 0 ? '#b8a4ce1c' : '#b8a4ce0a';
      ctx.fill();
      ctx.stroke();
    }
    ctx.restore();
  }

  destroy() {
    if (this.image) this.image.onload = null;
    this.image = null;
    this.canvas = null;
    this.key = null;
  }
}
