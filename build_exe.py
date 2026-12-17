"""
Script de Compilación Automatizada para Nova App (PyInstaller).
Genera una distribución onedir en dist/NovaApp lista para empaquetar con Inno Setup.
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

def run_build():
    print("=" * 60)
    print("  INICIANDO COMPILACIÓN DE NOVA APP (PYINSTALLER)")
    print("=" * 60)

    # 1. Verificar dependencias
    icon_path = BASE_DIR / "app_icon.ico"
    if not icon_path.exists():
        print(f"[!] Advertencia: No se encontró el ícono en {icon_path}")

    # Separador de datas según SO
    sep = os.pathsep

    datas = [
        f"{BASE_DIR / 'app' / 'templates'}{sep}app/templates",
        f"{BASE_DIR / 'app' / 'static'}{sep}app/static",
        f"{BASE_DIR / 'eula.txt'}{sep}.",
    ]

    tools_pem = BASE_DIR / "tools" / "public_key.pem"
    if tools_pem.exists():
        datas.append(f"{tools_pem}{sep}tools")

    if icon_path.exists():
        datas.append(f"{icon_path}{sep}.")

    # Hidden imports necesarios para Flask, PyWebView, SQLAlchemy, PyJWT, ReportLab
    hidden_imports = [
        "webview",
        "webview.platforms.winforms",
        "webview.platforms.edgechromium",
        "clr",
        "flask",
        "flask_sqlalchemy",
        "sqlalchemy",
        "sqlalchemy.dialects.sqlite",
        "sqlalchemy.sql.default_comparator",
        "jinja2",
        "werkzeug",
        "werkzeug.serving",
        "jwt",
        "cryptography",
        "reportlab",
        "reportlab.lib.pagesizes",
        "reportlab.lib.units",
        "reportlab.platypus",
        "reportlab.pdfgen.canvas",
        "PIL",
        "sqlite3",
        "winreg",
    ]

    pyinstaller_cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name=NovaApp",
        "--onedir",
        "--windowed",
        "--noconsole",
        f"--icon={str(icon_path)}",
        "--clean",
        "--noconfirm",
    ]

    for data in datas:
        pyinstaller_cmd.extend(["--add-data", data])

    for hi in hidden_imports:
        pyinstaller_cmd.extend(["--hidden-import", hi])

    pyinstaller_cmd.append(str(BASE_DIR / "main.py"))

    print(f"[*] Directorio base: {BASE_DIR}")
    print(f"[*] Comando PyInstaller a ejecutar:")
    print("    " + " ".join(pyinstaller_cmd[:6]) + " ... [datas & hidden imports] ...")
    print("-" * 60)

    # Ejecutar PyInstaller
    result = subprocess.run(pyinstaller_cmd, cwd=str(BASE_DIR))

    if result.returncode != 0:
        print("[X] Error: La compilación de PyInstaller falló.")
        sys.exit(result.returncode)

    dist_folder = BASE_DIR / "dist" / "NovaApp"
    exe_file = dist_folder / "NovaApp.exe"

    # Limpiar posibles residuos de ejecución local antes de empaquetar
    for runtime_name in ("config.json", "license.key", "database.db", "database.db-shm", "database.db-wal", "database.db-journal"):
        p = dist_folder / runtime_name
        if p.exists():
            p.unlink()
    for runtime_dir in ("backups", "tickets"):
        d = dist_folder / runtime_dir
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)

    if exe_file.exists():
        print("=" * 60)
        print("  [OK] COMPILACIÓN COMPLETADA EXITOSAMENTE")
        print(f"  Ejecutable generado: {exe_file}")
        print(f"  Carpeta de distribución limpia: {dist_folder}")
        print("=" * 60)
    else:
        print("[!] No se encontró el ejecutable en dist/NovaApp/NovaApp.exe")
        sys.exit(1)

if __name__ == "__main__":
    run_build()
