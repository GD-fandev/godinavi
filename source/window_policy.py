"""Placement only. Capture and OCR must always use the real client rectangle."""
import ctypes

KEY = "minimap_boundary_restricted"  # preserve the 3.2.0 setting
MODAL_KEY = "modal_boundary_restricted"
ANCHOR = "free_window_reference"
_config = None
client = None


def configure(config):
    global _config, client
    _config, client = config, None
    if config is not None:
        config.setdefault(MODAL_KEY, overlay_default())


def overlay_default():
    return bool((_config or {}).get(KEY, True))


def desktop():
    metrics = ctypes.windll.user32.GetSystemMetrics
    x, y = metrics(76), metrics(77)
    return x, y, x + metrics(78), y + metrics(79)


def valid(rect):
    return (isinstance(rect, (tuple, list)) and len(rect) == 4
            and all(isinstance(v, int) for v in rect)
            and rect[2] > rect[0] and rect[3] > rect[1])



OVERLAYS = ("dock", "favorites", "minimap", "world", "clock", "stopwatch",
            "timer", "monsters", "chat", "party_buff", "warning")
MODES = "overlay_boundary_modes"
ANCHORS = "overlay_free_references"


class Placement:
    def __init__(self, name=None):
        self.name = name

    def mode(self):
        if self.name is None:
            return "inside" if (_config or {}).get(MODAL_KEY, True) else "free"
        modes = (_config or {}).get(MODES)
        value = modes.get(self.name) if self.name and isinstance(modes, dict) else None
        return value if value in ("inside", "free") else "default"

    def restricted(self):
        mode = self.mode()
        return mode == "inside" if mode != "default" else overlay_default()

    def reference(self, rect):
        if not rect or self.restricted():
            return rect
        refs = _config.get(ANCHORS)
        saved = refs.get(self.name) if self.name and isinstance(refs, dict) else _config.get(ANCHOR)
        return tuple(saved) if valid(saved) else rect

    def bounds(self, rect):
        return rect if self.restricted() or not rect else desktop()

    def fit(self, rect, x, y, w, h):
        if not rect:
            return x, y
        left, top, right, bottom = self.bounds(rect)
        return max(left, min(x, right-w)), max(top, min(y, bottom-h))

    def relative(self, rect, x, y):
        left, top = self.reference(rect)[:2]
        return x-left, y-top


modal = Placement()
restricted, reference, bounds, fit, relative = (
    modal.restricted, modal.reference, modal.bounds, modal.fit, modal.relative)
dock, favorites, minimap, world, clock, stopwatch, timer, monsters, chat, party_buff, warning = policies = tuple(
    Placement(name) for name in OVERLAYS)


def update(rect):
    """Preserve old relative offsets, freezing the origin independently in free mode."""
    global client
    client = rect
    if _config is None or not valid(rect):
        return False
    changed = False
    if not restricted() and not valid(_config.get(ANCHOR)):
        _config[ANCHOR] = list(rect)
        changed = True
    for policy in policies:
        if policy.restricted():
            continue
        if not isinstance(_config.get(ANCHORS), dict):
            _config[ANCHORS] = {}
        refs = _config[ANCHORS]
        if not valid(refs.get(policy.name)):
            refs[policy.name] = list(rect)
            changed = True
    return changed


def change(*, enabled=None, modes=None, modal_inside=None):
    previous = minimap.restricted()
    if enabled is not None:
        _config[KEY] = bool(enabled)
    if modal_inside is not None:
        _config[MODAL_KEY] = bool(modal_inside)
    if modes is not None:
        _config[MODES] = {k: v for k, v in modes.items()
                          if k in OVERLAYS and v in ("inside", "free")}
    if restricted():
        _config.pop(ANCHOR, None)
    refs = _config.get(ANCHORS)
    if isinstance(refs, dict):
        for policy in policies:
            if policy.restricted():
                refs.pop(policy.name, None)
    update(client)
    return previous != minimap.restricted()
