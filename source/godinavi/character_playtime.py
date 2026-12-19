"""Daily, local character playtime inferred from confirmed maximum resources."""
import math
from datetime import timedelta


def valid_signature(value):
    return (isinstance(value, (tuple, list)) and len(value) == 3
            and all(type(n) is int and 0 < n <= 99999 for n in value))


class DailyPlaytime:
    GAP_SECONDS = 4.0
    CONFIRMATIONS = 2

    def __init__(self, now, saved=None):
        self.day = now.date().isoformat()
        self.records = []
        if isinstance(saved, dict) and saved.get('day') == self.day:
            for row in saved.get('records', []) if isinstance(saved.get('records'), list) else []:
                if not isinstance(row, dict):
                    continue
                keys, seconds = row.get('keys'), row.get('seconds')
                if (isinstance(keys, list) and keys and all(valid_signature(k) for k in keys)
                        and type(seconds) in (int, float) and math.isfinite(seconds)
                        and 0 <= seconds <= 86400):
                    notified = row.get('notified', [])
                    self.records.append(dict(keys=[tuple(k) for k in keys], seconds=float(seconds),
                        notified=[n for n in notified if type(n) is int and n > 0] if isinstance(notified, list) else []))
        self.active = None
        self.signature = None
        self.last_seen = None
        self.last_wall = None
        self.credited_at = self.credited_wall = None
        self.pending = None
        self.pending_count = 0
        self.pending_start = None

    def _find(self, signature):
        return next((r for r in self.records if signature in r['keys']), None)

    def _new(self, signature):
        row = dict(keys=[signature], seconds=0.0, notified=[])
        self.records.append(row)
        return row

    def _rollover(self, now):
        day = now.date().isoformat()
        if day != self.day:
            self.day = day
            self.records = []
            self.active = self._new(self.signature) if self.signature is not None else None
            self.pending = None
            self.pending_count = 0

    def disconnect(self):
        """Keep the last displayed total but require fresh identification."""
        self.last_seen = self.last_wall = None
        self.credited_at = self.credited_wall = None
        self.pending = None
        self.pending_count = 0

    def maintain(self, monotonic, now):
        self._rollover(now)
        if self.last_seen is not None and self.active is not None:
            end = min(monotonic, self.last_seen + self.GAP_SECONDS)
            if self.pending is not None:
                end = min(end, self.pending_start[0])
            if self.credited_at is not None and end > self.credited_at:
                end_wall = now - timedelta(seconds=monotonic-end)
                if end_wall.date() == now.date():
                    self._credit(self.credited_at, self.credited_wall, end, end_wall)
                self.credited_at, self.credited_wall = end, end_wall
        if self.last_seen is not None and monotonic-self.last_seen >= self.GAP_SECONDS:
            self.disconnect()
        if self.pending is not None and monotonic-self.pending_start[0] >= self.GAP_SECONDS:
            self.pending = None
            self.pending_count = 0

    def _credit(self, start, start_wall, end, now):
        delta = max(0.0, end-start)
        if start_wall.date() != now.date():
            # Only the portion after local midnight belongs to the new day.
            midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
            delta = min(delta, max(0.0, (now-midnight).total_seconds()))
        self.active['seconds'] = min(86400.0, self.active['seconds']+delta)

    def observe(self, signature, monotonic, now):
        self.maintain(monotonic, now)
        if not valid_signature(signature):
            self.pending = None
            self.pending_count = 0
            return
        signature = tuple(signature)
        if self.last_seen is not None and signature == self.signature:
            self._credit(self.credited_at, self.credited_wall, monotonic, now)
            self.last_seen, self.last_wall = monotonic, now
            if self.credited_at is None or monotonic > self.credited_at:
                self.credited_at, self.credited_wall = monotonic, now
            self.pending = None
            self.pending_count = 0
            return
        if signature != self.pending:
            self.pending, self.pending_count = signature, 1
            self.pending_start = (monotonic, now)
            return
        self.pending_count += 1
        if self.pending_count < self.CONFIRMATIONS:
            return
        growing = (self.last_seen is not None and self.signature is not None
                   and all(1 <= b-a <= 3 for a,b in zip(self.signature, signature)))
        if growing:
            if signature not in self.active['keys']:
                self.active['keys'].append(signature)
            self._credit(self.credited_at, self.credited_wall, monotonic, now)
        else:
            self.active = self._find(signature)
            if self.active is None:
                self.active = self._new(signature)
            self._credit(*self.pending_start, monotonic, now)
        self.signature = signature
        self.last_seen, self.last_wall = monotonic, now
        if not growing or self.credited_at is None or monotonic > self.credited_at:
            self.credited_at, self.credited_wall = monotonic, now
        self.pending = None
        self.pending_count = 0

    @property
    def formatted(self):
        seconds = int(self.active['seconds']) if self.active else 0
        return f'{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}'

    def snapshot(self):
        return dict(day=self.day, records=[dict(keys=r['keys'][:], seconds=r['seconds'],
                    notified=r['notified'][:]) for r in self.records])

    def take_alert(self, settings):
        """Once per character/day/threshold, only while freshly identified."""
        threshold = settings['seconds']
        if (not settings['enabled'] or not (settings['sound'] or settings['popup'])
                or threshold <= 0 or self.active is None or self.last_seen is None
                or self.pending is not None or self.active['seconds'] < threshold
                or threshold in self.active['notified']):
            return False
        self.active['notified'].append(threshold)
        return True
