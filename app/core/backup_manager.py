"""
Módulo de Gestión de Copias de Seguridad y Restauración de SQLite
Garantiza backups atómicos usando la API nativa sqlite3.backup()
y restauración segura con verificación previa de integridad.
"""

import os
import sys
import shutil
import sqlite3
import datetime
import platform
import subprocess
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional, Dict, Any

if getattr(sys, "frozen", False):
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
else:
    DATA_DIR = Path(__file__).resolve().parent.parent.parent

BASE_DIR = DATA_DIR
DEFAULT_BACKUP_DIR = DATA_DIR / "backups"


@dataclass
class BackupInfo:
    """Metadatos de un archivo de copia de seguridad."""
    filename: str
    filepath: str
    size_bytes: int
    size_formatted: str
    created_at: datetime.datetime
    created_at_formatted: str


def format_bytes(size: int) -> str:
    """Convierte bytes a formato legible (KB, MB)."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:3.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"


def ensure_backup_dir(backup_dir: Optional[Path] = None) -> Path:
    target_dir = backup_dir or DEFAULT_BACKUP_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir


def create_sqlite_backup(
    db_source_path: str,
    backup_dir: Optional[Path] = None,
    custom_filename: Optional[str] = None
) -> Dict[str, Any]:
    """
    Realiza una copia de seguridad en caliente utilizando la API oficial de backup de SQLite.
    Esto previene corrupción incluso si hay lecturas o transacciones WAL en progreso.
    """
    src_path = Path(db_source_path).resolve()
    if not src_path.exists():
        raise FileNotFoundError(f"La base de datos original no existe en: {src_path}")

    target_dir = ensure_backup_dir(backup_dir)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    if custom_filename:
        filename = custom_filename if custom_filename.endswith(".db") else f"{custom_filename}.db"
    else:
        filename = f"backup_{timestamp}.db"

    dest_path = target_dir / filename

    # Ejecución de sqlite3.backup() nativo
    src_conn = sqlite3.connect(str(src_path))
    dst_conn = sqlite3.connect(str(dest_path))

    try:
        with dst_conn:
            src_conn.backup(dst_conn, pages=100)
    finally:
        dst_conn.close()
        src_conn.close()

    # Verificar que el backup se haya creado correctamente y su integridad
    is_valid, check_msg = verify_database_integrity(str(dest_path))
    if not is_valid:
        if dest_path.exists():
            dest_path.unlink()
        raise RuntimeError(f"El backup generado falló el control de integridad: {check_msg}")

    size_bytes = dest_path.stat().st_size

    return {
        "success": True,
        "filename": filename,
        "filepath": str(dest_path),
        "size_bytes": size_bytes,
        "size_formatted": format_bytes(size_bytes),
        "timestamp": timestamp,
        "created_at": datetime.datetime.now()
    }


def verify_database_integrity(db_path: str) -> tuple[bool, str]:
    """
    Ejecuta 'PRAGMA integrity_check' en la base de datos para asegurar
    que no haya corrupción de páginas o índices.
    """
    path = Path(db_path).resolve()
    if not path.exists():
        return False, "El archivo de base de datos no existe."

    try:
        conn = sqlite3.connect(str(path))
        cursor = conn.cursor()
        cursor.execute("PRAGMA integrity_check;")
        result = cursor.fetchone()
        conn.close()

        if result and result[0] == "ok":
            return True, "Integridad verificada (ok)."
        else:
            return False, f"Fallo de integridad: {result}"
    except Exception as e:
        return False, f"Error al verificar base de datos: {str(e)}"


def list_backups(backup_dir: Optional[Path] = None) -> List[BackupInfo]:
    """
    Devuelve la lista de copias de seguridad ordenadas de más reciente a más antigua.
    Excluye estrictamente archivos temporales que comiencen con el prefijo 'temp_'.
    """
    target_dir = ensure_backup_dir(backup_dir)
    backups = []

    for file_path in target_dir.glob("*.db"):
        # Excluir cualquier archivo temporal que comience con 'temp_'
        if file_path.name.lower().startswith("temp_"):
            continue

        stat = file_path.stat()
        created_dt = datetime.datetime.fromtimestamp(stat.st_mtime)
        backups.append(
            BackupInfo(
                filename=file_path.name,
                filepath=str(file_path),
                size_bytes=stat.st_size,
                size_formatted=format_bytes(stat.st_size),
                created_at=created_dt,
                created_at_formatted=created_dt.strftime("%d/%m/%Y %H:%M:%S")
            )
        )

    # Ordenar por fecha descendente (más recientes primero)
    backups.sort(key=lambda b: b.created_at, reverse=True)
    return backups


def clean_temp_backups(backup_dir: Optional[Path] = None) -> int:
    """Elimina archivos temporales residuales que comiencen con 'temp_' en la carpeta de backups."""
    target_dir = ensure_backup_dir(backup_dir)
    removed_count = 0
    for file_path in target_dir.glob("*.db"):
        if file_path.name.lower().startswith("temp_"):
            try:
                file_path.unlink()
                removed_count += 1
            except Exception as e:
                print(f"[Cleanup Warning] No se pudo eliminar temporal {file_path}: {e}")
    return removed_count


def open_backup_in_explorer(file_or_dir_path: str) -> bool:
    """
    Abre el explorador de archivos nativo del sistema operativo.
    En Windows, selecciona el archivo específico si existe o abre la carpeta contenedora.
    """
    try:
        p = Path(file_or_dir_path).resolve()
        sys_name = platform.system()
        if sys_name == "Windows":
            if p.exists() and p.is_file():
                # explorer /select,"C:\path\to\file.db"
                subprocess.Popen(f'explorer /select,"{p}"')
            elif p.exists() and p.is_dir():
                os.startfile(str(p))
            elif p.parent.exists():
                os.startfile(str(p.parent))
            else:
                return False
            return True
        elif sys_name == "Darwin":
            if p.exists() and p.is_file():
                subprocess.Popen(["open", "-R", str(p)])
            else:
                folder = p if p.is_dir() else p.parent
                subprocess.Popen(["open", str(folder)])
            return True
        else:
            folder = p if p.is_dir() else p.parent
            subprocess.Popen(["xdg-open", str(folder)])
            return True
    except Exception as e:
        print(f"[Backup Explorer Error] No se pudo abrir explorador: {e}")
        return False


def restore_sqlite_backup(
    backup_file_path: str,
    db_target_path: str,
    engine_dispose_callback: Optional[callable] = None
) -> Dict[str, Any]:
    """
    Restaura la base de datos a partir de una copia previa:
    1. Verifica integridad del archivo de backup.
    2. Realiza un respaldo de seguridad previo al restore de la DB actual.
    3. Cierra conexiones activas de SQLAlchemy (dispose).
    4. Aplica el restore mediante sqlite3.backup().
    """
    backup_src = Path(backup_file_path).resolve()
    target_db = Path(db_target_path).resolve()

    if not backup_src.exists():
        return {"success": False, "message": "El archivo de respaldo seleccionado no existe."}

    # 1. Chequeo de integridad del backup antes de tocar nada
    is_valid, msg = verify_database_integrity(str(backup_src))
    if not is_valid:
        return {"success": False, "message": f"El archivo de respaldo está corrupto: {msg}"}

    # 2. Respaldo preventivo de la DB actual (si existe)
    emergency_backup = None
    if target_db.exists():
        backup_dir = ensure_backup_dir()
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        emergency_path = backup_dir / f"pre_restore_safety_{ts}.db"
        shutil.copy2(target_db, emergency_path)
        emergency_backup = str(emergency_path)

    # 3. Cerrar conexiones activas de SQLAlchemy
    if engine_dispose_callback:
        try:
            engine_dispose_callback()
        except Exception:
            pass

    # 4. Restauración atómica mediante sqlite3.backup()
    try:
        src_conn = sqlite3.connect(str(backup_src))
        dst_conn = sqlite3.connect(str(target_db))
        with dst_conn:
            src_conn.backup(dst_conn, pages=100)
        dst_conn.close()
        src_conn.close()

        # Chequeo final de la DB restaurada
        is_restored_ok, final_msg = verify_database_integrity(str(target_db))
        if not is_restored_ok:
            # Revertir si algo falló
            if emergency_backup and Path(emergency_backup).exists():
                shutil.copy2(emergency_backup, target_db)
            return {"success": False, "message": f"Error tras restaurar: {final_msg}. Se revirtió el cambio."}

        return {
            "success": True,
            "message": "Base de datos restaurada con éxito.",
            "emergency_backup": emergency_backup
        }

    except Exception as e:
        if emergency_backup and Path(emergency_backup).exists():
            shutil.copy2(emergency_backup, target_db)
        return {"success": False, "message": f"Excepción durante la restauración: {str(e)}"}
