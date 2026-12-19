"""Local successful monitor-capture backend choices; independent of OCR results."""
import json
import os
from pathlib import Path
import tempfile
from auto_ui.diagnostics import emit
from v2_settings import user_root


class CapturePreferences:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else user_root() / 'capture-backends.json'
        self.values = {}
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if data.get('version') == 1 and isinstance(data.get('outputs'), dict):
                self.values = {k: v for k, v in data['outputs'].items()
                               if isinstance(k, str) and v in ('dxgi', 'winrt')}
        except (OSError, ValueError, AttributeError):
            pass

    def get(self, output):
        return self.values.get(output, 'dxgi')

    def remember(self, output, backend):
        if self.values.get(output) == backend:
            return
        self.values[output] = backend
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                             prefix=self.path.name, suffix='.tmp', delete=False) as f:
                temporary = f.name
                json.dump({'version': 1, 'outputs': self.values}, f)
            os.replace(temporary, self.path)
        except OSError as exc:
            emit('capture_preference_save_failed', error=exc)
        finally:
            if temporary and os.path.exists(temporary):
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
