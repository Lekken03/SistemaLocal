"""
Punto de Entrada Principal (Desktop App Entrypoint).
Arquitectura Dual:
1. MODO SERVIDOR: Levanta Flask en 0.0.0.0 (accesible en la red LAN), inicializa SQLite,
   valida la licencia por hardware binding y abre la ventana nativa PyWebView en http://127.0.0.1:5000.
2. MODO TERMINAL: No levanta Flask ni SQLite local. Lee la IP del Servidor guardada en config.json
   y abre la ventana nativa de PyWebView conectándose a http://<IP_GUARDADA>:5000/login.
"""

import sys
import json
import time
import socket
import threading
import argparse
import webbrowser
from urllib.request import urlopen, Request
from pathlib import Path

# Rutas estándar de PyInstaller para entornos de escritorio
if getattr(sys, "frozen", False):
    # Directorio persistente donde vive el .exe real (NUNCA en _MEIPASS)
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
    # Directorio de recursos empaquetados por PyInstaller (read-only)
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", DATA_DIR)).resolve()
else:
    DATA_DIR = Path(__file__).resolve().parent
    BUNDLE_DIR = DATA_DIR

BASE_DIR = DATA_DIR

# Asegurar importación de módulos del proyecto (bundle primero, luego datos)
sys.path.insert(0, str(BUNDLE_DIR))
sys.path.insert(0, str(DATA_DIR))

CONFIG_FILE = DATA_DIR / "config.json"

from app import create_app, seed_database_if_empty
from werkzeug.serving import make_server


def get_local_lan_ip() -> str:
    """Detecta la dirección IP de este equipo en la red local (LAN)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def load_config() -> dict | None:
    """Carga la configuración de modo de operación desde config.json si existe."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "mode" in data:
                    return data
        except Exception as e:
            print(f"[!] Error leyendo {CONFIG_FILE}: {e}")
    return None


def save_config(config_data: dict):
    """Guarda la configuración seleccionada en config.json."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config_data, f, indent=4)
    print(f"[*] Configuración guardada en {CONFIG_FILE}: {config_data}")


class ServerThread(threading.Thread):
    """Hilo secundario para ejecutar el servidor Flask WSGI de forma no bloqueante."""
    def __init__(self, app, host="0.0.0.0", port=5000):
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self.server = make_server(self.host, self.port, app, threaded=True)

    def run(self):
        self.server.serve_forever()

    def shutdown(self):
        self.server.shutdown()
        self.server.server_close()


def find_free_port(preferred_port=5000) -> int:
    """Verifica si el puerto preferido está libre; de lo contrario busca uno disponible."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred_port)) != 0:
            return preferred_port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for_server(url: str, timeout_seconds: float = 6.0) -> bool:
    """Espera a que un servidor HTTP responda antes de desplegar la ventana nativa."""
    start_time = time.time()
    while time.time() - start_time < timeout_seconds:
        try:
            req = Request(url, headers={"User-Agent": "Nova-App-Prober"})
            with urlopen(req, timeout=0.8) as response:
                if response.status in (200, 302, 401, 403):
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def get_setup_html(detected_ip: str) -> str:
    """Genera la interfaz HTML embebida nativa para la selección inicial de modo (Tema Claro)."""
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Configuración de Modo - Nova ERP & POS</title>
  <style>
    :root, html, body {{ color-scheme: light !important; }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    body {{ background: #f8fafc !important; color: #0f172a !important; padding: 24px; min-height: 100vh; display: flex; flex-direction: column; justify-content: center; -webkit-font-smoothing: antialiased; }}
    .container {{ max-width: 540px; margin: 0 auto; width: 100%; }}
    .header {{ text-align: center; margin-bottom: 24px; }}
    .logo-badge {{ display: inline-flex; align-items: center; justify-content: center; width: 56px; height: 56px; background: #4f46e5; border-radius: 16px; margin-bottom: 12px; box-shadow: 0 10px 25px -5px rgba(79, 70, 229, 0.35); }}
    h1 {{ font-size: 22px; font-weight: 800; color: #0f172a !important; letter-spacing: -0.5px; margin-bottom: 6px; }}
    p.subtitle {{ font-size: 13px; color: #64748b !important; line-height: 1.4; font-weight: 500; }}
    
    .card-option {{ background: #ffffff; border: 2px solid #e2e8f0; border-radius: 18px; padding: 18px 20px; margin-bottom: 14px; cursor: pointer; transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1); position: relative; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04); }}
    .card-option:hover {{ border-color: #cbd5e1; background: #fdfdfe; transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05); }}
    .card-option.selected {{ border-color: #4f46e5; background: #ffffff; box-shadow: 0 0 0 1px #4f46e5, 0 8px 24px -4px rgba(79, 70, 229, 0.12); }}
    
    .card-header {{ display: flex; align-items: flex-start; gap: 14px; }}
    input[type="radio"] {{ margin-top: 3px; accent-color: #4f46e5; width: 18px; height: 18px; cursor: pointer; }}
    .card-title {{ font-size: 15px; font-weight: 800; color: #0f172a; }}
    .card-desc {{ font-size: 12.5px; color: #64748b; margin-top: 5px; line-height: 1.45; }}
    .card-desc strong {{ color: #334155; font-weight: 700; }}
    
    .ip-badge {{ display: inline-block; background: #f1f5f9; border: 1px solid #cbd5e1; color: #0284c7; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 11.5px; font-weight: 700; padding: 5px 10px; border-radius: 8px; margin-top: 10px; }}
    .ip-badge-green {{ display: inline-block; background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 11.5px; font-weight: 700; padding: 5px 10px; border-radius: 8px; margin-top: 10px; }}
    
    .terminal-fields {{ margin-top: 14px; padding-top: 14px; border-top: 1px solid #e2e8f0; display: none; }}
    .form-group {{ margin-bottom: 10px; }}
    label {{ display: block; font-size: 11px; font-weight: 800; color: #475569; text-transform: uppercase; margin-bottom: 6px; letter-spacing: 0.5px; }}
    .input-row {{ display: flex; gap: 8px; }}
    input[type="text"], input[type="number"] {{ background: #f8fafc; border: 1.5px solid #cbd5e1; color: #0f172a; padding: 10px 14px; border-radius: 12px; font-size: 13px; font-weight: 600; width: 100%; transition: all 0.15s; }}
    input:focus {{ outline: none; border-color: #4f46e5; background: #ffffff; box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.15); }}
    
    .btn-test {{ background: #e2e8f0; color: #1e293b; border: none; padding: 10px 16px; border-radius: 12px; font-size: 12px; font-weight: 700; cursor: pointer; white-space: nowrap; transition: background 0.15s; }}
    .btn-test:hover {{ background: #cbd5e1; }}
    
    .btn-submit {{ width: 100%; background: #4f46e5; color: #ffffff; border: none; padding: 14px 20px; border-radius: 14px; font-size: 14px; font-weight: 800; cursor: pointer; transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1); margin-top: 12px; box-shadow: 0 6px 16px rgba(79, 70, 229, 0.3); }}
    .btn-submit:hover {{ background: #4338ca; transform: translateY(-1px); box-shadow: 0 8px 22px rgba(79, 70, 229, 0.4); }}
    .btn-submit:disabled {{ background: #94a3b8; cursor: not-allowed; opacity: 0.7; transform: none; box-shadow: none; }}
    
    .status-msg {{ font-size: 12px; font-weight: 600; margin-top: 8px; padding: 8px 12px; border-radius: 10px; display: none; }}
    .status-ok {{ background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }}
    .status-err {{ background: #fff1f2; border: 1px solid #fecdd3; color: #9f1239; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="logo-badge">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect>
          <line x1="8" y1="21" x2="16" y2="21"></line>
          <line x1="12" y1="17" x2="12" y2="21"></line>
        </svg>
      </div>
      <h1>Nova ERP & Punto de Venta</h1>
      <p class="subtitle">Selecciona el modo de operación de esta computadora en el comercio:</p>
    </div>

    <!-- Opción 1: MODO EQUIPO ÚNICO -->
    <div class="card-option selected" id="card-standalone" onclick="selectMode('standalone')">
      <div class="card-header">
        <input type="radio" name="mode" id="radio-standalone" value="standalone" checked>
        <div>
          <div class="card-title">💻 Modo Equipo Único (Solo esta computadora)</div>
          <div class="card-desc">
            Ideal para comercios con <strong>una sola computadora</strong>. Levanta el sistema y la base de datos localmente restringido a <strong>127.0.0.1</strong>, bloqueando físicamente accesos externos por red local para máxima seguridad y privacidad.
          </div>
          <div class="ip-badge-green">🔒 Conexiones de red local bloqueadas (127.0.0.1 - Máxima Seguridad)</div>
        </div>
      </div>
    </div>

    <!-- Opción 2: MODO SERVIDOR PRINCIPAL -->
    <div class="card-option" id="card-server" onclick="selectMode('server')">
      <div class="card-header">
        <input type="radio" name="mode" id="radio-server" value="server">
        <div>
          <div class="card-title">🖥️ Modo Servidor Principal (Caja Principal en Red)</div>
          <div class="card-desc">
            Este equipo almacena la base de datos local SQLite, administra inventarios y levanta el servidor en <strong>0.0.0.0</strong> para que otras cajas secundarias se conecten por red local (LAN).
          </div>
          <div class="ip-badge">📍 IP detectada en tu red local: <strong>{detected_ip}:5000</strong></div>
        </div>
      </div>
    </div>

    <!-- Opción 3: MODO TERMINAL -->
    <div class="card-option" id="card-terminal" onclick="selectMode('terminal')">
      <div class="card-header">
        <input type="radio" name="mode" id="radio-terminal" value="terminal">
        <div>
          <div class="card-title">🛒 Modo Terminal (Caja Secundaria / Cajero en Red)</div>
          <div class="card-desc">
            Este equipo <strong>NO</strong> ejecuta base de datos local. Abre directamente la terminal nativa conectándose a la Caja Principal a través de la red local (LAN).
          </div>
        </div>
      </div>

      <div class="terminal-fields" id="terminal-fields">
        <div class="form-group">
          <label>Dirección IP de la Caja Principal (Servidor):</label>
          <div class="input-row">
            <input type="text" id="server_ip" placeholder="Ej: {detected_ip}" value="{detected_ip}">
            <button type="button" class="btn-test" id="btn-test-conn" onclick="testConnection(event)">Probar Conexión</button>
          </div>
        </div>
        <div id="test-status" class="status-msg"></div>
      </div>
    </div>

    <button type="button" id="btn-save" class="btn-submit" onclick="submitConfiguration()">
      Guardar Configuración y Arrancar Sistema →
    </button>
  </div>

  <script>
    let currentMode = 'standalone';

    function selectMode(mode) {{
      currentMode = mode;
      document.getElementById('radio-' + mode).checked = true;
      document.getElementById('card-standalone').classList.toggle('selected', mode === 'standalone');
      document.getElementById('card-server').classList.toggle('selected', mode === 'server');
      document.getElementById('card-terminal').classList.toggle('selected', mode === 'terminal');
      document.getElementById('terminal-fields').style.display = (mode === 'terminal') ? 'block' : 'none';
      if (mode === 'terminal') {{
        setTimeout(() => document.getElementById('server_ip').focus(), 100);
      }}
    }}

    async function testConnection(e) {{
      if (e) e.stopPropagation();
      const ip = document.getElementById('server_ip').value.trim();
      const statusEl = document.getElementById('test-status');
      const testBtn = document.getElementById('btn-test-conn');

      if (!ip) {{
        statusEl.className = 'status-msg status-err';
        statusEl.textContent = '❌ Ingrese la dirección IP del servidor';
        statusEl.style.display = 'block';
        return;
      }}

      statusEl.className = 'status-msg';
      statusEl.textContent = '⏳ Probando conexión con http://' + ip + ':5000...';
      statusEl.style.display = 'block';
      testBtn.disabled = true;

      try {{
        if (window.pywebview && window.pywebview.api && window.pywebview.api.test_connection) {{
          const res = await window.pywebview.api.test_connection(ip, 5000);
          if (res.success) {{
            statusEl.className = 'status-msg status-ok';
            statusEl.textContent = '✅ Conexión exitosa con el Servidor Nova (' + res.service + ')';
          }} else {{
            statusEl.className = 'status-msg status-err';
            statusEl.textContent = '❌ No se pudo conectar: ' + res.error;
          }}
        }} else {{
          // Fallback fetch
          const res = await fetch('http://' + ip + ':5000/api/pos/ping', {{ signal: AbortSignal.timeout(3000) }});
          if (res.ok) {{
            statusEl.className = 'status-msg status-ok';
            statusEl.textContent = '✅ Servidor alcanzado exitosamente';
          }} else {{
            statusEl.className = 'status-msg status-err';
            statusEl.textContent = '❌ El servidor respondió con error: ' + res.status;
          }}
        }}
      }} catch (err) {{
        statusEl.className = 'status-msg status-err';
        statusEl.textContent = '❌ Error de red: Asegúrate de que el servidor esté encendido en ' + ip;
      }} finally {{
        testBtn.disabled = false;
      }}
    }}

    async function submitConfiguration() {{
      const btn = document.getElementById('btn-save');
      btn.disabled = true;
      btn.textContent = 'Iniciando sistema...';

      let ip = '127.0.0.1';
      if (currentMode === 'terminal') {{
        ip = document.getElementById('server_ip').value.trim();
        if (!ip) {{
          alert('Por favor ingrese la IP de la Caja Principal.');
          btn.disabled = false;
          btn.textContent = 'Guardar Configuración y Arrancar Sistema →';
          return;
        }}
      }}

      try {{
        if (window.pywebview && window.pywebview.api && window.pywebview.api.save_configuration) {{
          const result = await window.pywebview.api.save_configuration(currentMode, ip, 5000);
          if (!result.success) {{
            alert('Error: ' + result.message);
            btn.disabled = false;
            btn.textContent = 'Guardar Configuración y Arrancar Sistema →';
          }}
        }} else {{
          alert('Configuración guardada en modo ' + currentMode);
        }}
      }} catch (e) {{
        alert('Error al guardar: ' + e.message);
        btn.disabled = false;
        btn.textContent = 'Guardar Configuración y Arrancar Sistema →';
      }}
    }}
  </script>
</body>
</html>
"""


def get_terminal_offline_html(server_ip: str, port: int) -> str:
    """Pantalla nativa amigable en terminal cuando el servidor está inaccesible (Tema Claro)."""
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Conectando al Servidor - Nova POS</title>
  <style>
    :root, html, body {{ color-scheme: light !important; }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
    body {{ background: #f8fafc !important; color: #0f172a !important; padding: 30px; display: flex; align-items: center; justify-content: center; min-height: 100vh; text-align: center; -webkit-font-smoothing: antialiased; }}
    .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 24px; padding: 36px 32px; max-width: 480px; box-shadow: 0 20px 40px -15px rgba(0,0,0,0.07); }}
    .icon {{ font-size: 44px; margin-bottom: 16px; color: #d97706; }}
    h2 {{ font-size: 20px; font-weight: 800; color: #0f172a; margin-bottom: 8px; }}
    p {{ font-size: 13px; color: #64748b; line-height: 1.5; margin-bottom: 20px; }}
    .target-ip {{ background: #f1f5f9; color: #0284c7; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 13px; font-weight: 700; padding: 8px 16px; border-radius: 10px; display: inline-block; margin-bottom: 24px; border: 1px solid #cbd5e1; }}
    .btn-row {{ display: flex; gap: 10px; justify-content: center; }}
    button {{ padding: 12px 20px; border-radius: 12px; font-size: 13px; font-weight: 700; cursor: pointer; border: none; transition: 0.15s; }}
    .btn-retry {{ background: #4f46e5; color: white; box-shadow: 0 4px 12px rgba(79, 70, 229, 0.25); }}
    .btn-retry:hover {{ background: #4338ca; }}
    .btn-config {{ background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }}
    .btn-config:hover {{ background: #e2e8f0; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="icon">⚠️</div>
    <h2>Esperando al Servidor Principal</h2>
    <p>Esta terminal de caja está configurada para conectarse a la Caja Principal en la red local:</p>
    <div class="target-ip">http://{server_ip}:{port}</div>
    <p>Verifique que el equipo servidor esté encendido y conectado a la misma red WiFi o cableada.</p>
    <div class="btn-row">
      <button class="btn-retry" onclick="retryConnection()">Reintentar Conexión</button>
      <button class="btn-config" onclick="reconfigure()">Cambiar IP del Servidor</button>
    </div>
  </div>
  <script>
    function retryConnection() {{
      window.location.reload();
    }}
    function reconfigure() {{
      if (window.pywebview && window.pywebview.api && window.pywebview.api.reconfigure) {{
        window.pywebview.api.reconfigure();
      }}
    }}
    // Auto-reintento cada 5 segundos
    setTimeout(retryConnection, 5000);
  </script>
</body>
</html>"""


class DesktopBridge:
    """Puente JS-Python expuesto vía pywebview.api para control nativo de ventana y configuración."""
    def __init__(self):
        self._window = None
        self._app = None
        self._server_thread = None

    def set_window(self, window):
        self._window = window

    def set_runtime(self, app, server_thread):
        self._app = app
        self._server_thread = server_thread

    def maximize(self):
        """Maximiza la ventana nativa de escritorio."""
        if self._window:
            try:
                self._window.maximize()
                return {"status": "ok", "maximized": True}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Ventana no disponible"}

    def restore(self):
        """Restaura la ventana a dimensiones normales."""
        if self._window:
            try:
                self._window.restore()
                return {"status": "ok", "maximized": False}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Ventana no disponible"}

    def toggle_maximize(self):
        """Alterna estado maximizado/restaurado."""
        if self._window:
            try:
                self._window.maximize()
                return {"status": "ok"}
            except Exception as e:
                return {"status": "error", "message": str(e)}
        return {"status": "error", "message": "Ventana no disponible"}

    def reconfigure(self):
        """Permite cambiar el modo de operación (Equipo Único vs Servidor vs Terminal) en caliente."""
        if self._window:
            local_ip = get_local_lan_ip()
            setup_html = get_setup_html(local_ip)

            def _do_reconfigure():
                time.sleep(0.08)
                try:
                    self._window.set_title("Nova ERP & POS - Configuración de Modo")
                    self._window.resize(620, 750)
                    self._window.load_html(setup_html)
                except Exception as e_rec:
                    print(f"[!] Error al reabrir asistente de configuración: {e_rec}")

            threading.Thread(target=_do_reconfigure, daemon=True).start()
            return {"status": "ok"}
        return {"status": "error", "message": "Ventana no disponible"}

    def test_connection(self, server_ip: str, port: int = 5000):
        """Prueba de ping a un servidor Nova en la red local."""
        target_url = f"http://{server_ip}:{port}/api/pos/ping"
        try:
            req = Request(target_url, headers={"User-Agent": "Nova-POS-TestPing"})
            with urlopen(req, timeout=3.0) as res:
                if res.status == 200:
                    payload = json.loads(res.read().decode("utf-8"))
                    return {
                        "success": True,
                        "service": payload.get("service", "Nova ERP & POS"),
                        "timestamp": payload.get("timestamp")
                    }
        except Exception as e:
            return {"success": False, "error": str(e)}
        return {"success": False, "error": "Respuesta no válida del servidor"}

    def save_configuration(self, mode: str, server_ip: str = "127.0.0.1", port: int = 5000):
        """Guarda la configuración elegida en config.json y arranca el modo correspondiente."""
        try:
            mode = mode.strip().lower()
            port = int(port or 5000)
            server_ip = server_ip.strip() or "127.0.0.1"

            config_data = {
                "mode": mode,
                "server_ip": server_ip if mode == "terminal" else "127.0.0.1",
                "port": port
            }
            save_config(config_data)

            if not self._window:
                return {"success": True, "message": "Configuración guardada"}

            if mode in ("standalone", "single", "server"):
                # Arrancar o reiniciar Flask WSGI si el host o puerto cambió
                host = "127.0.0.1" if mode in ("standalone", "single") else "0.0.0.0"
                if self._server_thread and (
                    self._server_thread.host != host or self._server_thread.port != port
                ):
                    try:
                        self._server_thread.shutdown()
                    except Exception:
                        pass
                    self._server_thread = None

                if not self._server_thread:
                    app = create_app("prod")
                    app.config["DESKTOP_BRIDGE"] = self
                    seed_database_if_empty(app)

                    server_thread = ServerThread(app, host=host, port=port)
                    server_thread.start()
                    self.set_runtime(app, server_thread)

                server_local_url = f"http://127.0.0.1:{port}"
                is_ready = wait_for_server(server_local_url, timeout_seconds=6.0)
                if not is_ready:
                    print(f"[!] Advertencia: servidor en {server_local_url} tardó en responder")

                title_suffix = "Equipo Único" if mode in ("standalone", "single") else f"Servidor Principal ({host}:{port})"
                new_title = f"Nova ERP & Punto de Venta Local ({title_suffix})"
                
                # Desacoplar navegación en un hilo para responder de inmediato al JS Promise
                def _do_navigate():
                    time.sleep(0.12)
                    try:
                        self._window.set_title(new_title)
                        self._window.resize(850, 620)
                        self._window.load_url(server_local_url)
                    except Exception as e_nav:
                        print(f"[!] Error navegando a {server_local_url}: {e_nav}")

                threading.Thread(target=_do_navigate, daemon=True).start()
                return {"success": True, "mode": mode}
            else:
                # Modo Terminal: detener servidor local si estaba encendido
                if self._server_thread:
                    try:
                        self._server_thread.shutdown()
                    except Exception:
                        pass
                    self._server_thread = None
                    self._app = None

                # Conectar a la IP de la caja principal
                terminal_target_url = f"http://{server_ip}:{port}/login"
                new_title = f"Nova POS - Terminal de Caja ({server_ip})"

                def _do_navigate_term():
                    time.sleep(0.12)
                    try:
                        self._window.set_title(new_title)
                        self._window.resize(850, 620)
                        is_up = wait_for_server(f"http://{server_ip}:{port}/api/pos/ping", timeout_seconds=3.0)
                        if is_up:
                            self._window.load_url(terminal_target_url)
                        else:
                            self._window.load_html(get_terminal_offline_html(server_ip, port))
                    except Exception as e_nav:
                        print(f"[!] Error navegando terminal: {e_nav}")

                threading.Thread(target=_do_navigate_term, daemon=True).start()
                return {"success": True, "mode": mode}
        except Exception as e:
            print(f"[X] Excepción en save_configuration: {e}")
            return {"success": False, "message": str(e)}


def start_server_mode(config: dict, desktop_bridge: DesktopBridge, debug: bool = False, host: str = None):
    """Inicializa la arquitectura en MODO SERVIDOR o MODO EQUIPO ÚNICO."""
    mode = config.get("mode", "standalone")
    if host is None:
        host = "127.0.0.1" if mode in ("standalone", "single") else "0.0.0.0"
    port = int(config.get("port") or 5000)

    mode_label = "MODO EQUIPO ÚNICO (Solo esta computadora - 127.0.0.1)" if host == "127.0.0.1" else f"MODO SERVIDOR PRINCIPAL (Red LAN - 0.0.0.0:{port})"
    print(f"[*] Iniciando {mode_label}...")

    # 1. Inicializar la aplicación Flask
    config_name = "dev" if debug else "prod"
    app = create_app(config_name)
    app.config["DESKTOP_BRIDGE"] = desktop_bridge

    # 2. Inicializar base de datos SQLite y migraciones iniciales
    seed_database_if_empty(app)

    # 3. Arrancar Flask en segundo plano (127.0.0.1 para equipo único, 0.0.0.0 para red)
    server_thread = ServerThread(app, host=host, port=port)
    server_thread.start()
    desktop_bridge.set_runtime(app, server_thread)

    server_url = f"http://127.0.0.1:{port}"
    is_ready = wait_for_server(server_url, timeout_seconds=6.0)
    if not is_ready:
        print("[!] Advertencia: Servidor tardó en responder. Abriendo ventana nativa...")

    lan_ip = get_local_lan_ip()
    print(f"[*] Servidor backend activo en:")
    print(f"    - Localhost: {server_url}")
    if host == "0.0.0.0":
        print(f"    - Red Local: http://{lan_ip}:{port} (Para terminales de cajeros)")
    else:
        print(f"    - Red Local: BLOQUEADA (Solo este equipo - 127.0.0.1)")

    return app, server_thread, server_url


def main():
    parser = argparse.ArgumentParser(description="Nova ERP & Punto de Venta - Escritorio")
    parser.add_argument("--mode", choices=["server", "terminal", "standalone"], help="Forzar modo de operación ('server', 'terminal' o 'standalone')")
    parser.add_argument("--server-ip", type=str, default=None, help="Dirección IP del servidor para modo terminal")
    parser.add_argument("--port", type=int, default=5000, help="Puerto HTTP local")
    parser.add_argument("--setup", action="store_true", help="Abrir ventana de configuración inicial de modo de operación")
    parser.add_argument("--browser", action="store_true", help="Abrir en navegador web estándar en lugar de pywebview")
    parser.add_argument("--debug", action="store_true", help="Modo depuración de Flask")

    args = parser.parse_args()

    # Determinar si ya existe configuración o si se fuerza por CLI
    config = load_config()

    if args.mode:
        config = {
            "mode": args.mode,
            "server_ip": args.server_ip or (config.get("server_ip") if config else "127.0.0.1"),
            "port": args.port or (config.get("port") if config else 5000)
        }
        save_config(config)

    desktop_bridge = DesktopBridge()
    server_thread = None

    # CASO A: PRIMERA VEZ O SOLICITUD DE SETUP (--setup)
    if not config or args.setup:
        print("[*] No se encontró config.json o se solicitó --setup. Abriendo asistente nativo de configuración...")
        local_ip = get_local_lan_ip()

        if args.browser:
            print(f"[!] Modo navegador no interactivo para setup inicial. Guardando como equipo único local por defecto.")
            config = {"mode": "standalone", "server_ip": "127.0.0.1", "port": args.port}
            save_config(config)
        else:
            import webview

            setup_window = webview.create_window(
                title="Configuración Inicial - Nova ERP & POS",
                html=get_setup_html(local_ip),
                fullscreen=False,
                frameless=False,
                maximized=False,
                resizable=True,
                width=620,
                height=750,
                min_size=(540, 560),
                confirm_close=True,
                text_select=False,
                background_color='#f8fafc',
                js_api=desktop_bridge
            )
            desktop_bridge.set_window(setup_window)

            try:
                webview.start(debug=args.debug)
            finally:
                if desktop_bridge._server_thread:
                    desktop_bridge._server_thread.shutdown()
                print("[*] Asistente cerrado.")
            return

    # CASO B: YA CONFIGURADO - MODO EQUIPO ÚNICO, MODO SERVIDOR O MODO TERMINAL
    mode = config.get("mode", "standalone")
    port = int(config.get("port") or 5000)
    server_ip = config.get("server_ip", "127.0.0.1")

    if mode in ("standalone", "single", "server"):
        host = "127.0.0.1" if mode in ("standalone", "single") else "0.0.0.0"
        app, server_thread, launch_url = start_server_mode(config, desktop_bridge, debug=args.debug, host=host)
        if host == "127.0.0.1":
            window_title = "Nova ERP & POS - Equipo Único (Local)"
        else:
            window_title = f"Nova ERP & POS - Servidor Principal (0.0.0.0:{port})"
    else:
        # MODO TERMINAL: NO se levanta Flask ni SQLite local
        print(f"[*] Iniciando MODO TERMINAL conectado al Servidor en http://{server_ip}:{port}...")
        launch_url = f"http://{server_ip}:{port}/login"
        window_title = f"Nova POS - Terminal de Caja ({server_ip})"

    # Despliegue de la Interfaz
    if args.browser:
        print(f"[*] Modo navegador web activado: {launch_url}")
        webbrowser.open(launch_url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n[*] Cerrando...")
            if server_thread:
                server_thread.shutdown()
            sys.exit(0)
    else:
        # Modo Ventana Nativa de Escritorio con pywebview
        import webview

        print(f"[*] Levantando ventana nativa de escritorio ({window_title})...")

        # Comprobar si en modo terminal el servidor responde; si no, mostrar pantalla offline de reconexión
        load_html_content = None
        if mode == "terminal":
            is_up = wait_for_server(f"http://{server_ip}:{port}/api/pos/ping", timeout_seconds=3.0)
            if not is_up:
                print(f"[!] Servidor en {server_ip}:{port} no responde aún. Mostrando pantalla de espera...")
                load_html_content = get_terminal_offline_html(server_ip, port)

        window = webview.create_window(
            title=window_title,
            url=launch_url if not load_html_content else None,
            html=load_html_content,
            fullscreen=False,
            frameless=False,
            maximized=False,
            resizable=True,
            width=850,
            height=620,
            min_size=(750, 520),
            confirm_close=True,
            text_select=False,
            background_color='#f8fafc',
            js_api=desktop_bridge
        )
        desktop_bridge.set_window(window)

        try:
            webview.start(debug=args.debug)
        finally:
            print("[*] Ventana cerrada por el usuario. Deteniendo servicios...")
            if server_thread:
                server_thread.shutdown()
            print("[*] Aplicación finalizada con éxito.")


if __name__ == "__main__":
    main()
