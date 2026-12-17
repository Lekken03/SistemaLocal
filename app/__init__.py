"""
Fábrica de la Aplicación Flask (Application Factory).
Configura extensiones, SQLite en modo WAL, Jinja filters multimoneda,
interceptor de licencias criptográficas y blueprints del ERP/POS Gold Master.
"""

import os
import sys
import sqlite3
from pathlib import Path
from flask import Flask, request, redirect, url_for, g, jsonify, session
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import config_by_name
from app.extensions import db, migrate
from app.core.license_manager import verify_license, get_hardware_id
from app.core.jinja_filters import register_jinja_filters
import app.core.gold_database as gold_db
import app.models  # Asegura registro de modelos para SQLAlchemy y Alembic
from app.routes import main_bp, auth_bp, rate_bp, pos_bp, admin_bp, license_bp, backup_bp, api_bp


def configure_sqlite_pragmas():
    """Habilita claves foráneas y modo WAL (Write-Ahead Logging) en SQLite."""
    @event.listens_for(Engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        if isinstance(dbapi_connection, sqlite3.Connection):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.close()


def create_app(config_name="default"):
    """Crea y configura la instancia de la aplicación Flask."""
    if getattr(sys, "frozen", False):
        bundle_dir = Path(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))).resolve()
        template_folder = str(bundle_dir / "app" / "templates")
        static_folder = str(bundle_dir / "app" / "static")
        app = Flask(__name__, template_folder=template_folder, static_folder=static_folder)
    else:
        app = Flask(__name__)

    app.config.from_object(config_by_name.get(config_name, config_by_name["default"]))

    # Carpetas requeridas
    try:
        Path(app.config["BACKUP_DIR"]).mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    try:
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            uploads_dir = Path(sys._MEIPASS) / "app" / "static" / "uploads"
        else:
            uploads_dir = Path(__file__).resolve().parent / "static" / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass

    # Configurar extensiones y filtros Jinja
    configure_sqlite_pragmas()
    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    register_jinja_filters(app)

    # Registrar Blueprints
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(rate_bp)
    app.register_blueprint(pos_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(license_bp)
    app.register_blueprint(backup_bp)
    app.register_blueprint(api_bp)

    # Interceptor de seguridad: Control de Licencias (Hardware Binding)
    @app.before_request
    def enforce_license_check():
        endpoint = request.endpoint or ""

        # Rutas exentas de validación de licencia
        exempt_endpoints = {
            "static",
            "license.blocked",
            "license.activate",
            "license.apply_license_api",
            "license.license_status_api"
        }

        if (
            endpoint in exempt_endpoints 
            or request.path.startswith("/static/") 
            or request.path.startswith("/api/license/")
            or request.path in ("/bloqueado", "/activacion", "/activar")
        ):
            return None

        # Validación criptográfica con caché
        lic_result = verify_license()
        g.license_result = lic_result

        if not lic_result.is_valid:
            if request.path.startswith("/api/"):
                return jsonify({
                    "success": False,
                    "error": "LICENSE_BLOCKED",
                    "message": lic_result.message,
                    "hwid": lic_result.hwid_current
                }), 403

            return redirect(url_for("license.blocked"))

    # Contexto global para plantillas Jinja2
    @app.context_processor
    def inject_global_data():
        lic_result = getattr(g, "license_result", None) or verify_license()

        try:
            rates = gold_db.get_current_rates()
        except Exception:
            rates = dict(gold_db.DEFAULT_RATES)

        try:
            settings = gold_db.get_settings()
        except Exception:
            settings = dict(gold_db.DEFAULT_SETTINGS)

        final_rates = dict(gold_db.DEFAULT_RATES)
        if rates and isinstance(rates, dict):
            final_rates.update(rates)
        final_rates["usd_rate"] = float(final_rates.get("usd_rate") or 3800.0)
        final_rates["ves_rate"] = float(final_rates.get("ves_rate") or 105.55)
        final_rates["bcv_rate"] = float(final_rates.get("bcv_rate") or 0.0)

        final_settings = dict(gold_db.DEFAULT_SETTINGS)
        if settings and isinstance(settings, dict):
            final_settings.update(settings)

        return {
            "license_info": lic_result,
            "hwid_system": get_hardware_id(),
            "rates": final_rates,
            "settings": final_settings,
            "config": final_settings,
            "app_version": "1.0.0 (On-Premise)"
        }

    return app


def seed_database_if_empty(app: Flask):
    """Inicializa la base de datos con tablas Gold Master, usuarios admin/cajero y catálogo."""
    with app.app_context():
        from werkzeug.security import generate_password_hash

        # 1. Asegurar que las tablas existan (directo en SQLite sin depender de migraciones en disco)
        try:
            db.create_all()
        except Exception as e:
            print(f"[!] db.create_all warning: {e}")

        gold_db.init_db()
        gold_db.ensure_provider_tables_exist()

        # 2. Inicializar usuarios con roles ('admin' y 'cajero')
        admin_user = gold_db.get_user_by_username("admin")
        if not admin_user:
            gold_db.create_user("admin", "admin123", "Administrador del Sistema", role="admin")

        cajero_user = gold_db.get_user_by_username("cajero")
        if not cajero_user:
            gold_db.create_user("cajero", "caja123", "Cajero de Mostrador", role="cajero")

        # 3. Inicializar tasas por defecto si no existen
        try:
            rates = gold_db.get_current_rates()
            if not rates or not rates.get("usd_rate"):
                gold_db.set_exchange_rates(3800.0, 105.55, 36.50, updated_by="sistema")
        except Exception:
            pass

        # 4. Asegurar productos iniciales de muestra si el catálogo está vacío
        try:
            prods = gold_db.get_products(status="all")
            if not prods:
                sample_products = [
                    {
                        "name": "Arroz Selección 1kg",
                        "category": "Tecnología",
                        "price": 8500.0,
                        "cost_price": 6000.0,
                        "stock": 45,
                        "codigo_barras": "75010001",
                        "description": "Arroz de primera calidad",
                        "activo": True
                    },
                    {
                        "name": "Aceite Vegetal 900ml",
                        "category": "Hogar y Cocina",
                        "price": 13500.0,
                        "cost_price": 10200.0,
                        "stock": 30,
                        "codigo_barras": "75010002",
                        "description": "Aceite 100% puro de girasol",
                        "activo": True
                    },
                    {
                        "name": "Refresco Cola 2L",
                        "category": "Ofertas Flash",
                        "price": 10500.0,
                        "cost_price": 7800.0,
                        "stock": 25,
                        "codigo_barras": "75010003",
                        "description": "Bebida gaseosa familiar",
                        "activo": True
                    },
                    {
                        "name": "Harina de Maíz 1kg",
                        "category": "Hogar y Cocina",
                        "price": 6200.0,
                        "cost_price": 4500.0,
                        "stock": 50,
                        "codigo_barras": "75010004",
                        "description": "Harina precocida para arepas",
                        "activo": True
                    },
                    {
                        "name": "Queso Criollo 500g",
                        "category": "Hogar y Cocina",
                        "price": 17000.0,
                        "cost_price": 12500.0,
                        "stock": 4,  # Bajo stock
                        "codigo_barras": "75010005",
                        "description": "Queso blanco pasteurizado",
                        "activo": True
                    }
                ]
                for sp in sample_products:
                    gold_db.create_product(sp)
        except Exception as e:
            print(f"[Seed Warning] {e}")
