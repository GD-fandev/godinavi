"""Static town routes. No game input or process access."""
import base64
from functools import lru_cache
from heapq import heappop, heappush
import zlib


def neighbors(index, width, count):
    if index >= width:
        yield index - width
    if index % width != width - 1:
        yield index + 1
    if index + width < count:
        yield index + width
    if index % width:
        yield index - 1


def decode(encoded, size):
    decoder = zlib.decompressobj()
    data = decoder.decompress(base64.b64decode(encoded, validate=True), size+1)
    if len(data) != size or not decoder.eof or decoder.unused_data or max(data) > 3:
        raise ValueError("Bad town terrain")
    return data


@lru_cache(maxsize=4)
def clearance_costs(floor, width):
    """Penalize walls, corners and nearby obstacles, without closing narrow lanes."""
    size = len(floor)
    costs = bytearray(size)
    for i, open_tile in enumerate(floor):
        if open_tile:
            exits = sum(floor[j] for j in neighbors(i, width, size))
            if exits < 4:
                costs[i] = 6 if exits == 3 else 8
    for i, open_tile in enumerate(floor):
        if open_tile and not costs[i] and any(costs[j] >= 6 for j in neighbors(i, width, size)):
            costs[i] = 2
    return bytes(costs)


class TownRoute:
    """Weighted search from the selected doors. Reuse it after every detour."""
    def __init__(self, grid, facilities):
        w, h = grid["width"], grid["height"]
        if not (type(w) is int and type(h) is int and 0 < w <= 512 and 0 < h <= 512):
            raise ValueError("Invalid town size")
        self.width, self.height = w, h
        size = w*h
        variants = grid["variants"]
        normal = decode(variants["normal"], size)
        winter = decode(variants["_1225"], size) if "_1225" in variants else normal
        # OCR cannot distinguish seasonal versions. Only lead onto common floor
        # or a shared entrance. A seasonal-only floor can still be the origin.
        floor = self.floor = bytes(not (a or b) for a, b in zip(normal, winter))
        self.possible = bytes(not a or not b for a, b in zip(normal, winter))
        doors = set()
        for facility in facilities:
            x, y = facility["x"], facility["y"]
            if 0 <= x < w and 0 <= y < h:
                i = y*w+x
                if normal[i] & winter[i] & 2:
                    doors.add(i)
        # Expand a multi-tile doorway without walking through other events.
        queue = sorted(doors)
        for i in queue:
            for j in neighbors(i, w, size):
                if j not in doors and normal[j] & winter[j] & 2:
                    doors.add(j)
                    queue.append(j)
        self.doors = doors
        penalty = clearance_costs(floor, w)
        steps = self.steps = [-1]*size
        cost = self.cost = [float("inf")]*size
        onward = self.onward = [-1]*size
        frontier = []
        for i in doors:
            steps[i] = cost[i] = 0
            heappush(frontier, (0, i))
        while frontier:
            distance, i = heappop(frontier)
            if distance != cost[i]:
                continue
            for j in neighbors(i, w, size):
                if not floor[j]:
                    continue
                # Prefer continuing a straight stretch over a series of short turns.
                turn = onward[i] >= 0 and onward[i]-i != i-j
                candidate = distance + 10 + penalty[j] + (4 if turn else 0)
                if candidate < cost[j]:
                    cost[j] = candidate
                    steps[j] = steps[i]+1
                    onward[j] = i
                    heappush(frontier, (candidate, j))

    def _can_continue(self, x, y, direction):
        # Allow parallel lanes, but turn early before a wall or a dead end.
        dx, dy = direction
        w = self.width
        i = y*w+x
        for _ in range(3):
            x, y = x+dx, y+dy
            if not (0 <= x < w and 0 <= y < self.height):
                return False
            j = y*w+x
            if not self.floor[j] or self.steps[j] != self.steps[i]-1 or self.cost[j] >= self.cost[i]:
                return False
            if self.steps[j] <= 2:
                return True
            i = j
        return True

    def next_step(self, point, preferred=None):
        """Return a tile delta, (0,0) for arrival, or None for no safe direction."""
        x, y = point
        w = self.width
        if not (0 <= x < w and 0 <= y < self.height):
            return None
        i = y*w+x
        if i in self.doors:
            return (0, 0)
        if not self.possible[i]:
            return None
        j = self.onward[i]
        if j < 0:
            # A seasonal-only start may exit onto a common tile.
            options = [k for k in neighbors(i, w, len(self.steps)) if self.steps[k] >= 0]
            if not options:
                return None
            j = min(options, key=self.cost.__getitem__)
        if not self.steps[j]:
            return (0, 0)
        if preferred and self.steps[i] > 2 and self._can_continue(x, y, preferred):
            return preferred
        return (j%w-x, j//w-y)
