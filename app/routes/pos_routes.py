"""
Rutas del Punto de Venta (Caja POS) Gold Master.
Soporta:
- Búsqueda por código de barras y texto en vivo.
- Modal en dos pasos con confirmación antifraude.
- Facturación y pago mixto (USD + VES + COP).
- Registro estricto de tasas históricas en la factura de venta.
- Descuento de stock en tiempo real.
"""

from flask import Blueprint, render_template, request, redirect, url_for, jsonify, session
from app.core.auth import login_required
import app.core.gold_database as database

pos_bp = Blueprint("pos", __name__)


@pos_bp.route("/pos")
@pos_bp.route("/caja")
@login_required
def caja():
    """Terminal de alta velocidad para mostrador/caja (Punto de Venta POS)."""
    categories = database.get_categories()
    products = database.get_products(active_only=True)
    current_rates = database.get_current_rates()
    msg = request.args.get("msg")
    return render_template("caja.html", categories=categories, products=products, rates=current_rates, message=msg)


@pos_bp.route("/api/pos/checkout", methods=["POST"])
@login_required
def api_pos_checkout():
    """Genera factura y completa venta desde la caja con validación antifraude y tasas históricas."""
    data = request.get_json() or {}
    items = data.get("items", [])
    if not items:
        return jsonify({"error": "El ticket no contiene productos"}), 400

    payment_method = (data.get("payment_method") or "Efectivo COP").strip()
    customer_name = (data.get("customer_name") or "").strip()
    customer_id_doc = (data.get("customer_id_doc") or "").strip()
    payment_reference = (data.get("payment_reference") or "").strip()

    try:
        amount_received = float(data.get("amount_received") or 0.0)
    except (ValueError, TypeError):
        amount_received = 0.0

    try:
        change_due = float(data.get("change_due") or 0.0)
    except (ValueError, TypeError):
        change_due = 0.0

    # Validación dinámica antifraude según método de pago:
    method_lower = payment_method.lower()
    is_digital = any(k in method_lower for k in ["bancolombia", "binance", "pago móvil", "pago movil"])

    if is_digital:
        if not customer_name or customer_name in ["Cliente General", "Cliente Promedio"]:
            return jsonify({"error": "Para pagos bancarios o digitales, el Nombre del Cliente es obligatorio."}), 400
        if not customer_id_doc:
            return jsonify({"error": "Para pagos bancarios o digitales, el Documento de Identidad es obligatorio."}), 400
        if not payment_reference:
            return jsonify({"error": "Para pagos bancarios o digitales, el Número de Referencia es obligatorio."}), 400
    else:
        if not customer_name:
            customer_name = "Cliente Promedio"
        if not customer_id_doc:
            customer_id_doc = "N/A"
        if not payment_reference:
            payment_reference = "N/A - Efectivo"

    # Validación antifraude de saldo recibido
    if amount_received > 0 and change_due < -0.01:
        return jsonify({"error": "El monto recibido es menor al total de la venta."}), 400

    current_rates = database.get_current_rates()
    tasa_usd = float(data.get("usd_rate") or current_rates.get("usd_rate") or 3800.0)
    tasa_ves = float(data.get("ves_rate") or current_rates.get("ves_rate") or 105.55)

    sale_data = {
        "user_id": session.get("user_id"),
        "cashier_name": session.get("user_name", "Cajero"),
        "customer_name": customer_name,
        "customer_id_doc": customer_id_doc,
        "payment_reference": payment_reference,
        "payment_method": payment_method,
        "amount_received": amount_received,
        "change_due": change_due,
        "tasa_usd": tasa_usd,
        "tasa_ves": tasa_ves,
        "usd_rate": tasa_usd,
        "ves_rate": tasa_ves,
        "notes": data.get("notes", "")
    }

    try:
        sale_result = database.record_sale(sale_data, items)
        return jsonify({"success": True, "sale": sale_result})
    except Exception as e:
        return jsonify({"error": f"Error al registrar la venta: {str(e)}"}), 500


@pos_bp.route("/api/products", methods=["GET"])
def api_products():
    """Retorna productos activos para el POS en formato JSON."""
    return jsonify(database.get_products(active_only=True))


@pos_bp.route("/api/product/<int:product_id>", methods=["GET"])
def api_product_detail(product_id):
    """Retorna datos de un producto específico."""
    product = database.get_product(product_id)
    if not product:
        return jsonify({"error": "Producto no encontrado"}), 404
    return jsonify(product)


@pos_bp.route("/api/pos/ping", methods=["GET"])
def api_pos_ping():
    """Healthcheck liviano para verificación de conexión de terminales POS."""
    import time
    return jsonify({
        "status": "online",
        "timestamp": time.time(),
        "service": "Nova ERP & POS Local"
    })


@pos_bp.route("/api/pos/sync-offline-sales", methods=["POST"])
@login_required
def api_sync_offline_sales():
    """
    Sincroniza en lote facturas emitidas en modo offline durante caídas de red.
    Inserta las ventas con sus tasas históricas y descuenta existencias de inventario.
    """
    data = request.get_json() or {}
    sales_list = data.get("sales", [])
    if not sales_list:
        return jsonify({"success": True, "synced_count": 0, "message": "Cola vacía"})

    synced_results = []
    errors = []

    for item_data in sales_list:
        try:
            items = item_data.get("items", [])
            if not items:
                continue

            customer_name = (item_data.get("customer_name") or "Cliente Promedio").strip()
            customer_id_doc = (item_data.get("customer_id_doc") or "N/A").strip()
            payment_reference = (item_data.get("payment_reference") or "Sincronización Offline").strip()
            payment_method = (item_data.get("payment_method") or "Efectivo COP").strip()

            try:
                amount_received = float(item_data.get("amount_received") or 0.0)
            except (ValueError, TypeError):
                amount_received = 0.0

            try:
                change_due = float(item_data.get("change_due") or 0.0)
            except (ValueError, TypeError):
                change_due = 0.0

            current_rates = database.get_current_rates()
            tasa_usd = float(item_data.get("usd_rate") or item_data.get("tasa_usd") or current_rates.get("usd_rate") or 3800.0)
            tasa_ves = float(item_data.get("ves_rate") or item_data.get("tasa_ves") or current_rates.get("ves_rate") or 105.55)

            sale_data = {
                "user_id": session.get("user_id"),
                "cashier_name": session.get("user_name", "Cajero"),
                "customer_name": customer_name,
                "customer_id_doc": customer_id_doc,
                "payment_reference": payment_reference,
                "payment_method": payment_method,
                "amount_received": amount_received,
                "change_due": change_due,
                "tasa_usd": tasa_usd,
                "tasa_ves": tasa_ves,
                "usd_rate": tasa_usd,
                "ves_rate": tasa_ves,
                "notes": (item_data.get("notes") or "") + " [Venta emitida offline por parpadeo de red]"
            }

            sale_result = database.record_sale(sale_data, items)
            synced_results.append({
                "offline_id": item_data.get("offline_id"),
                "invoice_number": sale_result.get("invoice_number"),
                "total_cop": sale_result.get("total_cop"),
                "created_at": sale_result.get("created_at")
            })
        except Exception as e:
            errors.append({
                "offline_id": item_data.get("offline_id"),
                "error": str(e)
            })

    return jsonify({
        "success": True,
        "synced_count": len(synced_results),
        "results": synced_results,
        "errors": errors
    })


@pos_bp.route("/api/pos/print/<int:sale_id>", methods=["POST", "GET"])
@login_required
def api_pos_print_sale(sale_id):
    """Genera y abre nativamente en el SO el ticket de venta en PDF térmico (80mm)."""
    from app.core.ticket_generator import generate_ticket_pdf
    try:
        pdf_path, invoice_number = generate_ticket_pdf(sale_id, auto_open=True)
        return jsonify({
            "success": True,
            "invoice_number": invoice_number,
            "pdf_path": pdf_path,
            "message": f"Ticket {invoice_number} abierto para impresión nativa"
        })
    except Exception as e:
        return jsonify({"error": f"Error al generar ticket para impresión: {str(e)}"}), 500


@pos_bp.route("/api/pos/print-receipt", methods=["POST"])
@login_required
def api_pos_print_receipt():
    """Genera y abre nativamente en el SO el ticket a partir de un payload JSON."""
    from app.core.ticket_generator import generate_ticket_pdf
    data = request.get_json() or {}
    sale_data = data.get("sale") or {}
    items = data.get("items") or []

    if not sale_data:
        sale_id = data.get("sale_id")
        if sale_id:
            sale_data = sale_id

    if not sale_data:
        return jsonify({"error": "No se proporcionaron datos de la venta para imprimir"}), 400

    try:
        pdf_path, invoice_number = generate_ticket_pdf(sale_data, items=items, auto_open=True)
        return jsonify({
            "success": True,
            "invoice_number": invoice_number,
            "pdf_path": pdf_path,
            "message": f"Ticket {invoice_number} abierto para impresión nativa"
        })
    except Exception as e:
        return jsonify({"error": f"Error al generar ticket para impresión: {str(e)}"}), 500

