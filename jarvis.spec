# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH)
datas = [(str(root / "app" / "ui" / "*.qml"), "app/ui"),
         (str(root / "app" / "assets"), "app/assets")]
for package in ("faster_whisper", "openwakeword"):
    datas += collect_data_files(package)
datas += copy_metadata("keyring")

hidden = ["PySide6.QtQuick", "PySide6.QtQuickControls2", "PySide6.QtSvg",
          "apscheduler.triggers.interval", "apscheduler.executors.pool",
          "apscheduler.jobstores.memory", "openwakeword.model"]
if sys.platform == "win32":
    hidden += ["keyring.backends.Windows", "win32timezone", "pywinauto.controls.uia_controls"]

a = Analysis(
    [str(root / "main.py")], pathex=[str(root)], binaries=[], datas=datas,
    hiddenimports=hidden, excludes=["tkinter", "matplotlib", "IPython", "pytest", "PyQt5", "PyQt6"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Jarvis", debug=False,
          strip=False, upx=False, console=sys.platform != "win32")
app = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Jarvis")
