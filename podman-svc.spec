# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_submodules


a = Analysis(
    ['podman-svc.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        # eventlet core
        'eventlet',
        'eventlet.hubs.epolls',
        'eventlet.hubs.kqueue',
        'eventlet.hubs.selects',
        'eventlet.hubs.pyevent',
        'eventlet.hubs.poll',
        'eventlet.hubs.kqueue',
        'eventlet.hubs',

        # eventlet green modules
        'eventlet.green.threading',
        'eventlet.green.select',
        'eventlet.green.socket',
        'eventlet.green.ssl',

        # dnspython needed for eventlet DNS resolution
    ] + collect_submodules('dns'),
    hookspath=['.'],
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
