"""
Filtros Jinja para formateo seguro de monedas y fechas (COP Base, USD, VES).
"""

def register_jinja_filters(app):
    @app.template_filter("format_cop")
    def format_cop_filter(val):
        try:
            val = float(val or 0)
            return f"{val:,.0f}".replace(",", ".") + " COP"
        except Exception:
            return "0 COP"

    @app.template_filter("format_number")
    def format_number_filter(val):
        try:
            val = float(val or 0)
            return f"{val:,.0f}".replace(",", ".")
        except Exception:
            return "0"

    @app.template_filter("format_usd")
    def format_usd_filter(val):
        try:
            val = float(val or 0)
            return f"${val:,.2f}"
        except Exception:
            return "$0.00"

    @app.template_filter("format_ves")
    def format_ves_filter(val):
        try:
            val = float(val or 0)
            if val >= 100:
                return f"{val:,.0f}".replace(",", ".") + " VES"
            return f"{val:,.2f}".replace(".", ",") + " VES"
        except Exception:
            return "0 VES"

    @app.template_filter("format_ves_rate")
    def format_ves_rate_filter(val):
        try:
            val = float(val or 0)
            return f"{val:,.2f}".replace(".", ",")
        except Exception:
            return "0,00"

    @app.template_filter("format_rate")
    def format_rate_filter(val):
        try:
            val = float(val or 0)
            if val <= 0:
                return "0"
            if val.is_integer():
                return f"{int(val):,}".replace(",", ".")
            if val < 1000:
                return f"{val:.2f}"
            else:
                int_part = int(val)
                dec_part = f"{val:.2f}".split(".")[1]
                return f"{int_part:,}".replace(",", ".") + f".{dec_part}"
        except Exception:
            return str(val or 0)

    @app.template_filter("format_datetime")
    def format_datetime_filter(val):
        if not val:
            return "Reciente"
        if hasattr(val, "strftime"):
            try:
                return val.strftime("%Y-%m-%d %H:%M")
            except Exception:
                pass
        return str(val)[:16]

    @app.template_filter("format_date")
    def format_date_filter(val):
        if not val:
            return "Reciente"
        if hasattr(val, "strftime"):
            try:
                return val.strftime("%Y-%m-%d")
            except Exception:
                pass
        return str(val)[:10]
