# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/lekke/Documents/SistemaLocal/main.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/lekke/Documents/SistemaLocal/app/templates', 'app/templates'), ('C:/Users/lekke/Documents/SistemaLocal/app/static', 'app/static'), ('C:/Users/lekke/Documents/SistemaLocal/eula.txt', '.'), ('C:/Users/lekke/Documents/SistemaLocal/tools/public_key.pem', 'tools'), ('C:/Users/lekke/Documents/SistemaLocal/app_icon.ico', '.')],
    hiddenimports=['webview', 'webview.platforms.winforms', 'webview.platforms.edgechromium', 'clr', 'flask', 'flask_sqlalchemy', 'sqlalchemy', 'sqlalchemy.dialects.sqlite', 'sqlalchemy.sql.default_comparator', 'jinja2', 'werkzeug', 'werkzeug.serving', 'jwt', 'cryptography', 'reportlab', 'reportlab.lib.pagesizes', 'reportlab.lib.units', 'reportlab.platypus', 'reportlab.pdfgen.canvas', 'PIL', 'sqlite3', 'winreg'],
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
    name='NovaApp',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['C:/Users/lekke/Documents/SistemaLocal/app_icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='NovaApp',
)
