# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: cartella dist/Cineteca con Cineteca.exe (senza console).
# Eseguire dalla radice del repo: pyinstaller packaging/cineteca.spec --noconfirm

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "VERSION"), "."),
    (str(ROOT / "cineteca" / "web"), "cineteca/web"),
    (str(ROOT / "cineteca" / "migrations"), "cineteca/migrations"),
]
datas += collect_data_files("webview")
# guessit e babelfish leggono file di dati e metadati del pacchetto
datas += collect_data_files("guessit") + collect_data_files("babelfish")
datas += copy_metadata("guessit") + copy_metadata("babelfish") + copy_metadata("rebulk")
datas += collect_data_files("certifi")  # elenco di certificati di riserva per GitHub
binaries = collect_dynamic_libs("pymediainfo")  # MediaInfo.dll su Windows

hiddenimports = []
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("guessit") + collect_submodules("babelfish") + collect_submodules("rebulk")
hiddenimports += collect_submodules("truststore") + collect_submodules("mutagen")
hiddenimports += ["pystray._win32", "cineteca._build_info"]

a = Analysis(
    [str(ROOT / "packaging" / "entry.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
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
