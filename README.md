# Nova App — ERP & Punto de Venta (POS) de Escritorio

Sistema integral de gestión comercial, inventario, proveedores, compras, tasas multimoneda y punto de venta (**POS**) diseñado para operar en **Windows como aplicación nativa de escritorio** (`PyWebView` + `Flask` + `SQLite`) con soporte de red local (**LAN**) y resiliencia ante caídas de red.

---

## Arquitectura y Modos de Operación

Al iniciar por primera vez (sin `config.json`), la aplicación abre un asistente nativo de configuración con tres perfiles:

1. **Modo Equipo Único (`standalone`)**
   - Levanta el servidor local estrictamente en `127.0.0.1:5000`, bloqueando físicamente conexiones externas desde la red local.
2. **Modo Servidor Principal (`server`)**
   - Levanta Flask + SQLite (modo `WAL`) en `0.0.0.0:5000` y muestra la IP LAN detectada para que cajas secundarias se conecten en red local.
3. **Modo Terminal de Caja (`terminal`)**
   - No levanta servidor ni base de datos local; abre la ventana nativa apuntando directamente a `http://<IP_SERVIDOR>:5000/login` e incluye pantalla automática de reconexión si el servidor no responde.

> Desde el login de escritorio o desde **Configuración > Mantenimiento** es posible reabrir el asistente en caliente (`window.pywebview.api.reconfigure()`) para cambiar de modo sin editar archivos manualmente.

---

## Módulos Principales

- **Seguridad y Roles (`app/core/auth.py`, `app/models/user.py`)**
  - Autenticación por sesión con contraseñas cifradas (`Werkzeug`) y control de acceso por roles (`admin` y `cajero`).
  - Credenciales iniciales creadas automáticamente al inicializar la base de datos:
    - Administrador: `admin` / `admin123`
    - Cajero: `cajero` / `caja123`
- **Punto de Venta / Caja (`app/routes/pos_routes.py`, `app/templates/caja.html`)**
  - Optimizado para lectores/pistolas de código de barras (`autofocus`, captura de `Enter` y retorno inmediato de foco).
  - Pago mixto (COP / USD / VES), confirmación en dos pasos y almacenamiento histórico de las tasas de cambio en cada factura.
  - **Resiliencia Offline:** Si falla la conexión al facturar en una terminal, guarda la factura en `localStorage` (`facturas_pendientes`) y la sincroniza automáticamente cuando vuelve la red.
  - **Tickets PDF Nativos (`app/core/ticket_generator.py`):** Generación de comprobantes con `ReportLab` y apertura nativa sin depender del diálogo de impresión del navegador.
- **Tasas de Cambio Multimoneda (`app/routes/rate_routes.py`)**
  - Moneda base **COP** con conversión histórica y diaria para **USD**, **VES** y tasa referencial **BCV**.
- **Proveedores, Compras e Inventario (`app/routes/admin_routes.py`, `app/core/gold_database.py`)**
  - Borrado lógico de proveedores (`activo`), registro de facturas de compra, actualización automática de existencias (`stock`) y costo (`cost_price`), reportes contables y cierre de mes.
- **Copias de Seguridad SQLite (`app/core/backup_manager.py`, `app/routes/backup_routes.py`)**
  - Respaldos atómicos en caliente con `sqlite3.backup()`, verificación `PRAGMA integrity_check` antes de restaurar, respaldo preventivo automático y apertura directa de carpeta en el Explorador de Windows.
- **Licenciamiento y Hardware Binding (`app/core/license_manager.py`, `app/routes/license_routes.py`)**
  - Vinculación de licencia mediante Hardware ID (`MachineGuid` de Windows + UUID de placa base + MAC hash `POS-XXXX-XXXX-XXXX-XXXX`) y tokens JWT (`HS256` / `RS256`).

---

## Estructura del Proyecto

```text
SistemaLocal/
├── main.py                  # Punto de entrada PyWebView, puente JS-Python y gestor de modos
├── build_exe.py             # Script automatizado de compilación con PyInstaller
├── NovaApp.spec             # Especificación de PyInstaller
├── installer.iss            # Script de Inno Setup 6 para generar Setup_NovaApp.exe
├── eula.txt                 # Acuerdo de Licencia de Usuario Final (EULA)
├── requirements.txt         # Dependencias Python
├── app/
│   ├── __init__.py          # Application Factory, rutas frozen y verificación de licencia
│   ├── config.py            # Rutas persistentes (exe dir) vs empaquetadas (_MEIPASS)
│   ├── core/                # Auth, SQLite manager, backups, licencias y generador PDF
│   ├── models/              # Modelos SQLAlchemy (User, Product, Provider, Supply, Sale, Rate)
│   ├── routes/              # Blueprints (auth, pos, rate, admin, backup, license, api)
│   ├── static/              # CSS, JS (app.js, pwa-handler.js), íconos
│   └── templates/           # Vistas HTML en tema claro (Jinja2 + Tailwind)
├── migrations/              # Historial Alembic
├── tests/
│   └── test_system.py       # Suite de 16 pruebas integrales automatizadas
└── tools/
    ├── generate_license.py  # Utilidad CLI para generar licencias locales de prueba
    └── public_key.pem       # Clave pública RSA para validación asimétrica
```

---

## Ejecución y Prueba Local (Desarrollo / Evaluación)

### 1. Instalar dependencias
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Ejecutar la suite de pruebas (16 tests)
```powershell
.\venv\Scripts\python.exe -m unittest discover tests -v
```
Cubre: formato de Hardware ID, bloqueo sin licencia, roles `admin`/`cajero`, tasas multimoneda, proveedores y stock, checkout POS con tasas históricas, cierre de mes, backups/restauración SQLite, puente PyWebView, arquitectura servidor/terminal, cola offline POS, activación híbrida, generación de PDF y filtrado de fechas en reportes.

### 3. Generar una licencia local de prueba (si deseas probar la UI en vivo)
```powershell
.\venv\Scripts\python.exe tools\generate_license.py --current-hwid --client "Evaluacion Demo" --days 30
```
Esto crea `license.key` en la raíz vinculado al Hardware ID de tu equipo para desbloquear el login sin requerir el servidor remoto de licencias.

### 4. Iniciar la aplicación
- **Ventana nativa de escritorio (PyWebView):**
  ```powershell
  .\venv\Scripts\python.exe main.py
  ```
- **O directamente en el navegador en modo local:**
  ```powershell
  .\venv\Scripts\python.exe main.py --mode standalone --browser
  ```

---

## Compilación y Creación del Instalador Windows (`.exe`)

1. **Compilar el ejecutable portable limpio con PyInstaller:**
   ```powershell
   .\venv\Scripts\python.exe build_exe.py
   ```
   Genera `dist\NovaApp\NovaApp.exe` (excluyendo configuraciones, bases de datos y licencias temporales).

2. **Generar el instalador comercial con Inno Setup 6:**
   ```powershell
   & "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
   ```
   Genera `installer_output\Setup_NovaApp.exe` con pantalla de aceptación de EULA (`eula.txt`), permisos `users-full` para SQLite y accesos directos.
