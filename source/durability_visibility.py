"""Reject durability digits covered by colored equipment artwork."""
import numpy as np


def number_obscured(crop):
    """Check the digit interior before preprocessing can erase colored strokes.

    Ignore panel borders. Never reconstruct a digit hidden behind weapon art.
    """
    rgb = np.asarray(crop.convert("RGB")).astype(np.int16)
    height, width = rgb.shape[:2]
    rgb = rgb[max(1, height // 8):max(2, height - height // 8),
              max(1, width // 5):max(2, width - width // 5)]
    if not rgb.size:
        return False
    colored = (np.ptp(rgb, axis=2) > 65) & (rgb.max(axis=2) > 140)
    return bool(colored.mean() > 0.04 and colored.sum() >= 3)
