"""Native map scenes for the fitting room, sharing the character's pixel scale."""
import math

from PIL import Image

BACKGROUND_IDS = ('warehouse', 'snow', 'grass', 'cave', 'city')
BACKGROUND_NAMES = {
    'KR': ('창고', '눈밭', '초원', '동굴', '도시'),
    'JP': ('倉庫', '雪原', '草原', '洞窟', '街'),
    'EN': ('Warehouse', 'Snowfield', 'Grassland', 'Cave', 'City'),
    'ZH': ('倉庫', '雪地', '草原', '洞窟', '城市'),
}


def scene_layout(source, viewport, character_size):
    """Return native background, character box, and common display scale."""
    width, height = viewport
    cw, ch = character_size
    scale = min(3, width/cw, height/ch)
    # Native assets are deliberately larger than the visible map region.
    scale = max(scale, width/source.width, height/source.height)
    nw, nh = math.ceil(width/scale), math.ceil(height/scale)
    left, top = (source.width-nw)//2, (source.height-nh)//2
    scene = source.crop((left, top, left+nw, top+nh)).convert('RGBA')
    x, y = (nw-cw)//2, (nh-ch)//2
    return scene, (x, y, x+cw, y+ch), scale
