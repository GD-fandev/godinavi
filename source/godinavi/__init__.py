"""GodiNavi overlay application."""

from pathlib import Path
import re

__version__ = Path(__file__).with_name("VERSION").read_text(encoding="utf-8").strip()
if not re.fullmatch(r"\d+\.\d+\.\d+", __version__):
    raise ValueError("Invalid application VERSION file")
