"""
Configuración del Sistema ERP & Punto de Venta Local.
"""

import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # Directorio persistente donde vive el .exe real (NUNCA en _MEIPASS)
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
    # Directorio de recursos empaquetados por PyInstaller (read-only)
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", DATA_DIR)).resolve()
else:
    DATA_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = DATA_DIR

BASE_DIR = DATA_DIR

class Config:
    """Configuración base para entorno de escritorio on-premise."""
    SECRET_KEY = os.environ.get("SECRET_KEY", "nova-app-super-secret-key-2026")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "nova-app-super-secret-key-2026")
    
    # Base de datos SQLite local persistente (guardada en el directorio del ejecutable real)
    DB_PATH = DATA_DIR / "database.db"
    # Formato URI compatible con SQLAlchemy en Windows (forward slashes)
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{DB_PATH.as_posix()}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Habilitar SQLite Foreign Keys y WAL mode para rendimiento de escritorio
    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {
            "timeout": 15,
            "check_same_thread": False
        }
    }

    # Directorio de copias de seguridad persistente
    BACKUP_DIR = DATA_DIR / "backups"
    
    # Archivo de licencia de cliente persistente
    LICENSE_FILE = DATA_DIR / "license.key"

    # Rutas a plantillas y estáticos empaquetados
    TEMPLATE_FOLDER = str(BUNDLE_DIR / "app" / "templates")
    STATIC_FOLDER = str(BUNDLE_DIR / "app" / "static")

    # Clave de desarrollo o flags
    DEBUG = False
    TESTING = False


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_by_name = {
    "dev": DevelopmentConfig,
    "prod": ProductionConfig,
    "default": ProductionConfig
}
