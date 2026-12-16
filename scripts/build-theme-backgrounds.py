"""Render world-registered cartography from the packaged opening map."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw
from scipy import ndimage
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.spatial.distance import cdist


THEMES = ('atlas', 'night-city', 'frontier', 'wasteland', 'elden-ring',
          'sheikah', 'skyrim')
ROOT = Path(__file__).resolve().parents[1]
FIELD_PIXELS = 480
SHEET_PIXELS = 1920
TRAIL_STYLES = {
    'atlas': ('#a89d79', 44, True, 2),
    'frontier': ('#542f24', 68, True, 2),
    'wasteland': ('#73986a', 56, True, 2),
    'elden-ring': ('#749799', 52, False, 3),
    'sheikah': ('#58a2b5', 58, True, 2),
    'skyrim': ('#95afb9', 42, False, 2),
}


def rgba(color, alpha):
    return (*ImageColor.getrgb(color), alpha)


def publish(path, contents):
    stage = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    stage.write_bytes(contents)
    stage.replace(path)


def blank(size):
    return Image.new('RGBA', size)


class Chart:
    def __init__(self, coordinates, regions):
        self.world_min = np.floor(coordinates.min(axis=0) - 172)
        span = np.ceil(coordinates.max(axis=0) + 172) - self.world_min
        self.size = tuple(np.rint(span / max(span) * SHEET_PIXELS).astype(int))
        self.world_span = span
        width, height = np.rint(span / max(span) * FIELD_PIXELS).astype(int)
        normalized = (coordinates - self.world_min) / span
        bins, _, _ = np.histogram2d(normalized[:, 1], normalized[:, 0], bins=(height, width), range=((0, 1), (0, 1)))
        # Find anchors on two scales. Game density guides placement only.
        fine = ndimage.gaussian_filter(bins, 4)
        broad = ndimage.gaussian_filter(bins, 8)
        # Favor named neighborhoods, then include unrepresented pockets and satellites.
        points = [np.array([row['x'], row['y']]) for row in regions]
        for field, radius in ((broad, 29), (fine, 21)):
            extrema = np.argwhere((field == ndimage.maximum_filter(field, size=radius)) & (field > .018))
            for y, x in sorted(extrema, key=lambda p: (-field[tuple(p)], *p)):
                candidate = self.world_min + span * [(x + .5) / width, (y + .5) / height]
                if all(np.linalg.norm(candidate - existing) >= 78 for existing in points):
                    points.append(candidate)
                if len(points) >= 40:
                    break
        self.districts = self.to_pixels(np.asarray(points))
        self.connections = self.links(self.districts)

    @property
    def world(self):
        return dict(zip(('x', 'y', 'width', 'height'), map(int, (*self.world_min, *self.world_span))))

    def to_pixels(self, points):
        return (points - self.world_min) / self.world_span * self.size

    @staticmethod
    def links(points):
        edges = minimum_spanning_tree(cdist(points, points)).tocoo()
        return list(zip(edges.row, edges.col))

    def routes(self, color, alpha, broken, width):
        image = blank(self.size)
        draw = ImageDraw.Draw(image)
        t = np.linspace(0, 1, 32)[:, None]
        for index, (i, j) in enumerate(self.connections):
            start, end = self.districts[[i, j]]
            dx, dy = end - start
            middle = (start + end) * .5 + np.array([-dy, dx]) * (.16 if index % 2 else -.13)
            curve = (1 - t) ** 2 * start + 2 * (1 - t) * t * middle + t ** 2 * end
            paths = [curve[k:k+3] for k in range(0, 29, 4)] if broken else [curve]
            for path in paths:
                draw.line(list(map(tuple, path)), fill=rgba(color, alpha), width=width, joint='curve')
        return image


def night_city(chart):
    image = chart.routes('#53a0a8', 76, False, 2)
    draw = ImageDraw.Draw(image)
    rng = np.random.default_rng(2077)
    for center in chart.districts:
        radius = rng.uniform(30, 71)
        angle = rng.uniform(-.72, .72)
        rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        step = int(rng.integers(10, 17))
        for u in range(-int(radius), int(radius), step):
            for v in range(-int(radius), int(radius), step):
                if np.hypot(u, v) > radius or rng.random() < .16:
                    continue
                inset = rng.uniform(1.6, 3.4)
                corners = np.array([[u, v], [u+step, v], [u+step, v+step], [u, v+step]])
                corners = (corners - [u+step/2, v+step/2]) * (1-inset/step) + [u+step/2, v+step/2]
                shape = [tuple(point) for point in corners @ rotation + center]
                draw.polygon(shape, outline=rgba('#c76165', 64))
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client', type=Path, default=ROOT / 'dist/client')
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/theme-assets/registered')
    args = parser.parse_args()
    packed = json.loads((args.client / 'runtime-manifest.json').read_text())
    map_bytes = (args.client / packed['mapUrl'].lstrip('/')).read_bytes()
    coordinates = np.frombuffer(map_bytes, dtype='<f4').reshape(-1, 2)
    if len(coordinates) != packed['count'] or not np.isfinite(coordinates).all():
        raise ValueError('Expected finite coordinates for every game in the packed map')
    chart = Chart(coordinates, packed['regions'])
    args.output.mkdir(parents=True, exist_ok=True)
    routes = {}
    for theme in THEMES:
        file = args.output / f'{theme}.webp'
        artwork = night_city(chart) if theme == 'night-city' else chart.routes(*TRAIL_STYLES[theme])
        encoded = BytesIO()
        artwork.save(encoded, 'WEBP', lossless=True, method=4)
        publish(file, encoded.getbuffer())
        routes[theme] = f'./theme-assets/registered/{file.name}'
        print(f'{theme}: {file.stat().st_size // 1024} KiB')
    manifest = {
        'format': 'checkpoint-theme-backgrounds-v1',
        'mapSha256': hashlib.sha256(map_bytes).hexdigest(),
        'world': chart.world,
        'themes': routes,
    }
    publish(args.output / 'manifest.json', (json.dumps(manifest, indent=2) + '\n').encode())


if __name__ == '__main__':
    main()
