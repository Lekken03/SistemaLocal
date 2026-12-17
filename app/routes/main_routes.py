"""
Ruta raíz: Redirección inteligente al Panel Admin o al Punto de Venta según el rol.
(El Catálogo Público web ha sido removido según especificación).
"""

from flask import Blueprint, redirect, url_for, session

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Redirige según el estado de sesión y rol del usuario."""
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))

    if session.get("user_role") == "admin":
        return redirect(url_for("admin.admin_panel"))
    else:
        return redirect(url_for("pos.caja"))
