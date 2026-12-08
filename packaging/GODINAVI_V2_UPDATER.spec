# -*- mode: python ; coding: utf-8 -*-
import os
import runpy
from PyInstaller.config import CONF

PROJECT_ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))
SOURCE_DIR = os.path.join(PROJECT_ROOT, 'source')
VERSION_DIR = runpy.run_path(os.path.join(SPECPATH, "build_version.py"))["stage_version"](SOURCE_DIR, CONF["workpath"])
ICON_PATH = os.path.join(PROJECT_ROOT, 'private', 'content-source', 'runtime', 'assets', 'icons', 'Godius_104.png')

a = Analysis([os.path.join(SOURCE_DIR, 'v2_updater_app.py')], pathex=[SOURCE_DIR, VERSION_DIR], hookspath=[os.path.join(PROJECT_ROOT, 'packaging', 'hooks')])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='GodiNaviUpdater', console=False, icon=[ICON_PATH])
