"""
APIs internas para operaciones rápidas del Punto de Venta (POS).
"""

import datetime
from flask import Blueprint, request, jsonify
from sqlalchemy import or_
from app.extensions import db
from app.models.product import Product
from app.models.sale import Sale, SaleItem

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/pos/products/search", methods=["GET"])
def search_products():
    """Búsqueda rápida de productos por código de barras o texto para el POS."""
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify([])

    products = Product.query.filter(
        Product.is_active == True,
        or_(
            Product.barcode == query,
            Product.name.ilike(f"%{query}%")
        )
    ).limit(15).all()

    return jsonify([p.to_dict() for p in products])


@api_bp.route("/pos/checkout", methods=["POST"])
def checkout():
    """Registra una venta atómicamente y descuenta existencias del inventario."""
    data = request.get_json()
    if not data or "items" not in data or not data["items"]:
        return jsonify({"success": False, "message": "El carrito de compras está vacío."}), 400

    items_data = data["items"]
    payment_method = data.get("payment_method", "cash")
    amount_paid = float(data.get("amount_paid", 0.0))
    customer_name = data.get("customer_name", "Consumidor Final")

    try:
        subtotal = 0.0
        sale_items = []

        # 1. Validar productos y calcular totales
        for item in items_data:
            prod_id = item.get("id")
            qty = float(item.get("qty", 1.0))

            product = db.session.get(Product, prod_id)
            if not product:
                return jsonify({"success": False, "message": f"Producto con ID {prod_id} no encontrado."}), 404

            if product.stock < qty:
                return jsonify({
                    "success": False,
                    "message": f"Stock insuficiente para '{product.name}'. Disponible: {product.stock}, Solicitado: {qty}"
                }), 400

            item_total = product.sale_price * qty
            subtotal += item_total

            # Descontar stock
            product.stock -= qty

            sale_items.append(SaleItem(
                product_id=product.id,
                quantity=qty,
                unit_price=product.sale_price,
                subtotal=item_total
            ))

        total = subtotal
        change_given = max(0.0, amount_paid - total) if payment_method == "cash" else 0.0

        # Folio correlativo único
        folio_ts = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        folio = f"TICK-{folio_ts}"

        new_sale = Sale(
            folio=folio,
            subtotal=subtotal,
            tax=0.0,
            discount=0.0,
            total=total,
            payment_method=payment_method,
            amount_paid=amount_paid if payment_method == "cash" else total,
            change_given=change_given,
            customer_name=customer_name,
            items=sale_items
        )

        db.session.add(new_sale)
        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Venta procesada exitosamente.",
            "folio": folio,
            "total": total,
            "change": change_given,
            "sale_id": new_sale.id
        })

    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": f"Error al procesar la venta: {str(e)}"}), 500


@api_bp.route("/desktop/maximize", methods=["POST"])
def desktop_maximize():
    """Maximiza la ventana de escritorio a través del DesktopBridge si pywebview está activo."""
    from flask import current_app
    bridge = current_app.config.get("DESKTOP_BRIDGE")
    if bridge:
        return jsonify(bridge.maximize())
    return jsonify({"success": False, "status": "skipped", "message": "Modo navegador estándar"})


@api_bp.route("/desktop/restore", methods=["POST"])
def desktop_restore():
    """Restaura la ventana de escritorio a través del DesktopBridge si pywebview está activo."""
    from flask import current_app
    bridge = current_app.config.get("DESKTOP_BRIDGE")
    if bridge:
        return jsonify(bridge.restore())
    return jsonify({"success": False, "status": "skipped", "message": "Modo navegador estándar"})

