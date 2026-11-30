# -*- mode: python ; coding: utf-8 -*-
# Gerar o executável:  pyinstaller BatteryHealthMonitor.spec --noconfirm
# (ou simplesmente correr build.bat)
import os
import sys

from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable,
    VarFileInfo, VarStruct, VSVersionInfo,
)

sys.path.insert(0, SPECPATH)
import app_info  # noqa: E402

# --- Informação de versão (Propriedades > Detalhes do .exe) ---------------
_v = tuple(int(p) for p in app_info.VERSAO.split(".")) + (0,)
_v = _v[:4]
versao = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_v, prodvers=_v),
    kids=[
        StringFileInfo([
            StringTable("081604B0", [  # 0816 = Português (Portugal), 04B0 = Unicode
                StringStruct("CompanyName", app_info.AUTOR),
                StringStruct("FileDescription", app_info.NOME),
                StringStruct("FileVersion", app_info.VERSAO),
                StringStruct("InternalName", app_info.NOME_EXE),
                StringStruct("LegalCopyright", f"© {app_info.AUTOR}"),
                StringStruct("OriginalFilename", f"{app_info.NOME_EXE}.exe"),
                StringStruct("ProductName", app_info.NOME),
                StringStruct("ProductVersion", app_info.VERSAO),
            ])
        ]),
        VarFileInfo([VarStruct("Translation", [0x0816, 1200])]),
    ],
)

# --- Ficheiros a incluir -------------------------------------------------
datas = [(os.path.join(SPECPATH, "assets"), "assets")]
binaries = []
hiddenimports = []
tmp_ret = collect_all("customtkinter")
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ["main.py"],
    pathex=[SPECPATH],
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
    name=app_info.NOME_EXE,
    icon=os.path.join(SPECPATH, "assets", "icon.ico"),
    version=versao,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # o UPX aumenta os falsos positivos dos antivírus
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,      # sem janela preta da consola
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
