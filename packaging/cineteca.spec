# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: cartella dist/Cineteca con Cineteca.exe (senza console).
# Eseguire dalla radice del repo: pyinstaller packaging/cineteca.spec --noconfirm

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "VERSION"), "."),
    (str(ROOT / "cineteca" / "web"), "cineteca/web"),
    (str(ROOT / "cineteca" / "migrations"), "cineteca/migrations"),
]
datas += collect_data_files("webview")

hiddenimports = []
hiddenimports += collect_submodules("uvicorn")
hiddenimports += ["pystray._win32", "cineteca._build_info"]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "pkg_resources", "setuptools"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Cineteca",
    console=False,
    icon=str(ROOT / "packaging" / "icon.ico"),
    version=None,
    upx=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="Cineteca",
    upx=False,
)
