"""
Rutas de Autenticación y Control de Acceso (Gold Master).
"""

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
import app.core.gold_database as database

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Pantalla de inicio de sesión con roles admin y cajero."""
    # Si ya está autenticado en petición GET, redirigir
    if request.method == "GET" and session.get("user_id"):
        if session.get("user_role") == "admin":
            return redirect(url_for("admin.admin_panel"))
        return redirect(url_for("pos.caja"))

    error = None
    next_url = request.form.get("next") or request.args.get("next")

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        user = database.get_user_by_username(username)
        if user and check_password_hash(user["password_hash"], password):
            if not user.get("is_active", 1):
                error = "Este usuario se encuentra inactivo. Consulte al administrador."
                return render_template("login.html", error=error, next_url=next_url)

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]

            if next_url and next_url.startswith("/"):
                return redirect(next_url)

            if user["role"] == "admin":
                return redirect(url_for("admin.admin_panel"))
            else:
                return redirect(url_for("pos.caja"))
        else:
            error = "Usuario o contraseña incorrectos."

    return render_template("login.html", error=error, next_url=next_url)


@auth_bp.route("/logout")
def logout():
    """Cierra la sesión activa del usuario."""
    session.clear()
    flash("Sesión cerrada exitosamente.", "info")
    return redirect(url_for("auth.login"))
