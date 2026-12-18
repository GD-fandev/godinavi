"""Name-only portal annotations, independent of the player marker."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont
from .map_geometry import project_coordinate

EXCLUDED_TOWN_DESTINATIONS = ('수련장', '헬피도', '미로')


def visible_destination(name, is_town):
    return not is_town or not any(term in name for term in EXCLUDED_TOWN_DESTINATIONS)


def draw_party_name(draw, position, text, fill):
    """Pillow has no font fallback; mixed player names need script-specific fonts."""
    x, y = position
    for character in text:
        point = ord(character)
        locale = ('ko' if 0xAC00 <= point <= 0xD7AF or 0x1100 <= point <= 0x11FF or 0x3130 <= point <= 0x318F
                  else 'ja' if 0x3040 <= point <= 0x30FF else 'zh-TW')
        font = label_font(13, locale, 400)
        draw.text((x, y), character, fill=fill, font=font, stroke_width=2, stroke_fill="#001820")
        x += font.getlength(character)


@lru_cache(maxsize=16)
def label_font(size, locale='ko', weight=600):
    import sys
    engine = sys.modules.get('map_engine')
    bundle = getattr(engine, 'BUNDLE_DIR', Path(__file__).resolve().parents[2] / 'private/content-source/runtime')
    fonts = bundle / 'assets/fonts'
    filename = {'zh-TW': 'notosanstc-variablefont_wght.ttf', 'ja':'notosansjp-variablefont_wght.ttf','ko':'notosanskr-variablefont_wght.ttf','en':'notosans-variablefont_wdth,wght.ttf'}.get(locale,'notosansjp-variablefont_wght.ttf')
    candidates = [fonts/filename, Path('C:/Windows/Fonts/malgun.ttf')]
    for path in candidates:
        if path.is_file():
            font = ImageFont.truetype(str(path), size)
            try:
                axes = font.get_variation_axes()
                font.set_variation_by_axes([weight if axis['name'] == b'Weight' else axis['default'] for axis in axes])
            except (OSError, ValueError):
                pass
            return font
    return ImageFont.load_default()


def marker_hits(rect, marker):
    if marker is None:
        return False
    x, y, radius = marker
    left, top, right, bottom = rect
    dx, dy = max(left-x, 0, x-right), max(top-y, 0, y-bottom)
    return dx*dx + dy*dy <= radius*radius


def _terrain_mask(base):
    # Rendered maps have a solid outer margin. Black dungeon void is still
    # inside the playfield, so compare to the corners rather than brightness.
    width, height = base.size
    if min(width, height) < 8:
        return None
    small = base.resize((width//4, height//4), Image.Resampling.BOX).convert("RGB")
    bg = small.getpixel((0, 0))
    delta = ImageChops.difference(small, Image.new("RGB", small.size, bg))
    red, green, blue = delta.split()
    mask = ImageChops.lighter(ImageChops.lighter(red, green), blue).point(lambda n: 255 if n > 6 else 0)
    if not mask.getbbox() or any(mask.getpixel(p) for p in ((-1, 0), (0, -1), (-1, -1))):
        return None
    return mask


def _margin_positions(mask, size, x, y, w, h):
    width, height = size
    sx, sy = width / mask.width, height / mask.height
    for ty in range(5, height-h-4, max(5, h//3)):
        strip = mask.crop((0, max(0, int(ty/sy)-1), mask.width, int((ty+h)/sy)+2))
        span = strip.getbbox()
        if span:
            starts = (min(x-w/2, span[0]*sx-w-5), max(x-w/2, span[2]*sx+5))
        else:
            starts = (max(5, min(x-w/2, width-w-5)),)
        for tx in starts:
            if 5 <= tx <= width-w-5:
                yield (tx, ty, tx+w, ty+h)


def annotate_portals(image, record, locale='ko', style=None, *, marker=None, labels=None, terrain=None):
    map_id = record.get('currentGameMapId', next(iter(record.get('gameMapIds', [])), None))
    points = [p for p in record.get('portals', [])
              if map_id is None or map_id in p.get('sourceMapIds', [p.get('sourceMapId', map_id)])]
    return annotate_points(image, record, points, style, locale, marker=marker, labels=labels, terrain=image if terrain is None else terrain)


def annotate_points(image, record, entries, style=None, locale='ko', *, annotations=True, marker=None, labels=None, terrain=None):
    """Draw at final resolution so labels remain readable on small minimaps."""
    from .map_preferences import LAYER_DEFAULT
    style = dict(LAYER_DEFAULT, **(style or {}))
    if not style['visible']: return image
    draw = ImageDraw.Draw(image)
    font_size = style['font_size']
    font = label_font(font_size, locale, style['font_weight'])
    points = []
    for p in entries:
        position = project_coordinate(record, p['x'], p['y'], image.size, annotations=annotations)
        if position is not None:
            points.append((p, *position))
    occupied = [(x-8,y-8,x+8,y+8) for _,x,y in points]

    mask = _terrain_mask(terrain) if terrain is not None and points and style["labels"] else None

    def overlap(a, b):
        return max(0,min(a[2],b[2])-max(a[0],b[0])) * max(0,min(a[3],b[3])-max(a[1],b[1]))

    for p, x, y in points:
        if not style['labels']: continue
        text = p.get('names', {}).get(locale) or p['name']
        bbox = draw.textbbox((0,0), text, font=font)
        w, h = bbox[2]-bbox[0]+16, bbox[3]-bbox[1]+12
        preferred = -1 if x < image.width/2 else 1
        choices=[]
        for side in (preferred,-preferred):
            for offset in (0,-h,h,-2*h,2*h,-3*h,3*h):
                tx=x+14 if side==1 else x-14-w
                ty=y-h/2+offset
                tx=max(2,min(image.width-w-2,tx));ty=max(2,min(image.height-h-2,ty))
                rect=(tx,ty,tx+w,ty+h)
                score=sum(overlap(rect,r) for r in occupied)*100+abs(offset)+(side!=preferred)*5
                choices.append((score,rect))
        if mask is not None:
            margin = []
            for candidate in _margin_positions(mask, image.size, x, y, w, h):
                if any(overlap(candidate, r) for r in occupied):
                    continue
                tx, ty, right, bottom = candidate
                # Leave the bottom-right clock clear.
                if bottom > image.height-26 and right > image.width-250:
                    continue
                distance = ((tx+w/2-x)**2 + (ty+h/2-y)**2)**0.5
                margin.append((distance, candidate))
            if margin:
                choices = margin
        _,rect=min(choices,key=lambda item:item[0]);occupied.append(rect)
        tx,ty,right,bottom=rect
        endpoint=(max(tx,min(right,x)),max(ty,min(bottom,y)))
        if style['leaders']:
            draw.line((x,y,*endpoint),fill=style['leader_color'],width=1)
        if labels is not None:
            labels.append(rect)
        fade = marker_hits(rect, marker)
        if fade:
            area = (int(tx), int(ty), int(right)+1, int(bottom)+1)
            under = image.crop(area)
        if style['label_background']:
            draw.rounded_rectangle(rect,radius=4,fill=style['background'],outline=style['border'])
        draw.text((tx+8-bbox[0],ty+6-bbox[1]),text,font=font,fill=style['text_color'])
        if fade:
            image.paste(Image.blend(under, image.crop(area), 0.35), area)
    # All dots are on top of label leaders and retain their exact tile position.
    radius=style['radius']
    for _,x,y in points:
        draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=style['color'],outline=style['outline'],width=2)
    return image
