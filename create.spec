# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['create.py'],
    pathex=[],
    binaries=[],
    datas=[('remind.wav', '.'), ('gcp-key.json', '.'), ('config.json', '.')],
    hiddenimports=[
        "google.auth",
        "google.oauth2",
        "google.oauth2.service_account",
        "google.auth.transport",
        "google.auth.transport.requests",
        "cachetools",
        "rsa",
    ],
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
    [],
    exclude_binaries=True,
    name='create',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='create',
)
