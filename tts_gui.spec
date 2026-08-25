# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe for a single self-contained Polyvox.exe.

Build with:   python -m PyInstaller --noconfirm tts_gui.spec
or just run:  build.bat
"""

from PyInstaller.utils.hooks import collect_all, collect_submodules

# The .ico is read at runtime too, for the title bar / taskbar icon.
datas = [("assets/icon.ico", "assets"),
         ("assets/logo48.png", "assets"),
         ("assets/widgets/*.png", "assets/widgets")]
binaries = []
hiddenimports = ["winsound"]  # imported in a try/except, so pin it explicitly

# edge-tts and its network stack reach for modules dynamically,
# imageio-ffmpeg carries the ~84 MB ffmpeg binary we splice audio with, and
# pyarabic ships the data files it spells numbers out from.
#
# mishkal and pyttsx3 are deliberately absent. mishkal would add ~100 MB for
# diacritization that is only sometimes correct; pyttsx3's offline voices are
# a poor substitute and a stock Windows install has no Arabic one anyway.
# Both are optional: pip install either and its control lights up on its own.
for package in ("edge_tts", "imageio_ffmpeg", "certifi", "pyarabic"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

# aiohttp resolves parts of itself at runtime; collect_all would also drag in
# its test helpers, so take the submodules only.
hiddenimports += collect_submodules("aiohttp")

# Nothing here is used at runtime — Pillow only draws the icon at build time.
excludes = [
    "PIL", "numpy", "matplotlib", "scipy", "pandas",
    "pytest", "setuptools", "pip", "test", "unittest",
]

a = Analysis(
    ["tts_gui.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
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
    name="Polyvox",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    # UPX is left off on purpose: it mangles some ffmpeg builds and makes
    # antivirus heuristics far twitchier about the result.
    upx=False,
    runtime_tmpdir=None,
    console=False,          # GUI app: no console window behind it
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/icon.ico",
    version="assets/version_info.txt",
)
