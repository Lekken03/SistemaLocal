"""
Rutas del Panel de Control de Administración Gold Master (ERP Completo).
Módulos:
- Catálogo e Inventario (Crear, Editar, Borrado Lógico 'activo', Restaurar).
- Proveedores (Gestión completa, Borrado Lógico).
- Compras / Ingreso de Mercancía (Factura de proveedor, Suma de Stock, Costo unitario, Foto de factura).
- Ventas y Auditoría (Historial, Detalle de Factura, Reimpresión).
- Cierre de Mes Contable (/admin/close-month).
- Reportes Contables (/admin/reports).
- Configuración General (/admin/settings).
"""

import os
import io
import base64
import json
import secrets
from datetime import datetime
from PIL import Image
from werkzeug.utils import secure_filename
from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash, session, current_app
from app.core.auth import admin_required
import app.core.gold_database as database

admin_bp = Blueprint("admin", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@admin_bp.route("/admin")
@admin_required
def admin_panel():
    """Panel de Control Integral (Productos, Ventas, Proveedores, Compras, Config)."""
    # 1. Categorías
    try:
        categories = database.get_categories() or []
    except Exception as e:
        categories = list(database.DEFAULT_CATEGORIES)

    # 2. Tasas del día
    try:
        rates = database.get_current_rates() or {}
    except Exception:
        rates = {}
    current_rates = dict(database.DEFAULT_RATES)
    if isinstance(rates, dict):
        current_rates.update(rates)
    current_rates["usd_rate"] = float(current_rates.get("usd_rate") or 3800.0)
    current_rates["ves_rate"] = float(current_rates.get("ves_rate") or 105.55)
    current_rates["bcv_rate"] = float(current_rates.get("bcv_rate") or 0.0)

    # 3. Productos (activos, inactivos y todos)
    try:
        active_products = database.get_products(status="active") or []
        inactive_products = database.get_products(status="inactive") or []
        all_products = database.get_products(status="all") or []
    except Exception:
        active_products = []
        inactive_products = []
        all_products = []

    for prod_list in [active_products, inactive_products, all_products]:
        if not isinstance(prod_list, list):
            continue
        for p in prod_list:
            if isinstance(p, dict):
                p["stock"] = int(p.get("stock") or 0)
                p["price"] = float(p.get("price") or 0.0)
                p["cost_price"] = float(p.get("cost_price") or 0.0)
                p["activo"] = bool(p.get("activo", True))
                p["codigo_barras"] = str(p.get("codigo_barras") or "")
                p["nro_parte"] = str(p.get("nro_parte") or "")
                if "multicurrency" not in p or not isinstance(p["multicurrency"], dict):
                    p["multicurrency"] = database.calculate_currencies(p["price"], current_rates)

    # 4. Ventas
    try:
        sales = database.get_sales(limit=50) or []
    except Exception:
        sales = []

    try:
        sales_summary = database.get_sales_summary() or {}
    except Exception:
        sales_summary = {}

    sales_summary = {
        "total_orders": int(sales_summary.get("total_orders") or 0),
        "sum_cop": float(sales_summary.get("sum_cop") or 0.0),
        "sum_usd": float(sales_summary.get("sum_usd") or 0.0),
        "sum_ves": float(sales_summary.get("sum_ves") or 0.0)
    }

    # 5. Proveedores y Compras
    try:
        database.check_auto_monthly_close()
    except Exception:
        pass

    try:
        all_providers = database.get_providers(active_only=False) or []
    except Exception:
        all_providers = []

    active_providers = [p for p in all_providers if p.get("activo", True)]
    inactive_providers = [p for p in all_providers if not p.get("activo", True)]
    providers = all_providers

    try:
        supplies = database.get_supplies(limit=50) or []
    except Exception:
        supplies = []

    total_investment = sum(float(s.get("total_cost") or 0.0) for s in supplies)

    # 6. Configuración
    try:
        settings = database.get_settings() or {}
    except Exception:
        settings = {}
    current_settings = dict(database.DEFAULT_SETTINGS)
    if isinstance(settings, dict):
        current_settings.update(settings)

    msg = request.args.get("msg")
    current_day = datetime.now().day

    return render_template(
        "admin.html",
        categories=categories,
        products=active_products,
        active_products=active_products,
        inactive_products=inactive_products,
        all_products=all_products,
        sales=sales,
        sales_summary=sales_summary,
        providers=providers,
        active_providers=active_providers,
        inactive_providers=inactive_providers,
        supplies=supplies,
        total_investment=total_investment,
        rates=current_rates,
        settings=current_settings,
        current_day=current_day,
        message=msg
    )


# --- CRUD de Productos ---

@admin_bp.route("/admin/product/add", methods=["POST"])
@admin_required
def admin_add_product():
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "General")
    try:
        price = float(request.form.get("price", 0))
    except (ValueError, TypeError):
        price = 0.0

    orig_p = request.form.get("original_price")
    try:
        original_price = float(orig_p) if orig_p and orig_p.strip() != "" else None
    except (ValueError, TypeError):
        original_price = None

    cost_p = request.form.get("cost_price")
    try:
        cost_price = float(cost_p) if cost_p and cost_p.strip() != "" else 0.0
    except (ValueError, TypeError):
        cost_price = 0.0

    try:
        stock = int(request.form.get("stock", 0))
    except (ValueError, TypeError):
        stock = 0

    badge = request.form.get("badge", "").strip()
    description = request.form.get("description", "").strip()
    image_url = request.form.get("image_url", "").strip()
    codigo_barras = request.form.get("codigo_barras", "").strip()
    nro_parte = request.form.get("nro_parte", "").strip()

    # Procesar archivo si se subió
    if "image_file" in request.files:
        file = request.files["image_file"]
        if file and file.filename and allowed_file(file.filename):
            try:
                img = Image.open(file.stream)
                img.thumbnail((800, 800))
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                buffer = io.BytesIO()
                img.save(buffer, format="JPEG", quality=82, optimize=True)
                encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
                image_url = f"data:image/jpeg;base64,{encoded}"
            except Exception as e:
                print(f"[Upload Warning] {e}")

    database.create_product({
        "name": name,
        "category": category,
        "price": price,
        "original_price": original_price,
        "cost_price": cost_price,
        "stock": stock,
        "badge": badge,
        "description": description,
        "image_url": image_url,
        "codigo_barras": codigo_barras,
        "nro_parte": nro_parte,
        "is_active": 1,
        "activo": True
    })

    flash(f'Producto "{name}" añadido exitosamente.', "success")
    return redirect(url_for("admin.admin_panel", _anchor="inventario"))


@admin_bp.route("/admin/product/edit/<int:product_id>", methods=["POST"])
@admin_required
def admin_edit_product(product_id):
    product = database.get_product(product_id)
    if not product:
        flash("Producto no encontrado.", "error")
        return redirect(url_for("admin.admin_panel", _anchor="inventario"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "General")
    
    try:
        price = float(request.form.get("price", 0))
    except (ValueError, TypeError):
        price = float(product.get("price", 0))

    orig_p = request.form.get("original_price")
    try:
        original_price = float(orig_p) if orig_p and orig_p.strip() != "" else None
    except (ValueError, TypeError):
        original_price = None

    cost_p = request.form.get("cost_price")
    try:
        cost_price = float(cost_p) if cost_p and cost_p.strip() != "" else float(product.get("cost_price", 0.0) or 0.0)
    except (ValueError, TypeError):
        cost_price = float(product.get("cost_price", 0.0) or 0.0)

    try:
        stock = int(request.form.get("stock", 0))
    except (ValueError, TypeError):
        stock = int(product.get("stock", 0))

    badge = request.form.get("badge", "").strip()
    description = request.form.get("description", "").strip()
    image_url = request.form.get("image_url", "").strip() or product.get("image_url", "")
    codigo_barras = request.form.get("codigo_barras", "").strip()
    nro_parte = request.form.get("nro_parte", "").strip()

    if "image_file" in request.files:
        file = request.files["image_file"]
        if file and file.filename and allowed_file(file.filename):
            try:
                img = Image.open(file.stream)
                img.thumbnail((800, 800))
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                buffer = io.BytesIO()
                img.save(buffer, format="JPEG", quality=82, optimize=True)
                encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
                image_url = f"data:image/jpeg;base64,{encoded}"
            except Exception as e:
                print(f"[Upload Warning] {e}")

    is_active_val = int(request.form.get("is_active", 1))

    database.update_product(product_id, {
        "name": name,
        "category": category,
        "price": price,
        "original_price": original_price,
        "cost_price": cost_price,
        "stock": stock,
        "badge": badge,
        "description": description,
        "image_url": image_url,
        "codigo_barras": codigo_barras,
        "nro_parte": nro_parte,
        "is_active": is_active_val,
        "activo": is_active_val
    })

    flash(f'Producto "{name}" actualizado exitosamente.', "success")
    return redirect(url_for("admin.admin_panel", _anchor="inventario"))


@admin_bp.route("/admin/product/delete/<int:product_id>", methods=["POST"])
@admin_required
def admin_delete_product(product_id):
    database.soft_delete_product(product_id)
    flash("Producto desactivado (borrado lógico) exitosamente.", "info")
    return redirect(url_for("admin.admin_panel", _anchor="inventario"))


@admin_bp.route("/admin/product/restore/<int:product_id>", methods=["POST"])
@admin_required
def admin_restore_product(product_id):
    database.restore_product(product_id)
    flash("Producto restaurado al catálogo activo exitosamente.", "success")
    return redirect(url_for("admin.admin_panel", _anchor="inventario"))


# --- Proveedores e Ingreso de Compras ---

@admin_bp.route("/admin/provider/add", methods=["POST"])
@admin_required
def admin_add_provider():
    try:
        data = request.form if request.form else (request.get_json() or {})
        name = (data.get("name") or "").strip()
        if not name:
            flash("El nombre del proveedor es obligatorio.", "error")
            return redirect(url_for("admin.admin_panel", _anchor="proveedores"))

        provider_id = database.create_provider({
            "name": name,
            "company": (data.get("company") or "").strip() or "N/A",
            "contact": (data.get("contact") or "").strip() or "Contacto Comercial",
            "phone": (data.get("phone") or "").strip() or "N/A",
            "email": (data.get("email") or "").strip(),
            "address": (data.get("address") or "").strip() or "No especificada"
        })

        flash(f'Proveedor "{name}" registrado exitosamente.', "success")
        return redirect(url_for("admin.admin_panel", _anchor="proveedores"))
    except Exception as e:
        flash(f"Error al registrar proveedor: {str(e)}", "error")
        return redirect(url_for("admin.admin_panel", _anchor="proveedores"))


@admin_bp.route("/admin/provider/toggle/<int:provider_id>", methods=["POST"])
@admin_required
def admin_toggle_provider(provider_id):
    try:
        new_status = database.toggle_provider_status(provider_id)
        status_txt = "reactivado" if new_status else "desactivado (borrado lógico)"
        flash(f"Proveedor {status_txt} exitosamente.", "info")
    except Exception as e:
        flash(f"Error al cambiar estado del proveedor: {str(e)}", "error")
    return redirect(url_for("admin.admin_panel", _anchor="proveedores"))


@admin_bp.route("/admin/provider/delete/<int:provider_id>", methods=["POST"])
@admin_required
def admin_deactivate_provider(provider_id):
    try:
        database.deactivate_provider(provider_id)
        flash("Proveedor desactivado (borrado lógico).", "info")
    except Exception as e:
        flash(f"Error al desactivar proveedor: {str(e)}", "error")
    return redirect(url_for("admin.admin_panel", _anchor="proveedores"))


@admin_bp.route("/admin/provider/restore/<int:provider_id>", methods=["POST"])
@admin_required
def admin_restore_provider(provider_id):
    try:
        database.activate_provider(provider_id)
        flash("Proveedor reactivado con éxito.", "success")
    except Exception as e:
        flash(f"Error al reactivar proveedor: {str(e)}", "error")
    return redirect(url_for("admin.admin_panel", _anchor="proveedores"))


@admin_bp.route("/admin/supply/add", methods=["POST"])
@admin_required
def admin_add_supply():
    provider_id = request.form.get("provider_id")
    invoice_number = request.form.get("invoice_number", "").strip()
    notes = request.form.get("notes", "").strip()
    invoice_image = request.form.get("invoice_image", "").strip()
    items_json = request.form.get("items_json", "[]")

    if not invoice_number:
        flash("El número de factura es obligatorio.", "error")
        return redirect(url_for("admin.admin_panel", _anchor="proveedores"))

    if "invoice_file" in request.files:
        file = request.files["invoice_file"]
        if file and file.filename and allowed_file(file.filename):
            try:
                img = Image.open(file.stream)
                img.thumbnail((1200, 1200))
                if img.mode in ("RGBA", "P"):
                    img = img.convert("RGB")
                buffer = io.BytesIO()
                img.save(buffer, format="JPEG", quality=82, optimize=True)
                encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
                invoice_image = f"data:image/jpeg;base64,{encoded}"
            except Exception as e:
                print(f"[Upload Warning] {e}")

    try:
        items = json.loads(items_json) if isinstance(items_json, str) else items_json
    except Exception:
        items = []

    if not items:
        flash("Debes registrar al menos un producto recibido en la compra.", "error")
        return redirect(url_for("admin.admin_panel", _anchor="proveedores"))

    try:
        database.record_supply({
            "provider_id": provider_id,
            "invoice_number": invoice_number,
            "invoice_image": invoice_image,
            "notes": notes
        }, items)
        flash(f"Ingreso de mercancía (Factura #{invoice_number}) registrado con éxito. Se incrementó el stock y se actualizó el costo del proveedor.", "success")
    except Exception as e:
        flash(f"Error al registrar ingreso de mercancía: {str(e)}", "error")

    return redirect(url_for("admin.admin_panel", _anchor="proveedores"))


@admin_bp.route("/admin/supply/<int:supply_id>")
@admin_required
def admin_supply_detail(supply_id):
    supply = database.get_supply_detail(supply_id)
    if not supply:
        return jsonify({"error": "Factura de compra no encontrada"}), 404
    return jsonify(supply)


@admin_bp.route("/admin/sale/<int:sale_id>")
@admin_bp.route("/admin/sale/detail/<int:sale_id>")
@admin_required
def admin_sale_detail(sale_id):
    sale = database.get_sale_detail(sale_id)
    if not sale:
        return jsonify({"error": "Factura de venta no encontrada"}), 404
    return jsonify(sale)


# --- Cierre de Mes Contable y Reportes ---

@admin_bp.route("/admin/close-month", methods=["POST"])
@admin_required
def admin_close_month():
    try:
        database.close_accounting_month()
        flash("¡Cierre de mes contable ejecutado con éxito! Las operaciones actuales han sido archivadas y el ciclo contable ha quedado limpio para el nuevo mes.", "success")
    except Exception as e:
        flash(f"Error al ejecutar el cierre de mes: {str(e)}", "error")

    ref = request.referrer or ""
    if "reports" in ref:
        return redirect(url_for("admin.admin_reports"))
    return redirect(url_for("admin.admin_panel", _anchor="ventas"))


@admin_bp.route("/admin/reports", methods=["GET"])
@admin_required
def admin_reports():
    start_date = (request.args.get("start_date") or "").strip()
    end_date = (request.args.get("end_date") or "").strip()
    is_all = request.args.get("all", "").lower() == "true"
    
    if is_all:
        start_date = ""
        end_date = ""
    elif not start_date and not end_date:
        now = datetime.now()
        start_date = now.strftime("%Y-%m-01")
        end_date = now.strftime("%Y-%m-%d")
        
    sales, supplies, metrics = database.get_all_reports_data(
        start_date=start_date or None,
        end_date=end_date or None
    )
    
    current_rates = database.get_current_rates()
    settings = database.get_settings()
    
    return render_template(
        "reports.html",
        sales=sales,
        supplies=supplies,
        metrics=metrics,
        rates=current_rates,
        settings=settings,
        start_date=start_date,
        end_date=end_date,
        is_all=is_all
    )


@admin_bp.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def admin_settings():
    if request.method == "POST":
        data = {
            "store_name": request.form.get("store_name", "").strip(),
            "store_slogan": request.form.get("store_slogan", "").strip(),
            "whatsapp_number": request.form.get("whatsapp_number", "").strip(),
            "currency_symbol": request.form.get("currency_symbol", "$ COP").strip(),
            "store_address": request.form.get("store_address", "").strip()
        }
        database.update_settings(data)
        flash("Configuración actualizada correctamente.", "success")
        return redirect(url_for("admin.admin_panel", _anchor="settings"))

    settings = database.get_settings()
    return render_template("settings.html", settings=settings)
