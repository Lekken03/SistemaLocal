"""
Modelos de Ventas (Sales) y Facturación con Tasas Históricas y Cierre Contable (Gold Master).
"""

import datetime
from app.extensions import db


class Sale(db.Model):
    __tablename__ = "sales"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    invoice_number = db.Column(db.String(100), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    cashier_name = db.Column(db.String(255), nullable=False, default="Cajero")
    customer_name = db.Column(db.String(255), default="Cliente General")
    customer_id_doc = db.Column(db.String(100), default="N/A")
    payment_reference = db.Column(db.String(255), default="")
    amount_received = db.Column(db.Float, default=0.0, server_default="0.0")
    change_due = db.Column(db.Float, default=0.0, server_default="0.0")
    total_cop = db.Column(db.Float, nullable=False, default=0.0, server_default="0.0")
    total_usd = db.Column(db.Float, nullable=False, default=0.0, server_default="0.0")
    total_ves = db.Column(db.Float, nullable=False, default=0.0, server_default="0.0")
    
    # Registro de tasas históricas al momento de la venta
    usd_rate = db.Column(db.Float, nullable=False, default=3800.0, server_default="3800.0")
    ves_rate = db.Column(db.Float, nullable=False, default=105.55, server_default="105.55")
    tasa_usd = db.Column(db.Float, nullable=True, default=3800.0, server_default="3800.0")
    tasa_ves = db.Column(db.Float, nullable=True, default=105.55, server_default="105.55")
    bcv_rate = db.Column(db.Float, nullable=True, default=0.0, server_default="0.0")
    
    payment_method = db.Column(db.String(100), nullable=False, default="Efectivo COP", server_default="Efectivo COP")
    notes = db.Column(db.Text, nullable=True)
    archivado = db.Column(db.Boolean, default=False, server_default="0", nullable=False)  # Cierre contable de mes
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, index=True)

    cashier_user = db.relationship("User", back_populates="sales")
    items = db.relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "invoice_number": self.invoice_number,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M") if self.created_at else "",
            "total_cop": self.total_cop,
            "total_usd": self.total_usd,
            "total_ves": self.total_ves,
            "usd_rate": self.usd_rate,
            "ves_rate": self.ves_rate,
            "payment_method": self.payment_method,
            "payment_reference": self.payment_reference,
            "customer_name": self.customer_name,
            "customer_id_doc": self.customer_id_doc,
            "cashier_name": self.cashier_name,
            "archivado": bool(self.archivado),
            "items_count": len(self.items)
        }


class SaleItem(db.Model):
    __tablename__ = "sale_items"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sales.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    product_name = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price_cop = db.Column(db.Float, nullable=False, default=0.0)
    subtotal_cop = db.Column(db.Float, nullable=False, default=0.0)

    sale = db.relationship("Sale", back_populates="items")
    product = db.relationship("Product", back_populates="sale_items")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "price_cop": self.price_cop,
            "subtotal_cop": self.subtotal_cop
        }
