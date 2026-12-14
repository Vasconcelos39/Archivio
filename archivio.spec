# Pasta portátil: py -m PyInstaller archivio.spec  ->  dist/Archivio/Archivio(.exe)
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("archivio/locales", "archivio/locales"), ("archivio/assets", "archivio/assets")]
datas += collect_data_files("customtkinter")

a = Analysis(
    ["Archivio.pyw"],
    datas=datas,
    hiddenimports=collect_submodules("cryptg") + ["archivio.gui.tutorial", "archivio.gui.trabalhador"],
    excludes=["pytest", "playwright", "_pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="Archivio",
    console=False,
    icon="archivio/assets/icone.ico" if sys.platform == "win32" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Archivio")
