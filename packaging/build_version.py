"""Generate EXE-contained version metadata from the single editable VERSION."""
from pathlib import Path
import re


def stage_version(source_dir, work_dir):
    version = (Path(source_dir) / 'godinavi/VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('Invalid application VERSION file')
    target = Path(work_dir) / 'version-metadata'
    target.mkdir(parents=True, exist_ok=True)
    (target / '_godinavi_build_version.py').write_text(
        f'VERSION = {version!r}\n', encoding='utf-8')
    return str(target)
