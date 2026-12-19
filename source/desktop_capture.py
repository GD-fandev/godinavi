"""Visible full-monitor capture with remembered DXGI/WGC failover, then crop."""
import os
import time
from PIL import Image
from auto_ui.diagnostics import emit
from capture_preferences import CapturePreferences


def intersect(a, b):
    box = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
    return box if box[2] > box[0] and box[3] > box[1] else None


class DesktopCapture:
    def __init__(self, module=None, preferences=None):
        if module is None:
            import dxcam as module
        self.module = module
        self.cameras = {}
        self.preferences = preferences if preferences is not None else CapturePreferences()
        self.backends = {}
        self.retry_at = {}
        self.waiting_since = {}

    def _release(self, key):
        self.waiting_since.pop(key, None)
        camera = self.cameras.pop(key, None)
        if camera is not None:
            try:
                camera.release()
            except Exception:
                pass

    def _grab_output(self, key, name, size):
        if time.monotonic() < self.retry_at.get(key, 0):
            return None
        preferred = self.backends.get(key, self.preferences.get(name))
        other = 'winrt' if preferred == 'dxgi' else 'dxgi'
        for backend in (preferred, other):
            self.backends[key] = backend
            try:
                camera = self.cameras.get(key)
                if camera is None:
                    if backend == 'winrt':
                        os.environ.setdefault('DXCAM_WINRT_CURSOR_CAPTURE', '0')
                    camera = self.module.create(device_idx=key[0], output_idx=key[1],
                        output_color='RGB', backend=backend, processor_backend='numpy')
                    self.cameras[key] = camera
                    emit('capture_output_ready', interval=0, output=name, backend=backend)
                # Both backends capture the WHOLE monitor, with visible occlusion.
                frame = camera.grab(new_frame_only=False)
                if frame is None:
                    started = self.waiting_since.setdefault(key, time.monotonic())
                    if time.monotonic() - started < 3.0:
                        return None
                    raise RuntimeError('Capture frame wait timed out')
                if frame.ndim != 3 or frame.shape[2] != 3 or (frame.shape[1], frame.shape[0]) != size:
                    raise RuntimeError('Monitor frame dimensions changed')
                self.waiting_since.pop(key, None)
                self.preferences.remember(name, backend)
                return frame
            except Exception as exc:
                self._release(key)
                emit('capture_output_failed', error=exc, output=name, backend=backend)
        self.retry_at[key] = time.monotonic() + 5.0
        return None

    def capture_client(self, rect):
        left, top, right, bottom = rect
        if right <= left or bottom <= top:
            raise ValueError("Invalid client rectangle")
        client = Image.new("RGB", (right-left, bottom-top))
        covered = 0
        outputs = []
        # Installed DXcam exposes desktop coordinates through its output descriptors.
        # Keep this version-specific access isolated here; never assume primary-monitor origin.
        for device_id, device_outputs in enumerate(self.module.__dict__["__factory"].outputs):
            for output_id, output in enumerate(device_outputs):
                output.update_desc()
                emit(f'capture_output_{device_id}_{output_id}', attached=bool(output.attached_to_desktop),
                     desktop_rect=(output.desc.DesktopCoordinates.left, output.desc.DesktopCoordinates.top,
                                   output.desc.DesktopCoordinates.right, output.desc.DesktopCoordinates.bottom))
                if not output.attached_to_desktop:
                    continue
                r = output.desc.DesktopCoordinates
                desktop = (r.left, r.top, r.right, r.bottom)
                overlap = intersect(rect, desktop)
                if overlap is None:
                    continue
                key = (device_id, output_id)
                name = str(getattr(output, 'devicename', f'{device_id}:{output_id}'))
                # Deliberately NO region argument. Crop only after full output acquisition.
                frame = self._grab_output(key, name, (r.right-r.left, r.bottom-r.top))
                if frame is None:
                    return None, {'backend': self.backends.get(key), 'waiting': True}
                full = Image.fromarray(frame, mode="RGB")
                x1, y1, x2, y2 = overlap
                client.paste(full.crop((x1-r.left, y1-r.top, x2-r.left, y2-r.top)), (x1-left, y1-top))
                covered += (x2-x1)*(y2-y1)
                outputs.append({"device": device_id, "output": output_id, "backend": self.backends[key], "desktop_rect": desktop,
                                "full_frame_size": full.size})
        if covered != (right-left)*(bottom-top):
            raise RuntimeError("게임 영역이 모니터 밖에 있어 전체 캡처 불가")
        return client, {"backend": '+'.join(sorted({o['backend'] for o in outputs})), "strategy": "full_output_then_client_crop",
                        "outputs": outputs}

    def close(self):
        for key in list(self.cameras):
            self._release(key)
