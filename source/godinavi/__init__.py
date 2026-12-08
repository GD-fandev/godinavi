"""GodiNavi overlay application."""

from pathlib import Path
import re
import sys

if getattr(sys, "frozen", False):
    from _godinavi_build_version import VERSION as __version__
else:
    __version__ = Path(__file__).with_name("VERSION").read_text(encoding="utf-8").strip()
if not re.fullmatch(r"\d+\.\d+\.\d+", __version__):
    raise ValueError("Invalid application VERSION file")
