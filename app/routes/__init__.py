"""
Registro y exportación unificada de Blueprints del sistema.
"""

from app.routes.main_routes import main_bp
from app.routes.auth_routes import auth_bp
from app.routes.rate_routes import rate_bp
from app.routes.pos_routes import pos_bp
from app.routes.admin_routes import admin_bp
from app.routes.license_routes import license_bp
from app.routes.backup_routes import backup_bp
from app.routes.api_routes import api_bp

__all__ = [
    "main_bp",
    "auth_bp",
    "rate_bp",
    "pos_bp",
    "admin_bp",
    "license_bp",
    "backup_bp",
    "api_bp"
]
