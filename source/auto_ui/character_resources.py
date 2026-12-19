"""Character resource geometry and OCR shared by diagnostics and playtime."""
import math
import re
import unicodedata

RESOURCES = ('HP', 'MP', 'SP')


def resource_boxes(size, geometry):
    """MAINHUD frame 247 text rectangles from playmenu8x6.loc.json.

    HUD origin is logical W-190, Y=1 or 5. Include both Y branches
    and the one-pixel text outline, without searching for OCR digits.
    """
    w, _ = geometry['logical_size']
    sx = geometry['scale'] * size[0] / geometry['render_size'][0]
    sy = geometry['scale'] * size[1] / geometry['render_size'][1]
    boxes = {}
    for name, x, y in (('HP', 3, 32), ('MP', 129, 32), ('SP', 3, 72)):
        box = (math.floor((w-190+x-1)*sx), math.floor(y*sy),
               math.ceil((w-190+x+61)*sx), math.ceil((y+24)*sy))
        # Logical size rounding can put the outer text outline just past the
        # right render edge, as with the other shared automatic regions.
        box = (max(0, box[0]), max(0, box[1]), min(size[0], box[2]), min(size[1], box[3]))
        if 0 <= box[0] < box[2] <= size[0] and 0 <= box[1] < box[3] <= size[1]:
            boxes[name] = box
    return boxes


def parse_resource(text):
    """Require the complete current/maximum pair; never guess a missing slash."""
    text = unicodedata.normalize('NFKC', text).strip()
    match = re.fullmatch(r'([0-9]{1,5})\s*/\s*([0-9]{1,5})', text)
    if not match:
        return None
    current, maximum = map(int, match.groups())
    return (current, maximum) if 0 <= current <= maximum and maximum > 0 else None


class ResourceReader:
    def __init__(self):
        self.backend = None

    def read(self, frame, boxes):
        from PIL import Image, ImageOps
        if self.backend is None:
            from map_engine import RESOURCE_DIR, V2_MANAGED_INSTALL
            from paddle_ocr_backend import PaddleOcrBackend
            self.backend = PaddleOcrBackend(RESOURCE_DIR / 'content' / 'ocr_models.pak'
                if V2_MANAGED_INSTALL else RESOURCE_DIR / 'content-source' / 'ocr_models')
        result = {}
        for name, box in boxes.items():
            crop = frame.crop(box).convert('RGB')
            factor = max(1, 48 / crop.height)
            sample = crop.resize((round(crop.width*factor), round(crop.height*factor)), Image.Resampling.LANCZOS)
            raw = self.backend.recognize(sample, 'en')
            parsed = parse_resource(raw)
            if parsed is None:
                # Bright HUD glyphs become black on white. In particular 77/77
                # can lose its slash against the green SP background in RGB.
                # Require a real slash from OCR; never split bare digits.
                ink = crop.convert('L').point(lambda value: 255 if value > 185 else 0)
                ink = ImageOps.invert(ink).resize((round(crop.width*48/crop.height), 48), Image.Resampling.LANCZOS)
                ink = ImageOps.expand(ink, border=8, fill=255).convert('RGB')
                alternative = self.backend.recognize(ink, 'en')
                candidate = parse_resource(alternative)
                if candidate is not None:
                    raw, parsed = alternative, candidate
            result[name] = (crop, raw, parsed)
        return result
