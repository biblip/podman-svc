# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules

a = Analysis(
    ['podman-svc.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        # dnspython needed for eventlet DNS resolution
    ] + collect_submodules("eventlet") + collect_submodules('dns') + collect_submodules('OpenSSL'),
    hookspath=['.'],
    hooksconfig={},
    runtime_hooks=['runtime-hook-eventlet.py'],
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
    name='podman-svc',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
