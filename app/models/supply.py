"""
Modelos de Facturas de Compra (Supplies) y Recepción de Mercancía de Proveedores.
"""

import datetime
from app.extensions import db


class Supply(db.Model):
    __tablename__ = "supplies"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    provider_id = db.Column(db.Integer, db.ForeignKey("providers.id", ondelete="SET NULL"), nullable=True)
    invoice_number = db.Column(db.String(100), nullable=False)
    invoice_image = db.Column(db.Text, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    total_cost = db.Column(db.Float, default=0.0, server_default="0.0", nullable=False)
    archivado = db.Column(db.Boolean, default=False, server_default="0", nullable=False)  # Cierre contable
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    provider = db.relationship("Provider", back_populates="supplies")
    items = db.relationship("SupplyItem", back_populates="supply", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "provider_name": self.provider.name if self.provider else "Proveedor no asignado",
            "invoice_number": self.invoice_number,
            "invoice_image": self.invoice_image or "",
            "notes": self.notes or "",
            "total_cost": self.total_cost,
            "archivado": self.archivado,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M") if self.created_at else "",
            "items_count": len(self.items)
        }


class SupplyItem(db.Model):
    __tablename__ = "supply_items"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    supply_id = db.Column(db.Integer, db.ForeignKey("supplies.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    product_name = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_cost = db.Column(db.Float, nullable=False, default=0.0)
    subtotal_cost = db.Column(db.Float, nullable=False, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    supply = db.relationship("Supply", back_populates="items")
    product = db.relationship("Product")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "unit_cost": self.unit_cost,
            "subtotal_cost": self.subtotal_cost
        }
