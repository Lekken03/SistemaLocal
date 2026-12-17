"""
Modelo de Tasas de Cambio Multimoneda (COP Base, USD y VES manuales).
"""

import datetime
from app.extensions import db


class ExchangeRate(db.Model):
    __tablename__ = "exchange_rates"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    usd_rate = db.Column(db.Float, nullable=False, default=3800.0)
    ves_rate = db.Column(db.Float, nullable=False, default=105.55)
    bcv_rate = db.Column(db.Float, nullable=True, default=0.0)
    updated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    updated_by = db.Column(db.String(100), default="admin")

    def to_dict(self):
        return {
            "id": self.id,
            "usd_rate": self.usd_rate,
            "ves_rate": self.ves_rate,
            "bcv_rate": self.bcv_rate or 0.0,
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M") if self.updated_at else "",
            "updated_by": self.updated_by
        }
