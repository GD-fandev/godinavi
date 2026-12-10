"""Equipment enhancement outlines and sparkle simulation."""
import math
import random

import numpy as np
from PIL import Image


def _pixels(image):
    return np.asarray(image.convert('RGBA'), dtype=np.float32) / 255.0


def _shift(texture, dx, dy):
    """D3D linear sampling at pixel centres, transparent outside the sprite."""
    h, w = texture.shape[:2]
    x = np.arange(w, dtype=np.float32) - dx
    y = np.arange(h, dtype=np.float32) - dy
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - ix, y - iy
    result = np.zeros_like(texture)
    for ox, wx in ((0, 1-fx), (1, fx)):
        for oy, wy in ((0, 1-fy), (1, fy)):
            xx, yy = ix+ox, iy+oy
            valid = ((yy >= 0) & (yy < h))[:, None] & ((xx >= 0) & (xx < w))[None, :]
            result += texture[np.clip(yy, 0, h-1)[:, None], np.clip(xx, 0, w-1)[None, :]] * (wy[:, None]*wx[None, :]*valid)[..., None]
    return result


def outline_passes(preset):
    """Weapon's three rings plus an inner ring; armor's single ring."""
    width, alpha = float(preset['width']), float(preset['alpha'])
    if preset.get('kind') == 'weapon':
        radius = max(3.25, width)
        return ((1.0, alpha*.95), (radius*.55, alpha*.65),
                (radius, alpha*1.15), (.5, alpha*.55))
    return ((width, alpha),)


def _add(canvas, texture, opacity, color):
    # Blend state 1: SRC_ALPHA, ONE, ADD. Shader multiplies sprite RGB by tint.
    rgb = texture[..., :3] * np.asarray(color, dtype=np.float32)
    canvas[...] = np.rint(np.clip(canvas + rgb * (texture[..., 3:4]*opacity), 0, 1)*255)/255


def add_outline(canvas, texture, preset):
    if not preset or not preset.get('enabled'):
        return
    rgb = preset.get('rgb_float', [c/255 for c in preset['rgb']])
    for radius, alpha in outline_passes(preset):
        diagonal = radius * .7071
        offsets = [(-radius, 0), (radius, 0), (0, -radius), (0, radius)]
        if preset.get('directions') == 8:
            offsets += [(-diagonal, -diagonal), (diagonal, -diagonal),
                        (-diagonal, diagonal), (diagonal, diagonal)]
        for dx, dy in offsets:
            _add(canvas, _shift(texture, dx, dy), alpha, rgb)


def compose_layers(layers, presets, background=(21, 19, 16)):
    """All outline passes behind the normal layers; weapon tint over its layer."""
    first = next(iter(layers.values()))
    h, w = first.height, first.width
    canvas = np.empty((h, w, 3), dtype=np.float32)
    if isinstance(background, Image.Image):
        if background.size != first.size:
            raise ValueError('Background and character canvas sizes differ')
        canvas[:] = np.asarray(background.convert('RGB'))/255
    else:
        canvas[:] = np.asarray(background)/255
    textures = {key: _pixels(image) for key, image in layers.items()}
    for key, preset in presets.items():
        add_outline(canvas, textures[key], preset)
    for key, texture in textures.items():
        alpha = texture[..., 3:4]
        canvas = np.rint((texture[..., :3]*alpha + canvas*(1-alpha))*255)/255
        preset = presets.get(key)
        if preset and preset.get('enabled') and preset.get('kind') == 'weapon':
            _add(canvas, texture, min(.45, preset['alpha']*.5), preset['rgb_float'])
    return Image.fromarray(np.uint8(np.clip(canvas*255, 0, 255)), 'RGB').convert('RGBA')


def apply_outline(image, preset, pixel_scale=1):
    if not preset or not preset.get('enabled'):
        return image
    # Item art has a fixed black backing. Keep transparent bounds for its zoom.
    rendered = compose_layers({'item': image}, {'item': preset}, background=(0, 0, 0))
    rgb = np.asarray(rendered)[..., :3]
    a = np.max(rgb, axis=2).astype(np.float32)/255
    a = np.maximum(a, np.asarray(image.getchannel('A'))/255)
    straight = np.divide(rgb, a[..., None], out=np.zeros_like(rgb, dtype=np.float32), where=a[..., None] > 0)
    return Image.fromarray(np.dstack((np.clip(straight, 0, 255), a*255)).astype(np.uint8), 'RGBA')


class Sparkles:
    """Particle lifetime, spawn probability, position jitter and fade."""
    def __init__(self, preset, bounds, segment=None, seed=None):
        self.preset = preset
        self.bounds = bounds
        self.segment = segment
        self.random = random.Random(seed)
        self.particles = []

    def uniform(self, low=0.0, high=1.0):
        # Client CRT rand() % 10000 / 10000.0f (not a uniform float generator).
        return low + (high-low)*(self.random.randrange(32768) % 10000)/10000

    def step(self, dt):
        dt = min(.1, max(0, dt))
        for p in self.particles:
            p['remaining'] -= dt
        self.particles[:] = [p for p in self.particles if p['remaining'] > 0]
        if dt*self.preset['rate'] <= self.uniform() or len(self.particles) >= self.preset['count']:
            return
        x0, y0, x1, y1 = self.bounds
        if self.segment:
            ax, ay, bx, by = self.segment
            dx, dy = bx-ax, by-ay
            length = math.hypot(dx, dy)
            if length < 2:
                return
            along = self.uniform()
            x = ax + along*dx + self.uniform(-4, 4)*(-dy/length)
            y = ay + along*dy + self.uniform(-4, 4)*(dx/length)
        else:
            x = (x0+x1)/2 + self.uniform(-(x1-x0)*.1, (x1-x0)*.1)
            y = y0+(y1-y0)*.45 + self.uniform(-(y1-y0)*.1, (y1-y0)*.1)
        size = self.preset['size']*self.uniform(.6, 1.4)
        life = self.preset['life']*self.uniform(.7, 1.3)
        self.particles.append(dict(x=x, y=y, size=size, life=life, remaining=life))

    def draw(self, canvas, texture, visibility=None):
        h, w = canvas.shape[:2]
        source = _pixels(texture)
        sh, sw = source.shape[:2]
        for p in self.particles:
            ratio = p['remaining']/p['life']
            size = p['size']*ratio
            if size <= .5:
                continue
            # GPU quad sampling without rounding the particle's position or size.
            left, top = p['x']-size/2, p['y']-size/2
            xx = np.arange(max(0, math.ceil(left-.5)), min(w, math.ceil(left+size-.5)))
            yy = np.arange(max(0, math.ceil(top-.5)), min(h, math.ceil(top+size-.5)))
            if not len(xx) or not len(yy):
                continue
            u, v = (xx+.5-left)/size*sw-.5, (yy+.5-top)/size*sh-.5
            ix, iy = np.floor(u).astype(int), np.floor(v).astype(int)
            fx, fy = u-ix, v-iy
            sample = np.zeros((len(yy), len(xx), 4), dtype=np.float32)
            for ox, wx in ((0, 1-fx), (1, fx)):
                for oy, wy in ((0, 1-fy), (1, fy)):
                    sample += source[np.clip(iy+oy, 0, sh-1)[:, None], np.clip(ix+ox, 0, sw-1)[None, :]]*(wy[:, None]*wx[None, :])[..., None]
            if visibility is not None:
                sample[..., 3] *= visibility[yy[:, None], xx[None, :]]
            region = canvas[yy[0]:yy[-1]+1, xx[0]:xx[-1]+1]
            _add(region, sample, .9*min(1, ratio/.3), self.preset['rgb'])

def weapon_segment(image, body, weapon_type):
    """Estimate a weapon sparkle axis after removing the body silhouette.

    Sprite coordinates use (run pixel offset, scanline index). The exported
    image mirrors that first axis; its decoder's column axis is NOT client X.
    """
    mask = np.asarray(image.getchannel('A')) > 0
    body_mask = np.asarray(body.getchannel('A')) > 0
    expanded = body_mask.copy()
    expanded[1:] |= body_mask[:-1]
    expanded[:-1] |= body_mask[1:]
    expanded[:, 1:] |= body_mask[:, :-1]
    expanded[:, :-1] |= body_mask[:, 1:]
    yy, xx = np.nonzero(mask & ~expanded)
    if len(xx) < 2:
        return None
    points = np.column_stack((image.width-1-xx, yy)).astype(np.float32)
    center = points.mean(axis=0, dtype=np.float64).astype(np.float32)
    delta = points-center
    if str(weapon_type) == '27':
        radius = max(4, 2*math.sqrt(np.mean(np.sum(delta.astype(float)**2, axis=1))))
        ends = np.array([center+[-radius, 0], center+[radius, 0]])
    else:
        covariance = delta.astype(float).T @ delta.astype(float)/len(points)
        eigenvalue = np.linalg.eigvalsh(covariance)[1]
        if abs(covariance[0, 1]) > 1e-8:
            axis = np.array([eigenvalue-covariance[1, 1], covariance[0, 1]])
            axis /= np.linalg.norm(axis)
        else:
            axis = np.array([1., 0.]) if covariance[0, 0] >= covariance[1, 1] else np.array([0., 1.])
        axis = axis.astype(np.float32)
        projection = delta @ axis
        low, high = projection.min(), projection.max()
        ends = np.array([center+low*axis, center+high*axis])
        if str(weapon_type) in {'2', '3', '4', '5'}:
            outer_high = np.dot(ends[1], ends[1]) >= np.dot(ends[0], ends[0])
            outer = projection >= high-(high-low)*.3 if outer_high else projection <= low+(high-low)*.3
            perpendicular = np.array([-axis[1], axis[0]])
            transverse = delta[outer] @ perpendicular
            anchor = center+axis*projection[outer].mean()
            ends = np.array([anchor+perpendicular*transverse.min(), anchor+perpendicular*transverse.max()])
        else:
            if np.dot(ends[0], ends[0]) > np.dot(ends[1], ends[1]):
                ends = ends[::-1].copy()
            ends[0] += (ends[1]-ends[0])*.1
    ends = np.trunc(ends+.5)
    return tuple(np.column_stack((image.width-1-ends[:, 0], ends[:, 1])).ravel())
