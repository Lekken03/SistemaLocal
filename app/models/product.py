"""
Modelos de Categorías y Productos para inventario y POS (Gold Master).
Soporta multimoneda, costo de proveedor (cost_price), código de barras y borrado lógico ('activo').
"""

import datetime
from app.extensions import db


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(255), unique=True, nullable=False)
    icon = db.Column(db.String(255), default="fas fa-tag")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "icon": self.icon or "fas fa-tag"
        }


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(255), nullable=False, index=True)
    category = db.Column(db.String(255), nullable=True, default="General")
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False, default=0.0, server_default="0.0")  # Precio de venta en COP
    original_price = db.Column(db.Float, nullable=True)
    cost_price = db.Column(db.Float, nullable=False, default=0.0, server_default="0.0")  # Costo del proveedor
    stock = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    badge = db.Column(db.String(100), default="", server_default="")
    image_url = db.Column(db.Text, default="", server_default="")
    is_active = db.Column(db.Integer, default=1, server_default="1", nullable=False)
    activo = db.Column(db.Boolean, default=True, server_default="1", nullable=False)  # Borrado lógico
    codigo_barras = db.Column(db.String(100), nullable=True, index=True, default="")
    nro_parte = db.Column(db.String(100), nullable=True, default="")
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    sale_items = db.relationship("SaleItem", back_populates="product", lazy="dynamic")

    @property
    def is_low_stock(self) -> bool:
        return self.stock <= 5

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category or "General",
            "description": self.description or "",
            "price": self.price,
            "original_price": self.original_price or self.price,
            "cost_price": self.cost_price,
            "stock": int(self.stock or 0),
            "codigo_barras": self.codigo_barras or "",
            "nro_parte": self.nro_parte or "",
            "badge": self.badge or "",
            "image_url": self.image_url or "",
            "activo": bool(self.activo),
            "is_active": int(self.is_active or 1),
            "is_low_stock": self.is_low_stock
        }
