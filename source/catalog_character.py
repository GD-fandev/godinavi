"""Catalog fitting-room state, independent from browsing and comparison."""
from PIL import Image

# Independent hair choices include event styles but exclude costume-only heads.
# Head 45 is selectable; the integrated Tiamat head 83 is not.
# Catalogued one-handed type codes are 0, 2, 4.
SELECTABLE_HAIR_IDS = frozenset(str(n) for n in (*range(27), *range(30, 46)))

HAIR_COLOR_NAMES = {
    'KR': ('금색', '흰색', '빨강', '검정', '파랑', '갈색', '초록', '하늘색', '보라'),
    'JP': ('金色', '白', '赤', '黒', '青', '茶色', '緑', '水色', '紫'),
    'EN': ('Gold', 'White', 'Red', 'Black', 'Blue', 'Brown', 'Green', 'Light blue', 'Purple'),
    'ZH': ('金色', '白色', '紅色', '黑色', '藍色', '棕色', '綠色', '淺藍色', '紫色'),
}


def comparison_group(item):
    category = item.get('category')
    return 'body' if category in {'clothes', 'armor'} else category


def character_preferences(value):
    value = value if isinstance(value, dict) else {}
    result = {'gender': value.get('gender') if value.get('gender') in {'male', 'female'} else 'male'}
    from catalog_backgrounds import BACKGROUND_IDS
    result['background'] = value.get('background') if value.get('background') in BACKGROUND_IDS else 'warehouse'
    worn = value.get('worn', {})
    worn = worn if isinstance(worn, dict) else {}
    result['worn'] = {}
    for gender in ('male', 'female'):
        saved = value.get(gender, {})
        saved = saved if isinstance(saved, dict) else {}
        result[gender] = {
            key: str(saved.get(key, '0')) if str(saved.get(key, '0')).isdigit() else '0'
            for key in ('style', 'color')}
        equipment = worn.get(gender, {})
        equipment = equipment if isinstance(equipment, dict) else {}
        result['worn'][gender] = {}
        for slot in ('body', 'leg', 'shield', 'weapon'):
            entry = equipment.get(slot)
            if not isinstance(entry, dict) or not isinstance(entry.get('id'), str):
                continue
            try:
                level = max(0, min(9, int(entry.get('enhancement', 0))))
            except (TypeError, ValueError, OverflowError):
                level = 0
            item = {'id': entry['id'], 'color': str(entry.get('color', '0'))}
            if level:
                item['enhancement'] = level
            result['worn'][gender][slot] = item
    return result


class CatalogCharacter:
    def __init__(self, store, preferences):
        self.store = store
        self.preferences = character_preferences(preferences)
        self.manifest = None
        self.worn = {gender: {} for gender in ('male', 'female')}
        self.cache = {}
        saved_worn = self.preferences['worn']
        self.preferences['worn'] = self.worn
        if any(saved_worn.values()):
            items = {item['id']: item for item in self.store.items()}
            saved_gender = self.gender
            for gender, equipment in saved_worn.items():
                self.preferences['gender'] = gender
                # Replay through wear() so removed items, wrong genders,
                # unavailable dyes and incompatible weapon/shield pairs cannot
                # bypass the same rules used for interactive fitting.
                for slot, entry in equipment.items():
                    item = items.get(entry['id'])
                    if not item:
                        continue
                    actual_slot = {'shoes': 'leg', 'shield': 'shield', 'weapon': 'weapon',
                                   'clothes': 'body', 'armor': 'body', 'outfit': 'body'}.get(item['category'])
                    if actual_slot == slot:
                        self.wear(item, entry['color'], enhancement=entry.get('enhancement', 0))
            self.preferences['gender'] = saved_gender

    @property
    def gender(self):
        return self.preferences['gender']

    def data(self):
        if self.manifest is None:
            self.manifest = self.store.backend.read_json('character_preview.json')
        return self.manifest

    def styles(self):
        # A defensive allowlist also rejects costume parts in edited manifests
        # and old/corrupt saved settings.
        return [s for s in self.data()['genders'][self.gender]['styles']
                if str(s.get('id')) in SELECTABLE_HAIR_IDS]

    def appearance(self):
        saved = self.preferences[self.gender]
        styles = self.styles()
        style = next((s for s in styles if s['id'] == saved['style']), styles[0])
        color = next((c for c in style['colors'] if c['id'] == saved['color']), style['colors'][0])
        saved.update(style=style['id'], color=color['id'])
        return style, color

    def can_wear(self, item, switch_gender=False):
        return bool(item and not (item.get('category') == 'weapon' and item.get('tier', 0) >= 4)
                    and item.get('gender') in {'male', 'female', 'unisex'}
                    and (switch_gender or item.get('gender') in {self.gender, 'unisex'})
                    and item.get('id') in self.data().get('equipment', {}))

    def wear(self, item, color_id, switch_gender=False, enhancement=0):
        if not self.can_wear(item, switch_gender):
            return False
        colors = self.data()['equipment'][item['id']]
        color_id = str(color_id)
        if color_id not in colors:
            color_id = '0' if '0' in colors else next(iter(colors))
        if switch_gender and item['gender'] != 'unisex':
            self.preferences['gender'] = item['gender']
        slot = {'shoes': 'leg', 'shield': 'shield', 'weapon': 'weapon'}.get(item['category'], 'body')
        worn = self.worn[self.gender]
        if slot == 'weapon' and str(item.get('weapon_type')) not in {'0', '2', '4'}:
            worn.pop('shield', None)
        elif slot == 'shield' and worn.get('weapon'):
            weapon = next((entry for entry in self.store.items() if entry['id'] == worn['weapon']['id']), {})
            if str(weapon.get('weapon_type')) not in {'0', '2', '4'}:
                worn.pop('weapon', None)
        self.worn[self.gender][slot] = {'id': item['id'], 'color': color_id}
        from armor_catalog_store import supports_enhancement
        if supports_enhancement(item) and enhancement:
            self.worn[self.gender][slot]['enhancement'] = max(0, min(9, int(enhancement)))
        return True

    def reset_equipment(self):
        self.worn[self.gender].clear()

    def image(self, pixel_scale=1, elapsed=0, background=None, background_key=None):
        data = self.data()
        base = data['genders'][self.gender]
        _, hair = self.appearance()
        layers = []
        for part in ('leg', 'body'):
            worn = self.worn[self.gender].get(part)
            layers.append(data['equipment'][worn['id']][worn['color']] if worn else base[part])
        body = self.worn[self.gender].get('body', {})
        if body.get('id') not in data.get('covers_hair', []):
            layers.append(hair['image'])
        shield = self.worn[self.gender].get('shield')
        if shield:
            path = data['gender_equipment'][shield['id']][self.gender]
            # g-closet's idle/front-left order: female shield behind the body,
            # male shield in front. Both use their own positioned sprites.
            if self.gender == 'female':
                layers.insert(0, path)
            else:
                layers.append(path)
        weapon = self.worn[self.gender].get('weapon')
        if weapon:
            path = data['gender_equipment'][weapon['id']][self.gender]
            item = next(i for i in self.store.items() if i['id'] == weapon['id'])
            if item.get('weapon_type') == '54' or (self.gender == 'male' and item.get('weapon_type') != '27'):
                layers.insert(0, path)
            else:
                layers.append(path)
        outlines = {}
        for slot in ('body', 'weapon'):
            worn = self.worn[self.gender].get(slot)
            if worn and worn.get('enhancement', 0) >= 7:
                item = next(i for i in self.store.items() if i['id'] == worn['id'])
                path = (data['gender_equipment'][worn['id']][self.gender] if slot == 'weapon'
                        else data['equipment'][worn['id']][worn['color']])
                outlines[path] = (item, worn['enhancement'])
        for path in layers:
            if path not in self.cache:
                self.cache[path] = self.store.image(path)
            if self.cache[path].size != tuple(data['size']):
                raise ValueError('Character layer size mismatch')
        presets = {path: self.store.enhancement_visual_preset(item, level)
                   for path, (item, level) in outlines.items()}
        presets = {path: preset for path, preset in presets.items() if preset}
        signature = (tuple(layers), tuple((path, level) for path, (_, level) in outlines.items()),
                     background_key if background_key is not None else (background.tobytes() if background is not None else None))
        if signature != getattr(self, '_effect_signature', None):
            self._effect_signature = signature
            self._emitters = []
            if presets:
                from catalog_glow import compose_layers, Sparkles, weapon_segment
                import numpy as np
                self._effect_base = compose_layers({path: self.cache[path] for path in layers}, presets,
                                                  background if background is not None else (21, 19, 16))
                for path, preset in presets.items():
                    sparkle = preset.get('sparkle', {})
                    if not sparkle.get('enabled'):
                        continue
                    segment = None
                    if preset['kind'] == 'weapon':
                        if base['body'] not in self.cache:
                            self.cache[base['body']] = self.store.image(base['body'])
                        segment = weapon_segment(self.cache[path], self.cache[base['body']], outlines[path][0]['weapon_type'])
                        if segment is None:
                            continue
                    # Sparkle placement uses the full sprite draw quad,
                    # including transparent padding, not the alpha bounds.
                    # Trimming it collapses armor sparkles to the abdomen.
                    bounds = ((0, 0, *self.cache[path].size) if preset['kind'] == 'armor'
                              else self.cache[path].getbbox())
                    emitter = Sparkles(sparkle, bounds, segment)
                    texture_path = sparkle['texture']
                    if texture_path not in self.cache:
                        self.cache[texture_path] = self.store.image(texture_path)
                    visibility = np.ones((data['size'][1], data['size'][0]), dtype=np.float32)
                    for front in layers[layers.index(path)+1:]:
                        visibility *= 1-np.asarray(self.cache[front].getchannel('A'), dtype=np.float32)/255
                    self._emitters.append((emitter, self.cache[texture_path], visibility))
            else:
                self._effect_base = background.convert('RGBA').copy() if background is not None else Image.new('RGBA', tuple(data['size']))
                for path in layers:
                    self._effect_base.alpha_composite(self.cache[path])
        if not self._emitters:
            return self._effect_base.copy()
        import numpy as np
        canvas = np.asarray(self._effect_base.convert('RGB'), dtype=np.float32)/255
        for emitter, texture, visibility in self._emitters:
            emitter.step(elapsed)
            emitter.draw(canvas, texture, visibility)
        return Image.fromarray(np.uint8(np.clip(canvas*255, 0, 255)), 'RGB').convert('RGBA')

    def has_animated_effects(self):
        return bool(getattr(self, '_emitters', ()))
