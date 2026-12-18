"""Client-relative, non-interactive marker for the next town tile."""
import time
import tkinter as tk
import zlib

from .town_route import TownRoute

CLEAR = "#010203"


def offset(step):
    dx, dy = step
    return (dx-dy)*48, (dx+dy)*24


def paint(canvas, step):
    """Gold chevron pointing along the projected tile direction."""
    dx, dy = offset(step)
    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
    canvas.delete("all")

    def polygon(color, points, shadow=0):
        canvas.create_polygon([(21+sx*x, 13+sy*y+shadow) for x, y in points],
                              fill=color, outline=color, width=1)

    edge = [(6, -12), (16, 8), (-17, 11), (-18, 3), (1, 1), (-2, -9)]
    polygon("#211505", edge, 2)
    polygon("#301d08", edge)
    polygon("#e99521", [(5, -10), (13, 7), (-16, 9), (-16, 5), (4, 3), (0, -8)])
    polygon("#ffcf49", [(5, -10), (12, 5), (-16, 7), (-16, 5), (4, 3), (0, -8)])
    polygon("#fff3aa", [(4, -9), (11, 5), (7, 3), (1, -8)])
    polygon("#fff3aa", [(-15, 5), (4, 3), (7, 4), (-15, 6)])


class FacilityGuide:
    def __init__(self, root):
        self.root = root
        self.window = None
        self.key = self.route = self.step = self.position = None
        self.last_tile = None
        self.motion = None

    def hide(self):
        self.last_tile = None
        self.motion = None
        if self.window is not None and self.position is not None:
            self.window.withdraw()
        self.position = None

    def close(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None
        self.position = self.step = self.key = self.route = None

    def display(self, hwnd, rect, step):
        from map_engine import set_window_click_through
        from auto_ui.region_display import exclude_from_capture
        from .window_attachment import attach_above
        if self.window is None:
            win = self.window = tk.Toplevel(self.root)
            win.withdraw()
            win.overrideredirect(True)
            win.configure(bg=CLEAR)
            win.wm_attributes("-transparentcolor", CLEAR)
            win.attributes("-alpha", 0.88)
            self.canvas = tk.Canvas(win, bg=CLEAR, width=43, height=29,
                                    borderwidth=0, highlightthickness=0)
            self.canvas.pack()
            win.geometry("43x29")
            set_window_click_through(win, True)
            exclude_from_capture(win, False)
        if self.step != step:
            paint(self.canvas, step)
            self.step = step
        left, top, right, bottom = rect
        dx, dy = offset(step)
        x = (left+right)//2 + dx - 21
        y = (top+bottom)//2 + dy - 13
        if self.position != (hwnd, x, y):
            attach_above(self.window, hwnd, x, y)
            if self.position is None:
                set_window_click_through(self.window, True)
            self.position = hwnd, x, y

    def update(self, controls, visible, hwnd):
        from .window_attachment import owner_group_is_foreground, native_window_handle
        engine = controls.engine
        record = engine.active_map or {}
        rect = getattr(controls.app, "client_rect", None)
        point = getattr(engine, "current_game_coordinate", None)
        grid = record.get("navigationGrid")
        if (not visible or not controls.selected or not rect or not point or not grid
                or getattr(engine, "pending_map_id", None)
                or getattr(engine, "map_miss_started_at", None) is not None):
            self.hide()
            return
        key = (record["id"], id(grid), controls.selected)
        if not owner_group_is_foreground(hwnd, native_window_handle(engine.map_window)):
            # OCR pauses outside the game. Keep the last displayed direction for
            # screenshots without computing a new route from stale coordinates.
            if self.position and self.position[0] == hwnd and self.key == key and self.step:
                self.display(hwnd, rect, self.step)
            else:
                self.hide()
            return
        if time.monotonic() - getattr(engine, "last_coordinate_at", 0) > 2.5:
            self.hide()
            return
        if self.key != key:
            self.last_tile = None
            self.motion = None
            self.key = key
            try:
                self.route = TownRoute(grid, controls.selected_points(record))
            except (KeyError, TypeError, ValueError, zlib.error):
                self.route = None
        step = None
        if self.route:
            preferred = None
            if self.last_tile is not None:
                dx, dy = point[0]-self.last_tile[0], point[1]-self.last_tile[1]
                if abs(dx)+abs(dy) <= 3:
                    preferred = self.step
                    # A single sideways step can be a lane change. Keep the
                    # previous heading unless the player continues another way.
                    if bool(dx) != bool(dy):
                        motion = ((dx > 0)-(dx < 0), (dy > 0)-(dy < 0))
                        if motion == self.motion or abs(dx)+abs(dy) > 1:
                            preferred = motion
                        self.motion = motion
                else:
                    self.motion = None
            step = self.route.next_step(point, preferred)
            self.last_tile = tuple(point)
        if step is None:
            self.hide()
        elif step == (0, 0):
            self.hide()
            controls.selected = None
            controls.refresh()
        else:
            self.display(hwnd, rect, step)
