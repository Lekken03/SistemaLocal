"""
Modelo de Configuración General (Tabla 'settings').
"""

from app.extensions import db


class Setting(db.Model):
    __tablename__ = "settings"

    key = db.Column(db.String(255), primary_key=True)
    value = db.Column(db.Text, nullable=True)

    @classmethod
    def get_value(cls, key: str, default: str = "") -> str:
        record = db.session.get(cls, key)
        return record.value if record and record.value is not None else default

    @classmethod
    def set_value(cls, key: str, value: str):
        record = db.session.get(cls, key)
        if not record:
            record = cls(key=key, value=value)
            db.session.add(record)
        else:
            record.value = value
        db.session.commit()
