import {clippedImageRect} from './theme-cartography.js?v=16';
import {rasterDetailOpacity} from './raster-clarity.js?v=2';

const CACHE_SIZE = 3;
const FORMAT = 'checkpoint-theme-backgrounds-v1';
const ASSET = /^\.\/theme-assets\/registered\/[a-z-]+\.webp(?:\?v=[a-z0-9-]+)?$/i;

/** Draw a finite illustration in the coordinate space of the packed overview. */
export class RegisteredBackground {
  constructor({imageFactory=()=>new Image(),redraw=()=>{}}={}) {
    this.imageFactory = imageFactory;
    this.redraw = redraw;
    this.images = new Map();
  }

  setBaseline(descriptor) {
    if (descriptor === this.descriptor) return;
    this.destroy();
    this.descriptor = descriptor;
    const world = descriptor?.world;
    if (descriptor?.format === FORMAT && descriptor.themes && world &&
        [world.x, world.y, world.width, world.height].every(Number.isFinite) &&
        world.width > 0 && world.height > 0) {
      this.world = world;
      this.themes = descriptor.themes;
    }
    this.setTheme(this.theme);
  }

  setTheme(theme) {
    this.theme = theme;
    this.active = null;
    const url = this.themes?.[theme];
    if (typeof url !== 'string' || !ASSET.test(url)) return;

    const cached = this.images.get(url);
    if (cached) {
      this.images.delete(url);
      this.images.set(url, cached);
      this.active = cached;
      return;
    }

    const image = this.imageFactory();
    if (!image) return;
    const entry = {image, status: 'loading'};
    this.images.set(url, entry);
    this.active = entry;
    if (this.images.size > CACHE_SIZE) {
      const oldest = this.images.keys().next().value;
      const expired = this.images.get(oldest).image;
      expired.onload = expired.onerror = null;
      this.images.delete(oldest);
    }
    const settle = status => {
      entry.status = status;
      image.onload = image.onerror = null;
      if (this.active === entry) this.redraw();
    };
    image.onload = () => settle(image.naturalWidth > 0 && image.naturalHeight > 0 ? 'ready' : 'failed');
    image.onerror = () => settle('failed');
    image.decoding = 'async';
    image.src = url;
  }

  readyFor(theme) {
    return this.theme === theme && this.active?.status === 'ready';
  }

  replacesLegacyFor(theme) {
    const status = this.active?.status;
    return this.theme === theme && (status === 'loading' || status === 'ready');
  }

  draw(ctx, map) {
    if (!this.readyFor(map.theme)) return false;
    const {image} = this.active;
    const opacity = rasterDetailOpacity(this.world, image, map.camera, map.overviewZoom);
    if (!opacity) return false;
    const rect = clippedImageRect(this.world, map.camera, map.width, map.height,
                                  image.naturalWidth, image.naturalHeight);
    if (!rect) return false;

    ctx.save();
    ctx.globalAlpha = opacity;
    ctx.globalCompositeOperation = 'source-over';
    ctx.filter = 'none';
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(image, rect.sx, rect.sy, rect.sw, rect.sh, rect.x, rect.y, rect.width, rect.height);
    ctx.restore();
    return true;
  }

  destroy() {
    for (const {image} of this.images.values()) image.onload = image.onerror = null;
    this.images.clear();
    this.active = this.descriptor = this.themes = this.world = null;
  }
}
