"""
Modelo de Proveedores con borrado lógico (campo 'activo').
"""

import datetime
from app.extensions import db


class Provider(db.Model):
    __tablename__ = "providers"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(255), nullable=False)
    company = db.Column(db.String(255), nullable=True, default="N/A")
    contact = db.Column(db.String(255), nullable=True, default="Contacto Comercial")
    phone = db.Column(db.String(100), nullable=True, default="N/A")
    email = db.Column(db.String(100), nullable=True)
    address = db.Column(db.Text, nullable=True, default="No especificada")
    activo = db.Column(db.Boolean, default=True, server_default="1", nullable=False)  # Borrado lógico
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    supplies = db.relationship("Supply", back_populates="provider", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "company": self.company or "",
            "contact": self.contact or "",
            "phone": self.phone or "",
            "email": self.email or "",
            "address": self.address or "",
            "activo": self.activo,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M") if self.created_at else ""
        }
