# PyInstaller spec: builds two single-file executables (no installation).
#
#   pyinstaller build_exe.spec
#
# Output in dist/ :
#   gpm.exe   - console CLI (status, sessions, report, monitor, init-config)
#   gpmd.exe  - background monitor without console window (runs `gpm monitor`)
#
# Windows-only targets; the spec also builds on Linux/macOS for smoke-testing
# (produces `gpm` / `gpmd` binaries there).

import sys
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = collect_submodules("gpm") + ["pynvml", "psutil"]

common = {
    "pathex": ["src"],
    "hiddenimports": hiddenimports,
    "excludes": ["tkinter", "unittest", "pydoc_data"],
    "noarchive": False,
}

cli_a = Analysis(["src/gpm/__main__.py"], **common)
cli_pyz = PYZ(cli_a.pure)
EXE(
    cli_pyz,
    cli_a.scripts,
    cli_a.binaries,
    cli_a.zipfiles,
    cli_a.datas,
    name="gpm",
    console=True,
    upx=False,
)

daemon_a = Analysis(["src/gpm/_daemon.py"], **common)
daemon_pyz = PYZ(daemon_a.pure)
EXE(
    daemon_pyz,
    daemon_a.scripts,
    daemon_a.binaries,
    daemon_a.zipfiles,
    daemon_a.datas,
    name="gpmd",
    console=False,
    upx=False,
)
