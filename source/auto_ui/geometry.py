"""Reproduce the researched client layout using window dimensions and pixels only.

No process handles, executable parsing, hashes, or game-memory reads. Window and
monitor dimensions are physical pixels. Native sprites validate or measure UI
scale; they never supply per-field OCR coordinates.
"""
from functools import lru_cache
from pathlib import Path
import math
import struct

import cv2
import numpy as np
from PIL import Image
from .layout import logical_size
from .diagnostics import emit

ASSETS = Path(__file__).parent / 'assets'


def float32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def default_scale(monitor_height):
    # Client's monitor-height rule and the researched UIScale default (1.1).
    return float32(float32(max(1.0, monitor_height / 1080.0)) * float32(1.1))


def geometry_for_size(size, scale):
    if not math.isfinite(scale) or not .25 <= scale <= 16 or min(size) < 4:
        raise ValueError('Invalid UI geometry')
    render = tuple(max(4, int(v) & ~3) for v in size)
    scale = float32(scale)
    return dict(source='client layout formula + native UI pixels', verified=True,
                scale=scale, render_size=render, logical_size=logical_size(render, scale),
                status_panel_open=False)


@lru_cache(maxsize=3)
def sprite(index):
    return np.asarray(Image.open(ASSETS / f'playmenu8x6_{index}.png').convert('RGBA'))


def projected_sprite_error(frame, geometry, index, origin, areas):
    """Sample the native texture at destination pixel centres.

    Resizing a rounded crop changes both texture scale and sampling phase.
    Keep the fractional vertex origin/extent, as the game renderer does.
    Integer offsets only cover the existing one-pixel rasterization tolerance.
    """
    original = sprite(index)
    height, width = original.shape[:2]
    sx = geometry['scale'] * frame.width / geometry['render_size'][0]
    sy = geometry['scale'] * frame.height / geometry['render_size'][1]
    left, top = math.floor(origin[0]*sx)-1, math.floor(origin[1]*sy)-1
    right = math.ceil((origin[0]+width)*sx)+1
    bottom = math.ceil((origin[1]+height)*sy)+1
    left, top = max(0, left), max(0, top)
    right, bottom = min(frame.width, right), min(frame.height, bottom)
    if right <= left or bottom <= top:
        return 1.0
    sample = np.asarray(frame.crop((left, top, right, bottom)).convert('RGB'), dtype=np.float32)
    if float(np.std(sample.mean(axis=2))) < 4:
        return 1.0
    best = 1.0
    for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1),
                   (-1, -1), (-1, 1), (1, -1), (1, 1)):
        x, y = np.meshgrid((np.arange(left, right, dtype=np.float32)+.5-origin[0]*sx-dx)/sx-.5,
                           (np.arange(top, bottom, dtype=np.float32)+.5-origin[1]*sy-dy)/sy-.5)
        masks = []
        for x1, y1, x2, y2 in areas:
            masks.append((x >= x1) & (x < x2) & (y >= y1) & (y < y2))
        valid = (x >= 0) & (x <= width-1) & (y >= 0) & (y <= height-1)
        alpha = cv2.remap(original[:, :, 3], x, y, cv2.INTER_LINEAR)
        valid &= alpha >= 240
        masks = [mask & valid for mask in masks]
        if any(np.count_nonzero(mask) < 4 for mask in masks):
            continue
        for method in (cv2.INTER_LINEAR, cv2.INTER_NEAREST):
            expected = cv2.remap(original[:, :, :3], x, y, method)
            error = max(float(np.mean(np.abs(sample[mask]-expected[mask]))/255) for mask in masks)
            best = min(best, error)
            # A second linear display/composition pass can filter an already
            # rasterized UI. Keep the same colour limits and require spatial
            # structure before considering a half-pixel filtered reference.
            if method == cv2.INTER_LINEAR and error > .08:
                filtered = cv2.GaussianBlur(expected.astype(np.float32), (0, 0), .5)
                combined = np.logical_or.reduce(masks)
                actual_gray = sample.mean(axis=2)[combined]
                reference_gray = filtered.mean(axis=2)[combined]
                actual_gray = actual_gray-actual_gray.mean()
                reference_gray = reference_gray-reference_gray.mean()
                denominator = float(np.linalg.norm(actual_gray)*np.linalg.norm(reference_gray))
                if denominator > 1e-6 and float(np.std(actual_gray)) >= 4:
                    correlation = float(np.dot(actual_gray, reference_gray)/denominator)
                    if correlation >= .75:
                        best = min(best, max(float(np.mean(np.abs(sample[mask]-filtered[mask]))/255)
                                             for mask in masks))
        if best <= .04:
            break
    return best


def sprite_error(frame, geometry, index, origin, areas):
    """Compare only immutable native UI artwork, excluding all live text."""
    projected = projected_sprite_error(frame, geometry, index, origin, areas)
    if projected <= .08:
        return projected
    original = sprite(index)
    rh, rw = original.shape[:2]
    sx = geometry['scale'] * frame.width / geometry['render_size'][0]
    sy = geometry['scale'] * frame.height / geometry['render_size'][1]
    left, top = math.floor(origin[0]*sx), math.floor(origin[1]*sy)
    right, bottom = math.ceil((origin[0]+rw)*sx), math.ceil((origin[1]+rh)*sy)
    if left < 0 or top < 0 or right > frame.width or bottom > frame.height:
        return 1.0
    sample = np.asarray(frame.crop((left,top,right,bottom)).convert('RGB'), dtype=np.float32)
    if float(np.std(sample.mean(axis=2))) < 4:
        return 1.0
    mask = np.zeros((rh,rw),np.uint8)
    for x1,y1,x2,y2 in areas:
        mask[y1:y2,x1:x2] = 1
    mask &= (original[:,:,3] >= 240).astype(np.uint8)
    source_mask = mask
    mask = cv2.resize(source_mask,(right-left,bottom-top),interpolation=cv2.INTER_NEAREST).astype(bool)
    if np.count_nonzero(mask) < 8:
        return 1.0
    expected = [cv2.resize(original[:,:,:3], (right-left,bottom-top), interpolation=method).astype(np.float32)[mask]
                for method in (cv2.INTER_LINEAR, cv2.INTER_NEAREST)]
    def area_selectors(width, height, mask):
        selectors = []
        for x1, y1, x2, y2 in areas:
            area = np.zeros((rh, rw), np.uint8)
            area[y1:y2, x1:x2] = 1
            selected = cv2.resize(area, (width, height), interpolation=cv2.INTER_NEAREST).astype(bool)[mask]
            if selected.any():
                selectors.append(selected)
        return selectors
    def error(sample, template, selectors):
        return max(float(np.mean(np.abs(sample[selector]-template[selector]))/255)
                   for selector in selectors)
    selectors = area_selectors(right-left, bottom-top, mask)
    # Native sprite rasterization and client-size alignment can differ by one
    # physical pixel after resize. This tolerance validates art only; the OCR
    # rectangles still come exclusively from the researched layout formula.
    errors = []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            box = (left+dx, top+dy, right+dx, bottom+dy)
            if box[0] < 0 or box[1] < 0 or box[2] > frame.width or box[3] > frame.height:
                continue
            sample = np.asarray(frame.crop(box).convert("RGB"), dtype=np.float32)[mask]
            errors.extend(error(sample, template, selectors) for template in expected)
    best = min(projected, min(errors, default=1.0))
    if best <= .08:
        return best
    # A sprite's rasterized extent is rounded independently from its origin.
    # ceil(origin + extent) - floor(origin) can be 1–2 pixels wider than
    # floor/ceil(extent), particularly with a fractional client presentation
    # size. Validate those native extents too, without moving OCR rectangles.
    sizes = {(w, h) for w in (math.floor(rw*sx), math.ceil(rw*sx))
             for h in (math.floor(rh*sy), math.ceil(rh*sy))}
    sizes.discard((right-left, bottom-top))
    for width, height in sizes:
        if min(width, height) < 1:
            continue
        extent_mask = cv2.resize(source_mask, (width, height), interpolation=cv2.INTER_NEAREST).astype(bool)
        if np.count_nonzero(extent_mask) < 8:
            continue
        templates = [cv2.resize(original[:,:,:3], (width, height), interpolation=method).astype(np.float32)[extent_mask]
                     for method in (cv2.INTER_LINEAR, cv2.INTER_NEAREST)]
        selectors = area_selectors(width, height, extent_mask)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                box = (left+dx, top+dy, left+dx+width, top+dy+height)
                if box[0] < 0 or box[1] < 0 or box[2] > frame.width or box[3] > frame.height:
                    continue
                sample = np.asarray(frame.crop(box).convert('RGB'), dtype=np.float32)[extent_mask]
                best = min(best, *(error(sample, template, selectors) for template in templates))
    return best



def header_errors(frame, geometry):
    # Frame 210 at (58,1), frame 69 at (58,23), native sprite pivots are zero.
    # Exclude the text interiors; require both separately anchored frames.
    return tuple(sprite_error(frame, geometry, index, origin,
        ((0,0,width,2),(0,20,width,22),(0,0,2,22),(width-2,0,width,22)))
        for index,origin,width in ((210,(58,1),262),(69,(58,23),71)))


def status_panel_visible(frame, geometry):
    w,h = geometry['logical_size']
    origin = (int((w-800)/2)+175,h-102)
    # Frame 14 is the character panel. The portrait separates it from other
    # tabs sharing its ornamented border; neither area contains runtime text.
    portrait = sprite_error(frame,geometry,14,origin,((24,3,54,32),))
    border = sprite_error(frame,geometry,14,origin,((0,0,14,82),(436,0,450,82)))
    return portrait <= .10 and border <= .13


def measured_header_scales(frame):
    """Rank native GPU and integer-resized sampling without scanning positions.

    Compare all four immutable borders at each scale. Vectorized sparse samples
    keep recovery bounded even when the display-derived scale is unavailable.
    """
    render = tuple(max(4, int(v) & ~3) for v in frame.size)
    maximum = min(16.0, render[0] / 321, render[1] / 46)
    scales = np.arange(160, math.floor(maximum*320)+1, dtype=np.float32)/320
    if not len(scales):
        return []
    pixels = np.asarray(frame.convert('RGB'))
    ranked = []
    for integer_crop in (False, True):
        scores = np.zeros(len(scales), dtype=np.float32)
        for index, oy in ((210, 1), (69, 23)):
            original = sprite(index)
            height, width = original.shape[:2]
            points, groups = [], []
            for xs, ys in ((np.linspace(3, width-4, 48), np.arange(3)),
                           (np.linspace(3, width-4, 48), np.arange(height-3, height)),
                           (np.arange(3), np.linspace(3, height-4, 12)),
                           (np.arange(width-3, width), np.linspace(3, height-4, 12))):
                x, y = np.meshgrid(xs, ys)
                groups.append(slice(len(points), len(points)+x.size))
                points.extend(zip(x.ravel(), y.ravel()))
            points = np.asarray(points, dtype=np.float32)
            sx = scales[:, None]*frame.width/render[0]
            sy = scales[:, None]*frame.height/render[1]
            left, top = 58*sx, oy*sy
            if integer_crop:
                sx = (np.ceil((58+width)*sx)-np.floor(left))/width
                sy = (np.ceil((oy+height)*sy)-np.floor(top))/height
                left, top = np.floor(left), np.floor(top)
            x = np.floor(left+(points[None, :, 0]+.5)*sx).astype(np.int32)
            y = np.floor(top+(points[None, :, 1]+.5)*sy).astype(np.int32)
            u = ((x+.5-left)/sx-.5).astype(np.float32)
            v = ((y+.5-top)/sy-.5).astype(np.float32)
            best = np.full(len(scales), np.inf, dtype=np.float32)
            for method in (cv2.INTER_LINEAR, cv2.INTER_NEAREST):
                expected = cv2.remap(original[:, :, :3], u, v, method,
                                     borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
                for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    sample = pixels[np.clip(y+dy, 0, frame.height-1), np.clip(x+dx, 0, frame.width-1)]
                    error = np.abs(sample.astype(np.float32)-expected)/255
                    edge_errors = np.stack([error[:, group].mean(axis=(1, 2)) for group in groups])
                    score = edge_errors.max(axis=0)
                    best = np.minimum(best, score)
            scores += best
        selected = []
        for index in np.argsort(scores):
            scale = float(scales[index])
            if all(abs(scale-other) >= .006 for other in selected):
                selected.append(scale)
                if len(selected) == 12:
                    break
        ranked.extend(scale for scale in selected if scale not in ranked)
    return ranked


def observe_geometry(frame, monitor_height, previous_scale=None, candidate_heights=(), *, measure=True):
    checks = []
    emit('scale_analysis_begin', frame_size=frame.size, monitor_height=monitor_height,
         previous_scale=previous_scale, candidate_heights=candidate_heights, measure=measure)
    candidates = []
    for scale in (previous_scale,default_scale(monitor_height)):
        if scale is not None and scale not in candidates:
            candidates.append(scale)
    for scale in candidates:
        geometry = geometry_for_size(frame.size,scale)
        errors = header_errors(frame,geometry)
        panel_open = status_panel_visible(frame,geometry)
        checks.append(dict(source='previous_or_monitor', scale=scale, header_errors=errors, panel_open=panel_open))
        if (max(errors) <= .16 and sum(errors) <= .23) or panel_open:
            geometry['status_panel_open'] = panel_open
            emit('scale_selected', scale=geometry['scale'], checks=checks)
            return geometry
    # Godius can retain the scale from startup after a display mode change.
    # Try the same researched formula for public display-mode heights, never
    # arbitrary positions or an OCR-derived box. Reject ambiguous evidence.
    matches = []
    for scale in sorted({default_scale(h) for h in candidate_heights} - set(candidates)):
        geometry = geometry_for_size(frame.size, scale)
        errors = header_errors(frame, geometry)
        checks.append(dict(source='display_mode', scale=scale, header_errors=errors))
        if max(errors) <= .16 and sum(errors) <= .23:
            matches.append((sum(errors), geometry))
    matches.sort(key=lambda item: item[0])
    if matches and (len(matches) == 1 or matches[1][0]-matches[0][0] >= .04):
        geometry = matches[0][1]
        geometry['status_panel_open'] = status_panel_visible(frame, geometry)
        emit('scale_selected', scale=geometry['scale'], checks=checks)
        return geometry
    # If display-derived scales fail, measure the actual UI. Adjacent samples
    # describe the same rasterization, not competing independent HUDs.
    if not measure:
        emit('scale_display_rejected', checks=checks)
        return None
    emit('scale_measurement_begin', checks=checks)
    measured = []
    evaluated = []
    for scale in measured_header_scales(frame):
        geometry = geometry_for_size(frame.size, scale)
        errors = header_errors(frame, geometry)
        checks.append(dict(source='measured', scale=scale, header_errors=errors))
        evaluated.append((sum(errors), scale))
        if max(errors) <= .16 and sum(errors) <= .23:
            measured.append((sum(errors), geometry))
    # Refine promising scales across fractional pixel coverage boundaries.
    # A coarse step can cross a native texel even when the scale differs by
    # less than .001; do not loosen colour limits to compensate for that.
    for score, center in sorted(evaluated)[:3]:
        if score > .4:
            continue
        for step in (-3, -2, -1, 1, 2, 3):
            scale = center+step/1280
            if not .5 <= scale <= 16:
                continue
            geometry = geometry_for_size(frame.size, scale)
            errors = header_errors(frame, geometry)
            checks.append(dict(source='refined', scale=scale, header_errors=errors))
            if max(errors) <= .16 and sum(errors) <= .23:
                measured.append((sum(errors), geometry))
    measured.sort(key=lambda item: item[0])
    if measured:
        score, geometry = measured[0]
        competitors = [item for item in measured[1:]
                       if abs(item[1]['scale']-geometry['scale']) > max(.025, geometry['scale']*.02)]
        if not competitors or competitors[0][0]-score >= .04:
            geometry['status_panel_open'] = status_panel_visible(frame, geometry)
            emit('scale_selected', scale=geometry['scale'], checks=checks)
            return geometry
    emit('scale_rejected', reason='ambiguous_candidates' if measured else 'no_matching_headers',
         checks=checks, thresholds=dict(each_header=.16, header_sum=.23, ambiguity_margin=.04))
    return None
