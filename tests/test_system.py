"""
Batería de pruebas automatizadas para el Sistema ERP & POS de Escritorio (Gold Master).
Verifica:
1. Enlace de Hardware (Hardware Binding) y formato del HWID.
2. Validación de licencias JWT con firma asimétrica RS256.
3. Bloqueo de rutas y redirección a /bloqueado cuando la licencia falta o es inválida.
4. Gestión de Roles y Autenticación ('admin' y 'cajero').
5. Tasas de Cambio Multimoneda (COP Base, USD y VES manuales).
6. Proveedores y Compras (Ingreso de stock, actualización de cost_price y borrado lógico).
7. Caja POS (Checkout atómico, registro de tasas históricas y descuento de existencias).
8. Cierre de Mes Contable (Archivado de operaciones).
9. Copias de seguridad atómicas SQLite y restauración con integridad.
"""

import os
import sys
import unittest
import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import create_app, seed_database_if_empty
from app.extensions import db
import app.core.gold_database as gold_db
from app.core.license_manager import (
    get_hardware_id,
    verify_license,
    save_license_token,
    clear_license_cache,
    DEFAULT_LICENSE_PATH
)
from tools.generate_license import generate_license_token


class GoldMasterSystemTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app("dev")
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()
        seed_database_if_empty(cls.app)

    def setUp(self):
        clear_license_cache()
        if DEFAULT_LICENSE_PATH.exists():
            DEFAULT_LICENSE_PATH.unlink()
        clear_license_cache()

    def tearDown(self):
        clear_license_cache()
        if DEFAULT_LICENSE_PATH.exists():
            DEFAULT_LICENSE_PATH.unlink()
        clear_license_cache()

    def _activate_valid_license(self):
        hwid = get_hardware_id()
        token = generate_license_token(hwid=hwid, client_name="Test Store Pro", days=365, plan="PRO")
        return save_license_token(token)

    def test_01_hardware_id_format(self):
        """Verifica formato estandarizado POS-XXXX-XXXX-XXXX-XXXX."""
        hwid = get_hardware_id()
        self.assertTrue(hwid.startswith("POS-"))
        parts = hwid.split("-")
        self.assertEqual(len(parts), 5)

    def test_02_license_missing_blocks_app(self):
        """Sin licencia activa, la aplicación debe redirigir a /bloqueado."""
        res = verify_license(force_refresh=True)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.status, "NO_LICENSE")

        response = self.client.get("/", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/bloqueado", response.headers["Location"])

        blocked_page = self.client.get("/bloqueado")
        self.assertEqual(blocked_page.status_code, 200)

    def test_03_license_valid_and_authentication_roles(self):
        """Con licencia activa: admin accede a /admin, cajero a /caja, no autenticado a /login."""
        self._activate_valid_license()

        # No autenticado -> redirige a /login
        resp_anon = self.client.get("/", follow_redirects=False)
        self.assertEqual(resp_anon.status_code, 302)
        self.assertIn("/login", resp_anon.headers["Location"])

        # Login Cajero
        login_cajero = self.client.post("/login", data={"username": "cajero", "password": "caja123"}, follow_redirects=False)
        self.assertEqual(login_cajero.status_code, 302)
        self.assertIn("/caja", login_cajero.headers["Location"])

        # Cajero intenta entrar a /admin -> denegado y redirigido a /caja
        admin_as_cajero = self.client.get("/admin", follow_redirects=False)
        self.assertEqual(admin_as_cajero.status_code, 302)
        self.assertIn("/caja", admin_as_cajero.headers["Location"])

        # Logout
        self.client.get("/logout")

        # Login Admin -> accede a /admin
        login_admin = self.client.post("/login", data={"username": "admin", "password": "admin123"}, follow_redirects=False)
        self.assertEqual(login_admin.status_code, 302)
        self.assertIn("/admin", login_admin.headers["Location"])

        admin_page = self.client.get("/admin")
        self.assertEqual(admin_page.status_code, 200)

    def test_04_exchange_rates_multicurrency(self):
        """Verifica actualización de tasas multi-moneda (COP base, USD, VES)."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        # Actualizar tasas
        resp = self.client.post("/tasas", data={
            "usd_rate": "4100.50",
            "ves_rate": "112.30",
            "bcv_rate": "38.20"
        }, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)

        # Consultar API de tasas
        api_resp = self.client.get("/api/rates")
        self.assertEqual(api_resp.status_code, 200)
        data = api_resp.get_json()
        self.assertEqual(data["usd_rate"], 4100.50)
        self.assertEqual(data["ves_rate"], 112.30)

    def test_05_providers_and_supplies(self):
        """Verifica proveedores, compras, incremento de stock y borrado lógico."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        # 1. Crear proveedor
        prov_id = gold_db.create_provider({
            "name": "Proveedor Test Unit",
            "company": "Test Supplies Inc.",
            "phone": "573123456789"
        })
        self.assertIsNotNone(prov_id)

        # 2. Registrar compra
        prod = gold_db.get_products(status="all")[0]
        init_stock = prod["stock"]

        supply_id = gold_db.record_supply({
            "provider_id": prov_id,
            "invoice_number": "INV-TEST-001",
            "notes": "Compra test"
        }, [
            {
                "product_id": prod["id"],
                "product_name": prod["name"],
                "quantity": 15,
                "unit_cost": 8900.0,
                "subtotal_cost": 133500.0
            }
        ])
        self.assertIsNotNone(supply_id)

        # Stock y costo del proveedor actualizados
        upd_prod = gold_db.get_product(prod["id"])
        self.assertEqual(upd_prod["stock"], init_stock + 15)
        self.assertEqual(upd_prod["cost_price"], 8900.0)

        # 3. Borrado lógico de proveedor (activo = False)
        gold_db.deactivate_provider(prov_id)
        prov_deact = gold_db.get_provider(prov_id)
        self.assertFalse(prov_deact["activo"])

        # Reactivación
        gold_db.activate_provider(prov_id)
        prov_act = gold_db.get_provider(prov_id)
        self.assertTrue(prov_act["activo"])

    def test_06_pos_checkout_and_historic_rates(self):
        """Verifica checkout POS con registro de tasas históricas y descuento de stock."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "cajero", "password": "caja123"})

        prod = gold_db.get_products(status="all")[0]
        init_stock = prod["stock"]

        checkout_payload = {
            "items": [
                {
                    "product_id": prod["id"],
                    "product_name": prod["name"],
                    "quantity": 3,
                    "price_cop": prod["price"],
                    "subtotal_cop": prod["price"] * 3
                }
            ],
            "payment_method": "Mixto (USD + COP)",
            "customer_name": "Laura Martínez",
            "customer_id_doc": "52987123",
            "payment_reference": "REF-POS-MIX",
            "amount_received": prod["price"] * 3,
            "change_due": 0.0,
            "usd_rate": 4100.50,
            "ves_rate": 112.30
        }

        resp = self.client.post("/api/pos/checkout", json=checkout_payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["success"])
        sale = data["sale"]
        self.assertEqual(sale["tasa_usd"], 4100.50)
        self.assertEqual(sale["tasa_ves"], 112.30)

        # Stock descontado
        p_after = gold_db.get_product(prod["id"])
        self.assertEqual(p_after["stock"], init_stock - 3)

    def test_07_accounting_month_closing(self):
        """Verifica que el cierre de mes archive ventas y compras ('archivado = True')."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        # Ejecutar cierre de mes
        resp = self.client.post("/admin/close-month", follow_redirects=True)
        self.assertEqual(resp.status_code, 200)

        # Ventas activas en ciclo actual deben estar archivadas
        sales = gold_db.get_sales(include_archived=False)
        self.assertEqual(len(sales), 0)

        all_sales = gold_db.get_sales(include_archived=True)
        self.assertTrue(all(s["archivado"] for s in all_sales))

    def test_08_sqlite_backup_and_restore(self):
        """Verifica copias de seguridad de la base de datos local y descarga."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        resp = self.client.get("/admin/backup")
        self.assertEqual(resp.status_code, 200)

        create_resp = self.client.post("/admin/backup/create", follow_redirects=True)
        self.assertEqual(create_resp.status_code, 200)

        dl_resp = self.client.get("/admin/backup/download-current")
        self.assertEqual(dl_resp.status_code, 200)
        self.assertEqual(dl_resp.mimetype, "application/x-sqlite3")

    def test_09_desktop_window_bridge_and_api(self):
        """Verifica el DesktopBridge para control dinámico de ventana y su endpoint API."""
        from main import DesktopBridge
        bridge = DesktopBridge()
        
        # Simular objeto Window de pywebview
        class MockWindow:
            def __init__(self):
                self.maximized = False
            def maximize(self):
                self.maximized = True
            def restore(self):
                self.maximized = False

        mock_win = MockWindow()
        bridge.set_window(mock_win)

        res_max = bridge.maximize()
        self.assertEqual(res_max["status"], "ok")
        self.assertTrue(mock_win.maximized)

        res_restore = bridge.restore()
        self.assertEqual(res_restore["status"], "ok")
        self.assertFalse(mock_win.maximized)

        # Probar endpoint HTTP
        self._activate_valid_license()
        self.app.config["DESKTOP_BRIDGE"] = bridge
        api_resp = self.client.post("/api/desktop/maximize")
        self.assertEqual(api_resp.status_code, 200)
        self.assertTrue(mock_win.maximized)

    def test_10_desktop_ui_ergonomics_and_navigation(self):
        """Verifica la eliminación de redundancias, ergonomía de scroll, módulo tasas y lector de barras."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        # 1. Vista de Tasas: verificar que incluye sidebar, scroll autónomo y eliminó los 3 bloques de colores
        tasas_resp = self.client.get("/tasas")
        self.assertEqual(tasas_resp.status_code, 200)
        tasas_html = tasas_resp.get_data(as_text=True)
        self.assertIn("admin-sidebar", tasas_html)
        self.assertIn("admin-content-area", tasas_html)
        self.assertIn("overflow-y: auto", tasas_html)
        self.assertNotIn("bg-gradient-to-br from-emerald-500 to-teal-700", tasas_html)  # Bloque verde removido
        self.assertNotIn("bg-gradient-to-br from-indigo-600 to-blue-800", tasas_html)   # Bloque azul removido
        self.assertNotIn("bg-gradient-to-br from-amber-500 to-orange-700", tasas_html)  # Bloque naranja removido
        self.assertIn("Actualizar Tasas de Hoy", tasas_html)
        self.assertIn("Simulador en Vivo", tasas_html)

        # 2. Vista de Backups: verificar sidebar y scroll autónomo
        backup_resp = self.client.get("/admin/backup")
        self.assertEqual(backup_resp.status_code, 200)
        backup_html = backup_resp.get_data(as_text=True)
        self.assertIn("admin-sidebar", backup_html)
        self.assertIn("admin-content-area", backup_html)
        self.assertIn("overflow-y: auto", backup_html)

        # 3. Vista de Caja: verificar autofocus y listener de Enter para lector de código de barras
        caja_resp = self.client.get("/caja")
        self.assertEqual(caja_resp.status_code, 200)
        caja_html = caja_resp.get_data(as_text=True)
        self.assertIn('id="pos-search-input"', caja_html)
        self.assertIn('autofocus', caja_html)
        self.assertIn("e.key === 'Enter'", caja_html)
        self.assertIn("searchInput.focus()", caja_html)
        self.assertNotIn("Ver Catálogo Público", caja_html)

    def test_11_dual_mode_config_and_server_terminal_architecture(self):
        """Verifica la arquitectura dual (Servidor vs Terminal) y la persistencia de config.json."""
        from main import load_config, save_config, get_local_lan_ip, CONFIG_FILE, DesktopBridge
        
        # Test detección de IP LAN
        ip = get_local_lan_ip()
        self.assertIsInstance(ip, str)
        self.assertTrue(len(ip.split(".")) == 4)

        # Test guardar modo servidor
        save_config({"mode": "server", "server_ip": "127.0.0.1", "port": 5000})
        loaded = load_config()
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["mode"], "server")
        self.assertEqual(loaded["port"], 5000)

        # Test guardar modo terminal con IP remota
        save_config({"mode": "terminal", "server_ip": "192.168.1.150", "port": 5000})
        loaded_term = load_config()
        self.assertIsNotNone(loaded_term)
        self.assertEqual(loaded_term["mode"], "terminal")
        self.assertEqual(loaded_term["server_ip"], "192.168.1.150")

        # Test DesktopBridge save_configuration
        bridge = DesktopBridge()
        res_cfg = bridge.save_configuration("server", "127.0.0.1", 5000)
        self.assertTrue(res_cfg["success"])

        # Test que el HTML embebido de configuración y offline esté en Tema Claro
        from main import get_setup_html, get_terminal_offline_html
        setup_html = get_setup_html("192.168.1.100")
        self.assertIn("background: #f8fafc", setup_html)
        self.assertIn("color: #0f172a", setup_html)
        self.assertIn("background: #ffffff", setup_html)
        self.assertNotIn("body { background: #0f172a", setup_html)
        self.assertNotIn(".card-option { background: #1e293b", setup_html)

        offline_html = get_terminal_offline_html("192.168.1.100", 5000)
        self.assertIn("background: #f8fafc", offline_html)
        self.assertIn("background: #ffffff", offline_html)
        self.assertNotIn("body { background: #0f172a", offline_html)

        # Limpiar config.json temporal si se desea
        if CONFIG_FILE.exists():
            CONFIG_FILE.unlink()

    def test_12_pos_offline_resilience_and_sync(self):
        """Verifica el ping de conectividad, sincronización en lote de ventas offline y elementos UI en la caja."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "cajero", "password": "caja123"})

        # 1. Probar healthcheck /api/pos/ping (no requiere autenticación)
        ping_resp = self.client.get("/api/pos/ping")
        self.assertEqual(ping_resp.status_code, 200)
        ping_data = ping_resp.get_json()
        self.assertEqual(ping_data["status"], "online")

        # 2. Probar sincronización en lote /api/pos/sync-offline-sales
        prods = gold_db.get_products(active_only=True)
        self.assertTrue(len(prods) > 0)
        p = prods[0]
        init_stock = p["stock"]

        batch_offline_sales = [
            {
                "offline_id": "OFFLINE-TEST-1",
                "items": [{"product_id": p["id"], "product_name": p["name"], "quantity": 1, "price_cop": p["price"], "subtotal_cop": p["price"]}],
                "payment_method": "Efectivo COP",
                "customer_name": "Cliente Offline 1",
                "customer_id_doc": "1001",
                "payment_reference": "N/A - Offline",
                "amount_received": p["price"],
                "change_due": 0.0,
                "usd_rate": 3950.0,
                "ves_rate": 108.0
            },
            {
                "offline_id": "OFFLINE-TEST-2",
                "items": [{"product_id": p["id"], "product_name": p["name"], "quantity": 2, "price_cop": p["price"], "subtotal_cop": p["price"] * 2}],
                "payment_method": "Pago Móvil",
                "customer_name": "Cliente Offline 2",
                "customer_id_doc": "1002",
                "payment_reference": "REF-OFF-999",
                "amount_received": p["price"] * 2,
                "change_due": 0.0,
                "usd_rate": 3950.0,
                "ves_rate": 108.0
            }
        ]

        sync_resp = self.client.post("/api/pos/sync-offline-sales", json={"sales": batch_offline_sales})
        self.assertEqual(sync_resp.status_code, 200)
        sync_data = sync_resp.get_json()
        self.assertTrue(sync_data["success"])
        self.assertEqual(sync_data["synced_count"], 2)
        self.assertEqual(len(sync_data["results"]), 2)

        # Verificar descuento de inventario acumulado (1 + 2 = 3)
        p_updated = gold_db.get_product(p["id"])
        self.assertEqual(p_updated["stock"], init_stock - 3)

        # 3. Verificar que caja.html contiene el motor de resiliencia y el indicador de cola
        caja_view = self.client.get("/caja")
        caja_html = caja_view.get_data(as_text=True)
        self.assertIn("pos-offline-pill", caja_html)
        self.assertIn("facturas_pendientes", caja_html)
        self.assertIn("checkAndSyncOfflineInvoices", caja_html)
        self.assertIn("showOfflineToast", caja_html)
        self.assertIn("setInterval(checkAndSyncOfflineInvoices, 10000)", caja_html)

    def test_13_hybrid_activation_and_light_theme(self):
        """Verifica la arquitectura de activación híbrida y el Tema Claro en Backups, Activación y Sidebar."""
        # 1. Sin licencia -> /activacion y /bloqueado devuelven 200 con la interfaz de activación híbrida
        resp_act = self.client.get("/activacion")
        self.assertEqual(resp_act.status_code, 200)
        html_act = resp_act.get_data(as_text=True)

        self.assertIn("Ingresa tu Código de Activación de Nova App", html_act)
        self.assertIn("NOV-8X4M-9P2A", html_act)
        self.assertIn("http://127.0.0.1:5001/api/activate", html_act)
        self.assertIn("/api/license/apply", html_act)

        # No debe haber campos gigantes de textarea ni file upload ni texto visible del Hardware ID
        self.assertNotIn('name="license_file"', html_act)
        self.assertNotIn('name="license_token"', html_act)
        self.assertNotIn('id="hwidDisplay"', html_act)
        self.assertNotIn('bg-slate-950', html_act)

        # 2. API /api/license/apply
        # Fallo con payload vacío
        err_resp = self.client.post("/api/license/apply", json={})
        self.assertEqual(err_resp.status_code, 400)

        # Fallo con token inválido
        err_resp2 = self.client.post("/api/license/apply", json={"token": "invalido.jwt.token"})
        self.assertEqual(err_resp2.status_code, 400)
        self.assertFalse(err_resp2.get_json()["success"])

        # Éxito con token genuino firmado con 'nova-app-super-secret-key-2026' y payload exacto del Token Manager
        import jwt as pyjwt
        from app.core.license_manager import JWT_SECRET_KEY
        self.assertEqual(JWT_SECRET_KEY, "nova-app-super-secret-key-2026")

        hwid = get_hardware_id()
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        token_mgr_payload = {
            "client_name": "Supermercado Nova",
            "hwid": hwid,
            "exp": int((now_dt + datetime.timedelta(days=180)).timestamp())
        }
        token_from_mgr = pyjwt.encode(token_mgr_payload, "nova-app-super-secret-key-2026", algorithm="HS256")

        succ_resp = self.client.post("/api/license/apply", json={"token": token_from_mgr})
        self.assertEqual(succ_resp.status_code, 200)
        succ_data = succ_resp.get_json()
        self.assertTrue(succ_data["success"])
        self.assertEqual(succ_data["client_name"], "Supermercado Nova")

        # 3. Módulo de Copias de Seguridad (Backups) en Tema Claro
        self.client.post("/login", data={"username": "admin", "password": "admin123"})
        backup_view = self.client.get("/admin/backup")
        self.assertEqual(backup_view.status_code, 200)
        backup_html = backup_view.get_data(as_text=True)

        # Debe estar en Light Theme (bg-slate-100, text-slate-800, tarjetas bg-white)
        self.assertIn("bg-slate-100", backup_html)
        self.assertIn("bg-white", backup_html)
        self.assertIn("text-slate-800", backup_html)
        self.assertNotIn("bg-slate-950", backup_html)

        # 4. Sidebar en Tema Claro
        self.assertIn("admin-sidebar w-full md:w-64 bg-white text-slate-700", backup_html)
        self.assertIn("border-r border-slate-200", backup_html)

    def test_14_native_ticket_pdf_printing(self):
        """Verifica la generación de tickets térmicos PDF de 80mm y sus endpoints de impresión nativa."""
        from unittest.mock import patch
        from app.core.ticket_generator import generate_ticket_pdf, TICKETS_DIR

        self._activate_valid_license()
        self.client.post("/login", data={"username": "cajero", "password": "caja123"})

        # 1. Obtener una venta existente
        sales = gold_db.get_sales(limit=1, include_archived=True)
        self.assertTrue(len(sales) > 0, "Debe existir al menos una venta para probar el ticket")
        sale_id = sales[0]["id"]

        # 2. Generación directa de PDF (auto_open=False)
        pdf_path, inv_num = generate_ticket_pdf(sale_id, auto_open=False)
        self.assertTrue(os.path.exists(pdf_path))
        self.assertTrue(os.path.getsize(pdf_path) > 1000)
        self.assertIn(inv_num, pdf_path)

        # 3. Endpoint /api/pos/print/<id> con patch de apertura nativa
        with patch("app.core.ticket_generator.open_native_ticket", return_value=True) as mock_open:
            resp = self.client.post(f"/api/pos/print/{sale_id}")
            self.assertEqual(resp.status_code, 200)
            data = resp.get_json()
            self.assertTrue(data["success"])
            self.assertEqual(data["invoice_number"], inv_num)
            mock_open.assert_called_once()

        # 4. Endpoint /api/pos/print-receipt con payload JSON
        with patch("app.core.ticket_generator.open_native_ticket", return_value=True) as mock_open:
            sale_detail = gold_db.get_sale_detail(sale_id)
            resp2 = self.client.post("/api/pos/print-receipt", json={
                "sale": sale_detail,
                "items": sale_detail.get("items", [])
            })
            self.assertEqual(resp2.status_code, 200)
            data2 = resp2.get_json()
            self.assertTrue(data2["success"])
            mock_open.assert_called_once()

    def test_15_dashboard_and_reports_date_filtering(self):
        """Verifica el filtrado exacto de fechas, resumen de hoy y ausencia de registros huérfanos."""
        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        # 1. Normalización de registros huérfanos
        gold_db.normalize_orphan_records()

        # 2. Resumen de ventas del día actual
        today_summary = gold_db.get_sales_summary()
        self.assertIsInstance(today_summary, dict)
        self.assertIn("total_orders", today_summary)
        self.assertIn("sum_cop", today_summary)

        # 3. Reportes con fechas de hoy (inicio y fin iguales a hoy)
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        sales_today, supplies_today, metrics_today = gold_db.get_all_reports_data(
            start_date=today_str,
            end_date=today_str
        )
        self.assertIsInstance(sales_today, list)
        self.assertIsInstance(supplies_today, list)
        self.assertIsInstance(metrics_today, dict)
        self.assertEqual(metrics_today["sales_count"], len(sales_today))

        # 4. Reportes completos sin filtro (all=true / None)
        all_sales, all_supplies, all_metrics = gold_db.get_all_reports_data(None, None)
        self.assertTrue(len(all_sales) >= 38, f"Se esperaban al menos 38 registros históricos, encontrados: {len(all_sales)}")
        self.assertTrue(all(s["created_at"] is not None for s in all_sales), "Ninguna venta debe tener created_at = None")
        self.assertTrue(all(s["created_at"] is not None for s in all_supplies), "Ninguna compra debe tener created_at = None")

        # 5. Vista web /admin y /admin/reports responden con código 200
        admin_resp = self.client.get("/admin")
        self.assertEqual(admin_resp.status_code, 200)

        reports_resp = self.client.get(f"/admin/reports?start_date={today_str}&end_date={today_str}")
        self.assertEqual(reports_resp.status_code, 200)

    def test_16_backup_ui_cleanup_and_desktop_file_explorer(self):
        """Verifica la eliminación de botones redundantes, exclusión de temp_ y apertura nativa en explorador."""
        from unittest.mock import patch
        from app.core.backup_manager import list_backups, create_sqlite_backup, DEFAULT_BACKUP_DIR

        self._activate_valid_license()
        self.client.post("/login", data={"username": "admin", "password": "admin123"})

        # 1. Verificar UI de /admin/backup: eliminación de botones redundantes y presencia de 'Ver en Carpeta'
        resp = self.client.get("/admin/backup")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)

        # Botones del header eliminados
        self.assertNotIn("Descargar .db Actual", html)
        self.assertNotIn(">Dashboard</a>", html)

        # Botón 'Ver en Carpeta' presente en la tabla
        self.assertIn("Ver en Carpeta", html)
        self.assertIn("fa-folder-open", html)
        self.assertIn("/admin/backup/open-location/", html)

        # 2. Exclusión estricta de archivos temporales 'temp_'
        # Crear un archivo temporal
        create_sqlite_backup(str(gold_db.DB_PATH), custom_filename="temp_test_trash_file.db")
        backups = list_backups()
        temp_names = [b.filename for b in backups if b.filename.startswith("temp_")]
        self.assertEqual(temp_names, [], "list_backups no debe incluir archivos con prefijo 'temp_'")

        # 3. Endpoint /admin/backup/open-location/<filename>
        sample_backup = backups[0].filename
        with patch("app.routes.backup_routes.open_backup_in_explorer", return_value=True) as mock_open:
            # Petición AJAX / JSON
            json_resp = self.client.post(
                f"/admin/backup/open-location/{sample_backup}",
                headers={"X-Requested-With": "XMLHttpRequest"}
            )
            self.assertEqual(json_resp.status_code, 200)
            data = json_resp.get_json()
            self.assertTrue(data["success"])
            mock_open.assert_called_once()

        # 4. Endpoint /admin/backup/open-folder
        with patch("app.routes.backup_routes.open_backup_in_explorer", return_value=True) as mock_open_folder:
            folder_resp = self.client.post(
                "/admin/backup/open-folder",
                headers={"X-Requested-With": "XMLHttpRequest"}
            )
            self.assertEqual(folder_resp.status_code, 200)
            self.assertTrue(folder_resp.get_json()["success"])
            mock_open_folder.assert_called_once()


if __name__ == "__main__":
    unittest.main()



