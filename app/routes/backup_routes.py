"""
Rutas de Administración de Copias de Seguridad y Restauración SQLite.
"""

import os
import datetime
from pathlib import Path
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, jsonify, current_app
from app.extensions import db
from app.core.backup_manager import (
    create_sqlite_backup,
    list_backups,
    restore_sqlite_backup,
    verify_database_integrity,
    format_bytes,
    open_backup_in_explorer,
    clean_temp_backups
)

backup_bp = Blueprint("backup", __name__, url_prefix="/admin")


@backup_bp.route("/backup", methods=["GET"])
def backup_index():
    """Panel de control de copias de seguridad de la base de datos local."""
    db_path = current_app.config["DB_PATH"]
    backup_dir = current_app.config["BACKUP_DIR"]

    # Estado de la base de datos actual
    db_exists = db_path.exists()
    db_size_formatted = "0 B"
    db_integrity = "Desconocido"

    if db_exists:
        stat = db_path.stat()
        db_size_formatted = format_bytes(stat.st_size)
        is_valid, msg = verify_database_integrity(str(db_path))
        db_integrity = "Correcta (OK)" if is_valid else f"Error: {msg}"

    # Limpieza preventiva de temporales y listado de backups existentes
    clean_temp_backups(backup_dir)
    backups = list_backups(backup_dir)

    return render_template(
        "admin/backup.html",
        db_exists=db_exists,
        db_path=str(db_path),
        db_size=db_size_formatted,
        db_integrity=db_integrity,
        backups=backups
    )


@backup_bp.route("/backup/create", methods=["POST"])
def create_backup():
    """Genera una nueva copia de seguridad en caliente de la base de datos."""
    db_path = current_app.config["DB_PATH"]
    backup_dir = current_app.config["BACKUP_DIR"]

    try:
        result = create_sqlite_backup(str(db_path), backup_dir=backup_dir)
        flash(f"Copia de seguridad '{result['filename']}' ({result['size_formatted']}) generada con éxito.", "success")
    except Exception as e:
        flash(f"Error al generar la copia de seguridad: {str(e)}", "error")

    return redirect(url_for("backup.backup_index"))


@backup_bp.route("/backup/download-current", methods=["GET"])
def download_current():
    """Descarga directamente la base de datos actual con timestamp en el nombre."""
    db_path = current_app.config["DB_PATH"]
    backup_dir = current_app.config["BACKUP_DIR"]

    if not db_path.exists():
        flash("La base de datos aún no ha sido creada.", "error")
        return redirect(url_for("backup.backup_index"))

    # Creamos un snapshot atómico temporal para descargar de forma 100% segura
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    download_name = f"database_backup_{timestamp}.db"

    try:
        snapshot = create_sqlite_backup(str(db_path), backup_dir=backup_dir, custom_filename=f"temp_{download_name}")
        return send_file(
            snapshot["filepath"],
            as_attachment=True,
            download_name=download_name,
            mimetype="application/x-sqlite3"
        )
    except Exception as e:
        flash(f"Error al preparar la descarga: {str(e)}", "error")
        return redirect(url_for("backup.backup_index"))


@backup_bp.route("/backup/download/<filename>", methods=["GET"])
def download_backup_file(filename):
    """Descarga un archivo específico de backup ya guardado."""
    backup_dir = current_app.config["BACKUP_DIR"]
    target_file = backup_dir / filename

    if not target_file.exists() or not target_file.is_file():
        flash("El archivo de respaldo solicitado no existe.", "error")
        return redirect(url_for("backup.backup_index"))

    return send_file(
        str(target_file),
        as_attachment=True,
        download_name=filename,
        mimetype="application/x-sqlite3"
    )


@backup_bp.route("/backup/open-location/<filename>", methods=["GET", "POST"])
def open_backup_location(filename):
    """Abre el explorador de archivos nativo del SO resaltando el archivo de backup especificado."""
    backup_dir = current_app.config["BACKUP_DIR"]
    target_file = (backup_dir / filename).resolve()

    if not target_file.exists():
        if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
            return jsonify({"success": False, "error": f"El archivo '{filename}' no existe en el disco."}), 404
        flash("El archivo de respaldo solicitado no existe.", "error")
        return redirect(url_for("backup.backup_index"))

    opened = open_backup_in_explorer(str(target_file))

    if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
        if opened:
            return jsonify({
                "success": True,
                "message": f"Ubicación de '{filename}' abierta en el Explorador de Archivos.",
                "filepath": str(target_file)
            })
        return jsonify({"success": False, "error": "No se pudo abrir el Explorador de Archivos en el sistema."}), 500

    if opened:
        flash(f"Ubicación de '{filename}' abierta en el Explorador de Archivos.", "info")
    else:
        flash(f"No se pudo abrir el explorador para '{filename}'.", "error")

    return redirect(url_for("backup.backup_index"))


@backup_bp.route("/backup/open-folder", methods=["GET", "POST"])
def open_backup_folder():
    """Abre la carpeta local de copias de seguridad en el explorador de archivos nativo."""
    backup_dir = current_app.config["BACKUP_DIR"]
    opened = open_backup_in_explorer(str(backup_dir))

    if request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.is_json:
        if opened:
            return jsonify({
                "success": True,
                "message": "Carpeta de copias de seguridad abierta en el Explorador de Archivos.",
                "folder": str(backup_dir)
            })
        return jsonify({"success": False, "error": "No se pudo abrir la carpeta de copias de seguridad."}), 500

    if opened:
        flash("Carpeta de copias de seguridad abierta en el Explorador de Archivos.", "info")
    else:
        flash("No se pudo abrir la carpeta de copias de seguridad.", "error")

    return redirect(url_for("backup.backup_index"))


@backup_bp.route("/restore", methods=["POST"])
def restore():
    """Restaura la base de datos a partir de un archivo subido o seleccionado."""
    db_path = current_app.config["DB_PATH"]
    backup_dir = current_app.config["BACKUP_DIR"]
    restore_file_path = None

    # Opción 1: Archivo subido por formulario
    if "backup_file" in request.files and request.files["backup_file"].filename != "":
        uploaded_file = request.files["backup_file"]
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_restore_path = backup_dir / f"uploaded_restore_{ts}.db"
        uploaded_file.save(str(temp_restore_path))
        restore_file_path = temp_restore_path

    # Opción 2: Nombre de archivo seleccionado de la lista existente
    elif "selected_backup" in request.form and request.form.get("selected_backup"):
        selected = request.form.get("selected_backup")
        candidate = backup_dir / selected
        if candidate.exists():
            restore_file_path = candidate

    if not restore_file_path:
        flash("Debe seleccionar un archivo existente o subir un archivo .db válido.", "error")
        return redirect(url_for("backup.backup_index"))

    # Callback para cerrar conexiones activas de SQLAlchemy
    def dispose_engine():
        db.session.remove()
        db.engine.dispose()

    result = restore_sqlite_backup(
        backup_file_path=str(restore_file_path),
        db_target_path=str(db_path),
        engine_dispose_callback=dispose_engine
    )

    if result.get("success"):
        flash("¡Base de datos restaurada correctamente! Se creó una copia de seguridad preventiva antes de aplicar los cambios.", "success")
    else:
        flash(f"Error al restaurar: {result.get('message')}", "error")

    return redirect(url_for("backup.backup_index"))
