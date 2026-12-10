"""Separate equipment, shoe and once-per-set contributions for the catalog."""
from armor_catalog_store import enhanced_stats


def stat_breakdown(store, items_by_id, item, level=0, set_enabled=False, shoe_level=0):
    base = dict(item.get('stats') or {})
    own = enhanced_stats(item, level, store.enhancement_steps(item['category']))
    if own is None:
        return None
    effect = item.get('set_effect') or {}
    shoe = items_by_id.get(effect.get('required_item', {}).get('id'))
    if item['category'] not in {'armor', 'clothes'} or not shoe or shoe.get('category') != 'shoes':
        shoe = None
    shoe_base = dict(shoe.get('stats') or {}) if shoe and set_enabled else {}
    shoe_stats = enhanced_stats(shoe, shoe_level, store.enhancement_steps('shoes')) if shoe and set_enabled else {}
    bonuses = dict(effect.get('bonuses', {})) if set_enabled else {}
    total = dict(own)
    # Reciprocal set_effect records are the same set bonus, not two bonuses.
    for contribution in (shoe_stats, bonuses):
        for key, value in contribution.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                total[key] = total.get(key, 0) + value
    return {'base': base, 'equipment': own,
            'enhancement': {key: value - base.get(key, 0) for key, value in own.items()},
            'shoe_item': shoe, 'shoe_base': shoe_base, 'shoes': shoe_stats,
            'shoe_enhancement': {key: value - shoe_base.get(key, 0) for key, value in shoe_stats.items()},
            'set_bonus': bonuses, 'total': total}


def enhanced_value(base, bonus):
    return f'{base + bonus} ({base}{bonus:+})'


def worn_weight(items_by_id, worn):
    """Count equipped slots once, and the actual body/shoe set bonus once."""
    base = sum((items_by_id.get(entry['id'], {}).get('stats') or {}).get('weight', 0)
               for entry in worn.values())
    body = items_by_id.get(worn.get('body', {}).get('id'), {})
    effect = body.get('set_effect') or {}
    required = effect.get('required_item', {}).get('id')
    bonus = 0
    if (body.get('category') in {'armor', 'clothes'} and required
            and worn.get('leg', {}).get('id') == required):
        bonus = effect.get('bonuses', {}).get('weight', 0)
    return base + bonus, base, bonus
