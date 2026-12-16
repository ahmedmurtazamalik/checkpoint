// The landscape frames the viewport. Game coordinates, filters and camera motion
// never enter the illustration, so a frame only needs to composite one sheet.
const PAPER = '#efebdf';
const INK = '#1b2020';
const MAX_PIXELS = 2_500_000;
const MAX_SIDE = 4096;
const VIEW_WIDTH = 1440;
const VIEW_HEIGHT = 900;

export class TsushimaBackground {
  draw(ctx, map) {
    const {width, height, dpr = 1} = map;
    if (map.theme !== 'tsushima' || width <= 0 || height <= 0) return;

    const density = Math.min(dpr || 1, 2, MAX_SIDE / Math.max(width, height),
      Math.sqrt(MAX_PIXELS / (width * height)));
    const w = Math.max(1, Math.floor(width * density));
    const h = Math.max(1, Math.floor(height * density));
    if (this.canvas?.width !== w || this.canvas?.height !== h) {
      this.canvas ||= document.createElement('canvas');
      this.canvas.width = w;
      this.canvas.height = h;
      const brush = this.canvas.getContext('2d', {alpha: false});
      brush.setTransform(w / width, 0, 0, h / height, 0, 0);
      paintLandscape(brush, width, height);
    }

    // The map's base fill is the same warm paper. Ease toward it to keep
    // game names readable when the user zooms into the edges of a cluster.
    const ratio = map.overviewZoom > 0 ? map.camera.zoom / map.overviewZoom : 1;
    ctx.save();
    ctx.globalAlpha = Math.max(.24, 1 - .28 * Math.log2(Math.max(1, ratio)));
    ctx.drawImage(this.canvas, 0, 0, width, height);
    ctx.restore();
  }

  destroy() {
    this.canvas = null;
  }
}

// Separate seeds keep the composition stable when a cropped layer is skipped.
function randomSource(seed) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
}

function oval(ctx, x, y, rx, ry, angle, color) {
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry, angle, 0, Math.PI * 2);
  ctx.fillStyle = color;
  ctx.fill();
}

function paper(ctx, width, height) {
  const random = randomSource(47365);
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, width, height);
  for (let i = 0; i < 420; i++) {
    oval(ctx, random() * width, random() * height, 5 + 92 * random(), 3 + 22 * random(),
      .36 * (random() - .5), random() < .5 ? '#fcfcf71a' : '#53472b07');
  }
  for (let i = 0; i < 650; i++) {
    oval(ctx, random() * width, random() * height, 1 + 9 * random(), .25 * random(),
      (random() - .5) * 3.1, random() < .5 ? '#fffefa39' : '#5c473614');
  }
}

function grain(ctx, width, height) {
  // A small repeated stipple avoids reading back the entire painted surface.
  const random = randomSource(2317);
  const tile = document.createElement('canvas');
  tile.width = tile.height = 128;
  const texture = tile.getContext('2d');
  const pixels = texture.createImageData(128, 128);
  const data = pixels.data;
  for (let i = 0; i < data.length; i += 4) {
    data[i] = data[i + 1] = data[i + 2] = random() < .5 ? 0 : 255;
    data[i + 3] = Math.floor(random() * 11);
  }
  texture.putImageData(pixels, 0, 0);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = ctx.createPattern(tile, 'repeat');
  ctx.fillRect(0, 0, width, height);
}

function sun(ctx) {
  const random = randomSource(2529300121);
  oval(ctx, 1269, 315, 87, 87, 0, '#bc3928');
  for (let i = 0; i < 16; i++) {
    oval(ctx, 1269 + (random() - .5) * 170, 315 + (random() - .5) * 135,
      random() * 66, .1 + random() * .37, 0, '#fef4e656');
  }
}

function birds(ctx) {
  const random = randomSource(1826862352);
  const bird = new Path2D('M-11 -6 Q-4 -4 0 0 Q4 -5 11 -4 Q6 -4 0 3 Q-4 -2 -11 -6');
  ctx.fillStyle = INK;
  for (let i = 0; i < 7; i++) {
    ctx.save();
    ctx.translate(1110 + random() * 93, 165 + random() * 98);
    ctx.scale(.4 + random() * .82, .4 + random() * .82);
    ctx.rotate(random() - .5);
    ctx.fill(bird);
    ctx.restore();
  }
}

// Split each hand-placed ridge into smaller ridges. The stopping distance is
// in artwork units so a denser display never adds more brush strokes.
function ridge(ctx, seed, anchors, base, color, roughness, strokeStep = 4) {
  const random = randomSource(seed);
  const points = [];
  function split([x, y], [endX, endY]) {
    const span = endX - x;
    if (span < 1.2) {
      points.push([x, y]);
      return;
    }
    const mid = [
      (x + endX) / 2 + (random() - .5) * .32 * span,
      (y + endY) / 2 + (random() - .5) * (span ** .8 * roughness * 3 + 1.1),
    ];
    split([x, y], mid);
    split(mid, [endX, endY]);
  }
  for (let i = 1; i < anchors.length; i++) split(anchors[i - 1], anchors[i]);
  points.push(anchors.at(-1));

  const top = Math.min(...anchors.map(point => point[1]));
  const wash = ctx.createLinearGradient(0, top, 0, base);
  wash.addColorStop(0, color);
  wash.addColorStop(.46, color + 'b0');
  wash.addColorStop(.97, color + '00');
  ctx.fillStyle = wash;
  ctx.beginPath();
  for (const [x, y] of points) ctx.lineTo(x, y);
  ctx.lineTo(anchors.at(-1)[0], base);
  ctx.lineTo(anchors[0][0], base);
  ctx.closePath();
  ctx.fill();
  if (!strokeStep) return points;

  ctx.save();
  ctx.clip();
  for (let i = 0; i < points.length; i += strokeStep) {
    const [x, y] = points[i];
    const depth = random() ** 2 * (base - y);
    const slope = -(.6 + (random() - .5) * .9) * depth;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x + random() * 21, y + 3);
    ctx.lineTo(x + slope + depth * (random() - .5) * .4, y + depth * .74);
    ctx.lineTo(x + slope, y + depth);
    ctx.fillStyle = random() > .45 ? '#1418172c' : '#f2f6ef23';
    ctx.fill();
    if (random() < .24) {
      oval(ctx, x + (random() - .5) * 15, y + 12, random() * 55, random() * 10,
        (random() - .5) * 3, '#080c0b10');
    }
  }
  ctx.restore();
  return points;
}

function forest(ctx, tree, points, density, size, color) {
  const random = randomSource(points.length);
  ctx.fillStyle = color;
  for (const [x, y] of points) {
    if (random() >= density) continue;
    const scale = size * (.16 + random() ** 2);
    ctx.save();
    ctx.translate(x, y + 5);
    ctx.scale(scale * (.76 + random() * .54), scale);
    ctx.rotate((random() - .5) * .34);
    ctx.fill(tree);
    ctx.restore();
  }
}

function pagoda(ctx) {
  const roof = new Path2D('M-40 -26 Q-34 -19 -23 -24 Q-9 -29 0 -38 Q12 -28 24 -24 Q37 -20 40 -26 L36 -17 Q-2 -12 -36 -17Z');
  const columns = new Path2D('M-32 -16L-29 -10 M32 -16L29 -10 M-25 -15V-1H25V-15 M-31 -4H31M-31 -8H31');
  const tiles = new Path2D('M-35 -21 Q-22 -19 -5 -31 M6 -30Q17 -23 30 -21');
  ctx.save();
  ctx.translate(1225, 491);
  ctx.scale(1.05, 1.05);
  for (let floor = 0; floor < 5; floor++) {
    ctx.save();
    ctx.translate(0, -floor * 20.5);
    ctx.scale(1 - floor * .078, 1);
    ctx.fillStyle = INK;
    ctx.fillRect(-23, -20, 46, 21);
    ctx.fillStyle = floor === 0 ? '#cecdc2' : '#827e76';
    for (let x = -19; x < 20; x += 5) ctx.fillRect(x, -14, 2.4, 7);
    ctx.fillStyle = ctx.strokeStyle = INK;
    ctx.fill(roof);
    ctx.lineWidth = 1.35;
    ctx.stroke(columns);
    for (let x = -30; x < 31; x += 4) ctx.fillRect(x, -9, 1, 5);
    ctx.strokeStyle = '#878680';
    ctx.lineWidth = .8;
    ctx.stroke(tiles);
    ctx.restore();
  }
  ctx.fillStyle = INK;
  ctx.fill(new Path2D('M-2 -115 L0 -151 L2 -115Z'));
  for (let i = 0; i < 7; i++) oval(ctx, 0, -121 - i * 2.7, 3.1 - i * .25, 1.1, 0, INK);
  ctx.restore();
}

function mountains(ctx, extraWidth) {
  const random = randomSource(2193322717);
  const pine = new Path2D(
    'M-1 4 L-1 -11 -8 -7 -7 -10 -13 -7 -6 -15 -8 -14 -4 -19 -11 -16 -7 -21 -9 -20 ' +
    '-3 -27 -7 -25 -3 -31 -5 -31 -2 -37 -3 -36 0 -46 5 -33 2 -35 6 -28 3 -29 8 -22 ' +
    '4 -24 10 -16 8 -17 13 -12 6 -15 10 -8 1 -11 1 4Z');
  // On wide screens expand the distant valley while the foreground cliffs,
  // red sun and roof tiers stay at their original proportions at either edge.
  ctx.save();
  const valleyWidth = Math.max(0, extraWidth);
  ctx.translate(-valleyWidth, 0);
  ctx.scale(1 + valleyWidth / VIEW_WIDTH, 1);
  ridge(ctx, 805069017, [[-4,370],[92,332],[210,416],[280,343],[412,423],[577,411],[694,390],
    [810,488],[972,436],[1090,370],[1172,319],[1267,382],[1364,316],[1443,351]], 590, '#ccc9be', .4, 0);
  ridge(ctx, 1458564387, [[-8,290],[48,325],[202,424],[267,433],[363,511],[465,530],[631,564],
    [761,543],[905,586],[1006,493],[1144,363],[1178,387],[1224,442],[1290,490],[1344,387],[1444,343]],
    655, '#aab0aa', .41, 8);

  ctx.save();
  ctx.globalAlpha = .66;
  const foothills = ridge(ctx, 2423244815, [[-4,516],[62,392],[141,466],[209,450],[306,518],[370,593],
    [529,692],[838,727],[1034,604],[1167,499],[1225,586],[1353,513],[1443,424]], 744, '#777f7d', .34, 8);
  forest(ctx, pine, foothills, .16, .56, '#666d6abb');
  ctx.restore();
  for (let i = 0; i < 76; i++) {
    oval(ctx, random() * VIEW_WIDTH, 400 + random() * 332, 50 + random() * 198, .2 + random() * 1.2, -.052, '#fbf6eabc');
  }
  ctx.restore();

  const peak = ridge(ctx, 3164542605, [[908,832],[1003,694],[1119,622],[1172,516],[1207,482],
    [1244,486],[1295,531],[1367,452],[1444,400]], 825, '#3b4242', .39);
  forest(ctx, pine, peak, .12, .85, '#333b3bdb');
  pagoda(ctx);
  const slope = ridge(ctx, 2134572122, [[968,912],[1098,776],[1195,721],[1289,633],[1346,629],[1443,509]],
    1040, '#1b2425', .42);
  forest(ctx, pine, slope, .1, 1.8, '#222a28');
  ctx.save();
  ctx.translate(-valleyWidth, 0);
  // The left cliff falls entirely outside a phone crop.
  if (extraWidth > -450) {
    const valley = ridge(ctx, 1128975496, [[-8,476],[80,543],[129,538],[221,616],[316,784],[432,895]],
      825, '#525858', .4);
    forest(ctx, pine, valley, .16, 1, '#48514dcc');
    const cliff = ridge(ctx, 3228703675, [[-13,620],[65,715],[113,733],[224,854],[387,948]],
      1055, '#222a29', .42);
    forest(ctx, pine, cliff, .11, 1.6, '#252d2b');
  }

  // Keep the middle of the paper quiet behind the densest game clusters.
  ctx.scale(1 + valleyWidth / VIEW_WIDTH, 1);
  ctx.translate(683, 470);
  ctx.scale(1, .81);
  const fog = ctx.createRadialGradient(0, 0, 135, 0, 0, 650);
  fog.addColorStop(0, '#f3f0e7fa');
  fog.addColorStop(.47, '#f1eee3e5');
  fog.addColorStop(.9, '#f4efe400');
  ctx.fillStyle = fog;
  ctx.fillRect(-720, -650, 1500, 1300);
  ctx.restore();
}

function maple(ctx) {
  const random = randomSource(1199811161);
  const inks = ['#b12216b0', '#8f1b11ee', '#bc2417dd', '#c82f1fea', '#992518ed'];
  const leaf = new Path2D('M-1 0 L-7 3 -5 -1 -14 -4 -10 -5 -17 -10 -7 -7 -9 -13 -6 -11 -10 -22 -4 -15 -3 -17 -2 -12 0 -27 3 -15 4 -16 4 -10 12 -22 9 -12 10 -13 8 -6 19 -9 13 -4 14 -3 6 -1 9 4 1 1 1 10 0 10Z');
  function stamp(x, y, size, angle, ink = '#ba301f') {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    ctx.scale(size, size);
    ctx.fillStyle = ink;
    ctx.fill(leaf);
    ctx.restore();
  }
  function branch(x, y, length, angle, radius, depth) {
    const x1 = x + length * Math.cos(angle);
    const y1 = y + length * Math.sin(angle);
    const bend = angle + .39 * (random() - .5);
    const x2 = x1 + length * .49 * Math.cos(bend);
    const y2 = y1 + length * .49 * Math.sin(bend);
    ctx.fillStyle = '#202524';
    ctx.beginPath();
    ctx.moveTo(x, y - radius);
    ctx.lineTo(x1, y1 - radius * .57);
    ctx.lineTo(x2, y2 - radius * .25);
    ctx.lineTo(x2, y2 + radius * .24);
    ctx.lineTo(x1, y1 + radius * .56);
    ctx.lineTo(x, y + radius);
    ctx.fill();
    oval(ctx, x, y, radius * .67, radius, 0, '#202524');
    oval(ctx, x1, y1, radius * .47, radius * .57, 0, '#202524');
    if (depth > 0) {
      branch(x2, y2, length * (.66 + (random() - .5) * .28), bend + (random() - .5) * .78, radius * .56, depth - 1);
      branch(x1, y1, length * (.6 + (random() - .5) * .28), angle + .82 * (random() > .5 ? -1 : 1), radius * .46, depth - 1);
      if (depth >= 2) branch(x1, y1, length * .5, angle + (random() - .5) * 2.7, radius * .45, depth - 1);
      return;
    }
    for (let i = 0; i < 19; i++) {
      const leafX = x2 + 84 * (random() - .5), leafY = y2 + 46 * (random() - .5);
      const size = .07 + random() * .4, turn = random() * 6;
      const color = inks[Math.floor(random() * inks.length)];
      if (size >= .26) stamp(leafX, leafY, size, turn, color);
    }
  }
  branch(-64, 223, 112, -.43, 24, 5);
  branch(-36, 204, 83, .14, 7, 3);
  const drifting = [
    [138,293,.49,2.2],[218,383,.53,1.3],[395,253,.56,1.9],[531,203,.49,2],[309,311,.33,1.8],
    [98,320,.26,2.4],[268,341,.14,2.1],[370,284,.15,2.2],[423,241,.26,1.9],[483,222,.17,1.3],
    [67,364,.9,2.6],[389,211,.23,1.1],[149,329,.19,1.5],[186,379,.22,2.2],[510,162,.32,2],[587,196,.19,1.5],
  ];
  for (const leaf of drifting) stamp(...leaf);
}

function paintLandscape(ctx, width, height) {
  paper(ctx, width, height);
  const portrait = width < height;
  // On tall phones, align the rightmost 848 units with the lower half of
  // the display. Wider tablets show more of the valley at the same scale.
  const scale = portrait
    ? Math.max(width / VIEW_WIDTH, Math.min(width / 848, height * .49 / VIEW_HEIGHT))
    : Math.min(width / VIEW_WIDTH, height / VIEW_HEIGHT);

  ctx.save();
  ctx.translate(width - VIEW_WIDTH * scale, height - VIEW_HEIGHT * scale);
  ctx.scale(scale, scale);
  sun(ctx);
  mountains(ctx, width / scale - VIEW_WIDTH);
  birds(ctx);
  ctx.restore();

  ctx.save();
  // Leave room for the toolbar on short landscape screens too.
  ctx.translate(portrait ? -35 * scale : 0, Math.max(0, (width <= 1000 ? 64 : 77) - 72 * scale));
  ctx.scale(scale, scale);
  maple(ctx);
  ctx.restore();
  grain(ctx, ctx.canvas.width, ctx.canvas.height);
}
