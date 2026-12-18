import threading
import time
from concurrent.futures import ThreadPoolExecutor

from desktop_capture import DesktopCapture
from PIL import ImageGrab
from auto_ui.diagnostics import emit, frame_summary


class CaptureCoordinator:
    """Own one capture backend and share a recent full-client frame."""

    def __init__(self, performance=None, max_age_seconds=0.12):
        self.performance = performance
        self.max_age_seconds = max(0.0, float(max_age_seconds))
        self.lock = threading.RLock()
        self.cached_rect = None
        self.cached_frame = None
        self.cached_at = 0.0
        self.camera = None
        self.backend = "Desktop Duplication"
        self._requests = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="screen-capture")
        self._future = None
        self._requested_rect = None
        self._request_generation = 0
        self._closed = False
        try:
            self.camera = DesktopCapture()
        except Exception as exc:
            self.backend = "ImageGrab fallback"
            emit('capture_backend_init_failed', error=exc)
        emit('capture_backend_ready', backend=self.backend)

    def request_frame(self, client_rect):
        """UI consumers poll a single capture job; they never wait on its lock."""
        rect = tuple(int(value) for value in client_rect)
        with self._requests:
            if self._closed:
                return None
            result = None
            age = float('inf')
            if self._future is not None:
                if not self._future.done():
                    return None
                try:
                    if self._requested_rect == rect and self._future_generation == self._request_generation:
                        result, captured_at = self._future.result()
                        age = time.monotonic() - captured_at
                        if age > 1.0:
                            result = None
                except Exception as exc:
                    emit('capture_worker_exception', error=exc)
            if result is None or age >= self.max_age_seconds:
                self._requested_rect = rect
                self._future_generation = self._request_generation
                self._future = self._executor.submit(self._capture_requested, rect)
            return result

    def _capture_requested(self, rect):
        frame = self.capture_client(rect)
        return frame, time.monotonic()

    def capture_client(self, client_rect, max_age_seconds=None):
        rect = tuple(int(value) for value in client_rect)
        max_age = self.max_age_seconds if max_age_seconds is None else max(0.0, float(max_age_seconds))
        now = time.monotonic()
        with self.lock:
            if (
                self.cached_frame is not None
                and self.cached_rect == rect
                and now - self.cached_at <= max_age
            ):
                if self.performance is not None:
                    self.performance.record("capture_shared_hit", 0.0)
                return self.cached_frame

            started = time.perf_counter()
            cpu_started = time.process_time()
            emit('capture_begin', backend=self.backend, rect=rect)
            if self.camera is not None:
                try:
                    frame, _info = self.camera.capture_client(rect)
                except Exception as exc:
                    emit('capture_failed', error=exc, backend=self.backend, rect=rect)
                    # Output topology/access can change after a monitor switch.
                    # Release duplicated outputs and retry on the next tick.
                    self.camera.close()
                    self.camera = DesktopCapture()
                    self.invalidate()
                    return None
            else:
                frame = ImageGrab.grab(bbox=rect, all_screens=True).convert("RGB")
            if self.performance is not None:
                self.performance.record(
                    "capture_full_client",
                    time.perf_counter() - started,
                    time.process_time() - cpu_started,
                )
            if frame is not None:
                emit('capture_ok', backend=self.backend, rect=rect,
                     elapsed_ms=round((time.perf_counter()-started)*1000, 1),
                     details=lambda: frame_summary(frame))
                self.cached_rect = rect
                self.cached_frame = frame
                self.cached_at = time.monotonic()
            return frame

    def invalidate(self):
        if hasattr(self, '_requests'):
            with self._requests:
                self._request_generation += 1
        with self.lock:
            self.cached_rect = None
            self.cached_frame = None
            self.cached_at = 0.0

    def close(self):
        if hasattr(self, '_requests'):
            with self._requests:
                self._closed = True
            self._executor.shutdown(wait=False, cancel_futures=True)
        with self.lock:
            camera, self.camera = self.camera, None
            self.invalidate()
        if camera is not None:
            try:
                camera.close()
            except Exception:
                pass
