"""
Rutas de Licencia y Bloqueo por Hardware Binding.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from app.core.license_manager import (
    get_hardware_id,
    verify_license,
    save_license_token,
    clear_license_cache
)

license_bp = Blueprint("license", __name__)


@license_bp.route("/bloqueado", methods=["GET"])
def blocked():
    """Pantalla de bloqueo y activación que se muestra cuando no hay licencia válida."""
    # Forzamos refresco para mostrar el estado más reciente
    val_result = verify_license(force_refresh=True)
    hwid = get_hardware_id()

    return render_template(
        "activacion.html",
        result=val_result,
        hwid=hwid
    )


@license_bp.route("/activacion", methods=["GET"])
def activation():
    """Ruta directa de activación comercial de Nova App."""
    return blocked()


@license_bp.route("/api/license/apply", methods=["POST"])
def apply_license_api():
    """Endpoint API para aplicar y guardar un token de licencia en el sistema local."""
    data = request.get_json(silent=True) or {}
    token_str = data.get("token", "").strip() or request.form.get("license_token", "").strip()

    if not token_str:
        return jsonify({
            "success": False,
            "message": "No se recibió el token de licencia requerido."
        }), 400

    val_result = save_license_token(token_str)

    if val_result.is_valid:
        return jsonify({
            "success": True,
            "message": f"¡Sistema activado con éxito para {val_result.client_name}! Plan: {val_result.plan}.",
            "client_name": val_result.client_name,
            "plan": val_result.plan,
            "redirect": url_for("auth.login")
        })
    else:
        return jsonify({
            "success": False,
            "message": val_result.message or "El token de licencia no es válido para este equipo."
        }), 400


@license_bp.route("/activar", methods=["POST"])
def activate():
    """Procesa el ingreso de una clave de licencia (texto, JSON o archivo)."""
    # Si viene en formato JSON
    if request.is_json:
        data = request.get_json(silent=True) or {}
        token_str = data.get("token", "").strip() or data.get("license_token", "").strip()
        if not token_str:
            return jsonify({"success": False, "message": "Debe proporcionar un token de licencia."}), 400
        val_result = save_license_token(token_str)
        if val_result.is_valid:
            return jsonify({
                "success": True,
                "message": f"¡Sistema activado para {val_result.client_name}!",
                "redirect": url_for("auth.login")
            })
        return jsonify({"success": False, "message": val_result.message}), 400

    token_str = ""

    # Opción 1: Archivo subido
    if "license_file" in request.files:
        file = request.files["license_file"]
        if file and file.filename != "":
            token_str = file.read().decode("utf-8", errors="ignore").strip()

    # Opción 2: Pegado en campo de texto
    if not token_str and "license_token" in request.form:
        token_str = request.form.get("license_token", "").strip()

    # Opción 3: Código de activación directo
    if not token_str and "activation_code" in request.form:
        token_str = request.form.get("activation_code", "").strip()

    if not token_str:
        flash("Debe proporcionar un token o código de activación.", "error")
        return redirect(url_for("license.blocked"))

    val_result = save_license_token(token_str)

    if val_result.is_valid:
        flash(f"¡Sistema activado con éxito para {val_result.client_name}! Plan: {val_result.plan}.", "success")
        return redirect(url_for("auth.login"))
    else:
        flash(f"Error al activar: {val_result.message}", "error")
        return redirect(url_for("license.blocked"))


@license_bp.route("/api/license/status", methods=["GET"])
def license_status_api():
    """Endpoint JSON para consultar el estado actual de la licencia."""
    val = verify_license()
    return jsonify({
        "is_valid": val.is_valid,
        "status": val.status,
        "message": val.message,
        "hwid_current": val.hwid_current,
        "hwid_licensed": val.hwid_licensed,
        "client_name": val.client_name,
        "plan": val.plan,
        "days_remaining": val.days_remaining
    })
