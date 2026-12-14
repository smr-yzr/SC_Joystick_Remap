# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all

# defaultProfile.xml / global_*.ini sind als Fallback eingebaut (private Nutzung). Vorrang hat zur Laufzeit
# die eigene Data.p4k (gamedata.py, Cache unter %APPDATA%), damit die Daten nach Patches aktuell bleiben.
# Nur einbinden, wenn die Dateien lokal vorhanden sind (im oeffentlichen Repo fehlen sie).
datas = [('icon.ico', '.')] + [(f, '.') for f in ('defaultProfile.xml', 'global_en.ini', 'global_de.ini') if os.path.isfile(f)]
binaries = []
hiddenimports = ['p4k', 'gamedata']
for pkg in ('customtkinter', 'zstandard'):
    tmp_ret = collect_all(pkg)
    datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SC_Joystick_Remap',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
)
