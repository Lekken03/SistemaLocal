"""
Rutas de Gestión de Tasas de Cambio Multimoneda (COP Base, USD y VES manuales).
"""

from flask import Blueprint, render_template, request, redirect, url_for, jsonify, session, flash
from app.core.auth import login_required
import app.core.gold_database as database

rate_bp = Blueprint("rates", __name__)


@rate_bp.route("/tasas", methods=["GET", "POST"])
@login_required
def tasas():
    """Panel diario de tasas de cambio (multimoneda manual)."""
    message = None
    if request.method == "POST":
        try:
            usd_rate = float(request.form.get("usd_rate", 3800.0))
            ves_rate = float(request.form.get("ves_rate", 105.55))
            bcv_rate = float(request.form.get("bcv_rate", 0.0) or 0.0)
            user_name = session.get("username", "admin")

            database.set_exchange_rates(usd_rate, ves_rate, bcv_rate, updated_by=user_name)
            message = "¡Tasas de cambio actualizadas correctamente para el día de hoy!"
            flash(message, "success")
        except Exception as e:
            message = f"Error al actualizar tasas: {str(e)}"
            flash(message, "error")

    current_rates = database.get_current_rates()
    return render_template("tasas.html", rates=current_rates, message=message)


@rate_bp.route("/admin/rates", methods=["POST"])
@login_required
def admin_update_rates():
    """Actualiza tasas de cambio desde el formulario del panel de administración."""
    try:
        usd_rate = float(request.form.get("usd_rate", 3800.0))
        ves_rate = float(request.form.get("ves_rate", 105.55))
        bcv_rate = float(request.form.get("bcv_rate", 0.0) or 0.0)
        user_name = session.get("username", "admin")

        database.set_exchange_rates(usd_rate, ves_rate, bcv_rate, updated_by=user_name)
        flash("Tasas de cambio actualizadas correctamente.", "success")
    except Exception as e:
        flash(f"Error al actualizar tasas: {str(e)}", "error")

    ref = request.referrer or ""
    if "admin" in ref:
        return redirect(url_for("admin.admin_panel", _anchor="tasas"))
    return redirect(url_for("rates.tasas"))


@rate_bp.route("/api/rates", methods=["GET"])
def api_rates():
    """Retorna las tasas de cambio vigentes en formato JSON."""
    return jsonify(database.get_current_rates())
