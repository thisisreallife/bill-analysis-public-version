# PyInstaller spec for 账单分析 GUI (BillAnalysis.exe)
# 在仓库根目录执行: pyinstaller stage3_architect/BillAnalysis.spec
# 输出: dist/BillAnalysis.exe

import os

# 约定：在仓库根目录执行 pyinstaller，故 cwd 为仓库根
ROOT = os.getcwd()

# stage2_builder 整目录打入包，供 run_analysis 导入
stage2_src = os.path.join(ROOT, 'stage2_builder')
stage2_dest = 'stage2_builder'

# PyQt6 仅打包 GUI 必需的 plugins：platforms（必选）+ styles（可选），减小体积
datas = [(stage2_src, stage2_dest)]
try:
    import PyQt6
    _pyqt6_root = os.path.dirname(PyQt6.__file__)
    _platforms = os.path.join(_pyqt6_root, 'Qt6', 'plugins', 'platforms')
    _styles = os.path.join(_pyqt6_root, 'Qt6', 'plugins', 'styles')
    if os.path.isdir(_platforms):
        datas.append((_platforms, 'PyQt6/Qt6/plugins/platforms'))
    if os.path.isdir(_styles):
        datas.append((_styles, 'PyQt6/Qt6/plugins/styles'))
except Exception:
    pass

a = Analysis(
    [os.path.join(ROOT, 'stage3_architect', 'gui_main.py')],
    pathex=[ROOT, stage2_src],
    binaries=[],
    datas=datas,
    hiddenimports=[
        'run_analysis',
        'src.utils',
        'src.data_loader',
        'src.data_cleaner',
        'src.analyzer',
        'yaml',
        'pandas',
        'numpy',
        'pyzipper',
        'password_cache',
        'zip_extractor',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'PySide6',
        'matplotlib', 'scipy', 'IPython', 'jupyter', 'jedi', 'parso',
        'PIL', 'tkinter',
        'plotly', 'dash', 'seaborn',  # exe 未用 report_generator/visualizer
    ],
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
    name='BillAnalysis',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # GUI 不显示控制台
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
