# Sistema ERP & Punto de Venta (POS) de Escritorio On-Premise
### Versión Gold Master (Arquitectura Nativa Local con PyWebView y Multimoneda)

Sistema integral de gestión comercial, inventario, punto de venta multimoneda, proveedores, compras y facturación contable para negocios locales. Diseñado bajo una arquitectura de escritorio **On-Premise (cero configuración externa)** con base de datos SQLite y ventana nativa con controles estándar del sistema operativo.

---

## 🖥️ 1. Ventana Nativa PyWebView (Controles Estándar de Windows)

En [`main.py`](file:///c:/Users/lekke/Documents/SistemaLocal/main.py) se configuraron los parámetros de ventana nativa:
```python
window = webview.create_window(
    title="Sistema ERP & Punto de Venta Local",
    url=server_url,
    fullscreen=False,   # No bloquea pantalla completa estricta
    frameless=False,    # Muestra los bordes y la barra de título nativa
    maximized=True,     # Inicia maximizada en el monitor
    resizable=True,     # Permite redimensionar normalmente
    confirm_close=True
)
```
- **Controles nativos restaurados:** Botones de Minimizar, Maximizar y Cerrar propios de Windows visibles y operativos.
- Al cerrar la ventana, el proceso del servidor Flask en segundo plano se detiene de forma limpia y ordenada.

---

## 🏛️ 2. Módulos de Lógica de Negocio "Gold Master"

### A) Gestión de Roles y Seguridad (`users`)
- **Roles:** `admin` (acceso total) y `cajero` (acceso a POS y consulta de tasas).
- **Control de Acceso:** Decoradores `@login_required` y `@admin_required` en [`app/core/auth.py`](file:///c:/Users/lekke/Documents/SistemaLocal/app/core/auth.py).
- **Rutas Protegidas:** Los cajeros que intenten ingresar a rutas de administración (`/admin`, `/admin/backup`, etc.) son denegados y redirigidos inmediatamente a `/caja`.
- **Credenciales Predeterminadas:**
  - **Administrador:** `admin` / `admin123`
  - **Cajero:** `cajero` / `caja123`

### B) Tasas de Cambio Multimoneda (`exchange_rates`)
- **Moneda Base:** Pesos Colombianos (**COP**).
- **Monedas Manuales del Día:**
  - Dólar (**USD**): Cuántos COP equivalen a 1 USD (ej. 3.800 COP).
  - Bolívar Calle (**VES**): Cuántos COP equivalen a 1 VES (ej. 105,55 COP).
  - Referencia BCV (**VES oficial**): Tasa informativa referencial.
- **Ruta `/tasas`:** Panel diario para registrar y ajustar las tasas de la jornada.
- **Filtros Jinja Globales:** Formateo en tiempo real (`format_cop`, `format_usd`, `format_ves`, `format_number`, `format_rate`).

### C) Proveedores y Compras (`providers`, `supplies`, `supply_items`)
- **Proveedores:** Tabla `providers` con **borrado lógico** (`activo = False`). Los proveedores desactivados no se eliminan físicamente y pueden reactivarse en cualquier momento.
- **Ingreso de Mercancía (Compras):**
  - Registro de facturas de compra (`supplies`) con número de factura, notas y soporte de comprobante/foto en base64.
  - Al ingresar productos en la compra, el sistema **incrementa automáticamente las existencias (`stock`)** y actualiza el **costo del proveedor (`cost_price`)** en la tabla de productos.

### D) Caja y Terminal Punto de Venta (POS) (`sales`, `sale_items`)
- **Ruta `/caja`:** Interfaz táctil y de teclado de alto rendimiento.
- **Scanner:** Búsqueda rápida por código de barras (`codigo_barras`) o nombre.
- **Confirmación en Dos Pasos (Modal Antifraude):** Verifica el total en COP, USD y VES, y exige datos del cliente (nombre, cédula, referencia bancaria) si el pago es digital (Bancolombia, Pago Móvil, Binance).
- **Facturación y Pago Mixto (Split Payment):** Modal para combinar cobros en USD, VES y COP con cálculo dinámico del saldo y cambio/vuelto en tiempo real.
- **Tasas Históricas en la Factura:** Cada factura de venta guarda permanentemente en la base de datos `usd_rate`, `ves_rate`, `tasa_usd`, `tasa_ves` y `bcv_rate` correspondientes al momento exacto de la transacción para auditoría contable.
- **Cierre de Mes Contable:** Endpoint `/admin/close-month` que archiva todas las facturas de venta y compra del ciclo (`archivado = True`).
- **Reportes Contables:** `/admin/reports` con filtros de fecha, métricas de ingresos por moneda y balance contable.

---

## 🔒 3. Sistema de Licencias y Enlace de Hardware (Hardware Binding)

- **Identificador de Hardware:** Hashing criptográfico del `MachineGuid` de Windows, UUID de la placa base (CIM) y MAC address (`POS-XXXX-XXXX-XXXX-XXXX`).
- **Firma Asimétrica RSA-256:** Las licencias se firman con la clave privada del proveedor (`tools/private_key.pem`) y se verifican en el cliente con la clave pública embebida (`tools/public_key.pem`).
- **Bloqueo:** Si la licencia expira, no existe o el HWID no coincide, se redirige a `/bloqueado` mostrando el Hardware ID y permitiendo cargar o pegar la nueva licencia en 1 clic.

---

## 💾 4. Copias de Seguridad y Restauración SQLite

- **Panel:** `/admin/backup`
- **Backups Atómicos en Caliente:** Utiliza `sqlite3.backup()` nativo para respaldar el archivo `database.db` sin bloquear lecturas ni escrituras concurrentes.
- **Restauración Segura:** Valida `PRAGMA integrity_check` antes de restaurar y crea automáticamente un respaldo de emergencia preventivo (`pre_restore_safety_TIMESTAMP.db`).

---

## 🚀 Ejecución

### Levantar la Aplicación de Escritorio
```powershell
.\venv\Scripts\python main.py
```

### Ejecutar Suite de Pruebas Unitarias
```powershell
.\venv\Scripts\python -m unittest tests/test_system.py
```
> Resultado: **8 pruebas pasando al 100% (Hardware ID, Licencias, Autenticación de Roles, Tasas Multimoneda, Proveedores/Stock, POS con Tasas Históricas, Cierre de Mes Contable y Backups).**
