"""
Decoradores y Utilidades de Autenticación y Control de Roles.
Roles soportados: 'admin' y 'cajero' (worker).
"""

from functools import wraps
from flask import session, redirect, url_for, request, flash


def login_required(f):
    """Protege rutas para que solo usuarios autenticados puedan acceder."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("auth.login", next=request.path))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Protege rutas exclusivas para el rol 'admin'."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("auth.login", next=request.path))
        if session.get("user_role") != "admin":
            flash("Acceso exclusivo para administradores. Redirigido al Punto de Venta (Caja).", "warning")
            return redirect(url_for("pos.caja"))
        return f(*args, **kwargs)
    return decorated_function
