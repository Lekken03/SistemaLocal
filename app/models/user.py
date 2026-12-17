"""
Modelo de Usuarios y Roles para el sistema POS/ERP (Gold Master).
"""

import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(100), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default="cajero", server_default="cajero", nullable=False)  # admin, cajero / worker
    is_active = db.Column(db.Integer, default=1, server_default="1", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    sales = db.relationship("Sale", back_populates="cashier_user", lazy="dynamic")

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "name": self.name,
            "role": self.role,
            "is_active": bool(self.is_active),
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M") if self.created_at else ""
        }
