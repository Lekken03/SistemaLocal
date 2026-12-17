"""
Módulo de Generación de Tickets Térmicos en PDF (ReportLab) y Apertura Nativa.
Resuelve el problema de WebView2 en Windows evitando 'window.print()' y ventanas emergentes
que abren el diálogo de 'Buscar aplicación en Microsoft Store'.
Genera un archivo PDF con formato estándar de impresora térmica (80mm) y lo abre
con el visor predeterminado del sistema operativo mediante os.startfile.
"""

import os
import sys
import platform
import subprocess
from pathlib import Path
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
import app.core.gold_database as database

if getattr(sys, "frozen", False):
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
else:
    DATA_DIR = Path(__file__).resolve().parent.parent.parent

BASE_DIR = DATA_DIR
TICKETS_DIR = DATA_DIR / "tickets"
try:
    TICKETS_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass


def format_number_cop(val):
    try:
        v = float(val or 0.0)
        return f"{v:,.0f}".replace(",", ".")
    except Exception:
        return "0"


def format_number_usd(val):
    try:
        v = float(val or 0.0)
        return f"${v:,.2f}"
    except Exception:
        return "$0.00"


def format_number_ves(val):
    try:
        v = float(val or 0.0)
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return "0,00"


def generate_ticket_pdf(sale_id_or_data, items=None, auto_open=True):
    """
    Genera el PDF del ticket de venta en 80mm de ancho con altura dinámica.
    Puede recibir un ID entero de factura o un diccionario con los datos de la venta.
    Si auto_open=True, lo abre inmediatamente con el visor de PDF nativo del SO.
    Retorna (pdf_path, invoice_number).
    """
    if isinstance(sale_id_or_data, int) or (isinstance(sale_id_or_data, str) and str(sale_id_or_data).isdigit()):
        sale_data = database.get_sale_detail(int(sale_id_or_data))
        if not sale_data:
            raise ValueError(f"No se encontró la venta con ID {sale_id_or_data}")
        sale_items = sale_data.get("items", [])
    elif isinstance(sale_id_or_data, dict):
        sale_data = sale_id_or_data
        sale_items = items or sale_data.get("items", [])
        if not sale_items and sale_data.get("id"):
            detail = database.get_sale_detail(sale_data["id"])
            if detail:
                sale_items = detail.get("items", [])
    else:
        raise ValueError("Datos de venta inválidos para generar ticket.")

    invoice_number = sale_data.get("invoice_number", "FAC-0000")
    created_at = sale_data.get("created_at") or "Fecha N/A"
    cashier_name = sale_data.get("cashier_name") or "Cajero"
    customer_name = sale_data.get("customer_name") or "Cliente General"
    customer_id_doc = sale_data.get("customer_id_doc")
    payment_method = sale_data.get("payment_method") or "Efectivo COP"
    payment_reference = sale_data.get("payment_reference") or ""
    notes = sale_data.get("notes") or ""

    total_cop = float(sale_data.get("total_cop") or 0.0)
    total_usd = float(sale_data.get("total_usd") or 0.0)
    total_ves = float(sale_data.get("total_ves") or 0.0)

    rates = sale_data.get("rates") or {}
    tasa_usd = float(sale_data.get("tasa_usd") or sale_data.get("usd_rate") or rates.get("usd_rate") or 3800.0)
    tasa_ves = float(sale_data.get("tasa_ves") or sale_data.get("ves_rate") or rates.get("ves_rate") or 105.55)

    try:
        settings = database.get_settings() or {}
    except Exception:
        settings = {}
    store_name = settings.get("store_name", "NovaStore Catálogo & POS")
    store_slogan = settings.get("store_slogan", "Punto de Venta Multimoneda")
    store_address = settings.get("store_address", "")
    whatsapp_number = settings.get("whatsapp_number", "")

    # Dimensiones térmicas: 80mm de ancho
    page_width = 80 * mm
    margin_x = 4 * mm
    printable_width = page_width - (margin_x * 2)

    # Calcular altura requerida dinámicamente
    num_items = len(sale_items)
    base_height_mm = 110
    items_height_mm = max(1, num_items) * 6
    total_height_mm = max(125, base_height_mm + items_height_mm)
    page_height = total_height_mm * mm

    pdf_filename = f"ticket_{invoice_number}.pdf"
    pdf_path = TICKETS_DIR / pdf_filename

    c = canvas.Canvas(str(pdf_path), pagesize=(page_width, page_height))

    y = page_height - (7 * mm)

    def draw_dashed_line(curr_y):
        c.setDash(2, 2)
        c.setLineWidth(0.6)
        c.setStrokeColorRGB(0.5, 0.5, 0.5)
        c.line(margin_x, curr_y, page_width - margin_x, curr_y)
        c.setDash()  # restablecer
        return curr_y - (3.5 * mm)

    # --- 1. ENCABEZADO ---
    c.setFont("Helvetica-Bold", 11)
    c.setFillColorRGB(0.1, 0.1, 0.1)
    c.drawCentredString(page_width / 2.0, y, store_name[:32].upper())
    y -= 4.2 * mm

    if store_slogan:
        c.setFont("Helvetica-Oblique", 7.5)
        c.setFillColorRGB(0.35, 0.35, 0.35)
        c.drawCentredString(page_width / 2.0, y, store_slogan[:42])
        y -= 3.5 * mm

    if store_address:
        c.setFont("Helvetica", 7.0)
        c.setFillColorRGB(0.35, 0.35, 0.35)
        c.drawCentredString(page_width / 2.0, y, store_address[:48])
        y -= 3.2 * mm

    if whatsapp_number:
        c.setFont("Helvetica", 7.0)
        c.setFillColorRGB(0.35, 0.35, 0.35)
        c.drawCentredString(page_width / 2.0, y, f"WhatsApp: {whatsapp_number}")
        y -= 3.5 * mm

    y -= 1.0 * mm
    y = draw_dashed_line(y)

    # --- 2. DATOS DE LA FACTURA ---
    c.setFont("Helvetica-Bold", 9.5)
    c.setFillColorRGB(0.05, 0.05, 0.05)
    c.drawCentredString(page_width / 2.0, y, f"FACTURA: {invoice_number}")
    y -= 4.2 * mm

    c.setFont("Helvetica", 7.5)
    c.setFillColorRGB(0.2, 0.2, 0.2)
    c.drawString(margin_x, y, f"Fecha: {created_at}")
    y -= 3.5 * mm

    c.drawString(margin_x, y, f"Cajero: {cashier_name}")
    y -= 3.5 * mm

    cust_line = f"Cliente: {customer_name}"
    if customer_id_doc and customer_id_doc != "N/A":
        cust_line += f" ({customer_id_doc})"
    c.drawString(margin_x, y, cust_line[:40])
    y -= 3.5 * mm

    c.drawString(margin_x, y, f"Pago: {payment_method[:28]}")
    y -= 3.5 * mm

    if payment_reference and payment_reference not in ["N/A - Efectivo", "N/A"]:
        c.drawString(margin_x, y, f"Ref: {payment_reference[:28]}")
        y -= 3.5 * mm

    y -= 1.0 * mm
    y = draw_dashed_line(y)

    # --- 3. TABLA DE ÍTEMS ---
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(margin_x, y, "CANT  DESCRIPCIÓN")
    c.drawRightString(page_width - margin_x, y, "TOTAL COP")
    y -= 3.5 * mm

    c.setLineWidth(0.4)
    c.setStrokeColorRGB(0.7, 0.7, 0.7)
    c.line(margin_x, y + 1.5 * mm, page_width - margin_x, y + 1.5 * mm)

    c.setFont("Helvetica", 7.5)
    c.setFillColorRGB(0.1, 0.1, 0.1)

    for item in sale_items:
        qty = item.get("quantity", 1)
        name = str(item.get("product_name") or item.get("name") or "Producto")
        subtotal = float(item.get("subtotal_cop") or item.get("price_cop", 0) * qty)

        qty_desc = f"{qty}x  {name[:20]}"
        price_str = f"{format_number_cop(subtotal)}"

        c.drawString(margin_x, y, qty_desc)
        c.drawRightString(page_width - margin_x, y, price_str)
        y -= 4.5 * mm

    y += 1.0 * mm
    y = draw_dashed_line(y)

    # --- 4. TOTALES MULTIMONEDA ---
    c.setFont("Helvetica-Bold", 10.5)
    c.setFillColorRGB(0.05, 0.05, 0.05)
    c.drawString(margin_x, y, "TOTAL COP:")
    c.drawRightString(page_width - margin_x, y, f"${format_number_cop(total_cop)} COP")
    y -= 4.8 * mm

    c.setFont("Helvetica-Bold", 8.0)
    c.setFillColorRGB(0.1, 0.45, 0.2)
    c.drawString(margin_x, y, "TOTAL USD:")
    c.drawRightString(page_width - margin_x, y, f"{format_number_usd(total_usd)} USD")
    y -= 4.0 * mm

    c.setFillColorRGB(0.1, 0.3, 0.6)
    c.drawString(margin_x, y, "TOTAL VES:")
    c.drawRightString(page_width - margin_x, y, f"{format_number_ves(total_ves)} VES")
    y -= 4.2 * mm

    y = draw_dashed_line(y)

    # --- 5. TASAS Y PIE ---
    c.setFont("Helvetica", 6.8)
    c.setFillColorRGB(0.35, 0.35, 0.35)
    rates_text = f"Tasas: 1 USD = ${format_number_cop(tasa_usd)} | 1 VES = ${format_number_cop(tasa_ves)}"
    c.drawCentredString(page_width / 2.0, y, rates_text)
    y -= 3.8 * mm

    c.setFont("Helvetica-Bold", 8.0)
    c.setFillColorRGB(0.15, 0.15, 0.15)
    c.drawCentredString(page_width / 2.0, y, "¡GRACIAS POR SU COMPRA!")
    y -= 3.5 * mm

    c.setFont("Helvetica", 6.2)
    c.setFillColorRGB(0.5, 0.5, 0.5)
    c.drawCentredString(page_width / 2.0, y, "Nova ERP & POS de Escritorio (On-Premise)")

    c.save()

    if auto_open:
        open_native_ticket(pdf_path)

    return str(pdf_path), invoice_number


def open_native_ticket(pdf_path):
    """Abre el archivo PDF usando el visor nativo predeterminado del sistema operativo."""
    try:
        abs_path = str(Path(pdf_path).resolve())
        sys_name = platform.system()
        if sys_name == "Windows":
            os.startfile(abs_path)
        elif sys_name == "Darwin":
            subprocess.Popen(["open", abs_path])
        else:
            subprocess.Popen(["xdg-open", abs_path])
        return True
    except Exception as e:
        print(f"[Ticket Print Error] No se pudo abrir visor nativo: {e}")
        return False
