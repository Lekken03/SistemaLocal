"""
Módulo de Gestión de Licencias y Enlace de Hardware (Hardware Binding)
Sistema ERP & Punto de Venta Local.
Valida tokens criptográficos JWT (RS256) vinculados al Hardware ID de la máquina.
"""

import os
import sys
import uuid
import hashlib
import platform
import subprocess
import datetime
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Dict, Any
import warnings
import jwt

# Suprimir advertencia de longitud de clave RFC 7518 si la clave es de 30 bytes
warnings.filterwarnings("ignore", message="The HMAC key is .* bytes long")

# Clave pública RSA generada para verificación asimétrica en el cliente
EMBEDDED_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEApP5OhXK4hoS52NitAdEX
sb81TuGKc/JBgW0VIfOgE/Lhfc9xF1yUN0l68gCHQ9SS/nEPY89474UJKUB+CdeT
lgq/LU+8kn8DdQ8wWaYzKdYTUDnWKP9RGVOePA+1VZACQ7IyR8iYvUs4x2rLCcH8
zx6mw1k3KjV5hQR1Tw+xW2H8C1wQRsBg9stLpH7mXAB5W4MRKbbApt46Q1oaBCsh
8L8MVcWsrZeogBODxV+HoXtbbX4biHc+UmwoJG8CrjZiAih8u3pXg8iOrYLGFAZk
7S0f4ZpTAcij8seLC1ejgTk51vWA1Cj3zDiiAT1E1cg7XCrFyB3kY+gKIoeF6qeI
XwIDAQAB
-----END PUBLIC KEY-----"""

# Rutas estándar de PyInstaller
if getattr(sys, "frozen", False):
    # Directorio persistente donde vive el ejecutable real (NUNCA _MEIPASS)
    DATA_DIR = Path(os.path.dirname(sys.executable)).resolve()
    # Directorio de recursos empaquetados por PyInstaller (read-only)
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", DATA_DIR)).resolve()
else:
    DATA_DIR = Path(__file__).resolve().parent.parent.parent
    BUNDLE_DIR = DATA_DIR

BASE_DIR = DATA_DIR
DEFAULT_LICENSE_PATH = DATA_DIR / "license.key"
PUBLIC_KEY_FILE_PATH = BUNDLE_DIR / "tools" / "public_key.pem"

# Clave secreta simétrica compartida con el Token Manager (PWA / Cloud API)
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "nova-app-super-secret-key-2026")
SECRET_KEY = JWT_SECRET_KEY


@dataclass
class LicenseValidationResult:
    """Resultado detallado de la validación de la licencia."""
    is_valid: bool
    status: str  # 'VALID', 'NO_LICENSE', 'HWID_MISMATCH', 'EXPIRED', 'INVALID_SIGNATURE', 'ERROR'
    message: str
    hwid_current: str
    hwid_licensed: Optional[str] = None
    client_name: Optional[str] = None
    plan: Optional[str] = None
    expires_at: Optional[datetime.datetime] = None
    days_remaining: int = 0
    raw_payload: Optional[Dict[str, Any]] = None


# Caché en memoria para evitar sobrecarga criptográfica y llamadas repetidas a PowerShell
_CACHE_VALIDATION: Optional[LicenseValidationResult] = None
_CACHE_TIMESTAMP: float = 0.0
_CACHE_TTL_SECONDS: float = 15.0  # Refresca cada 15 segundos
_CACHED_HWID: Optional[str] = None


def get_hardware_id() -> str:
    """
    Obtiene un identificador único, inmutable y estable del hardware local.
    Combina el MachineGuid de Windows, UUID de placa madre y MAC address.
    Genera un hash SHA-256 formateado como POS-XXXX-XXXX-XXXX-XXXX.
    """
    global _CACHED_HWID
    if _CACHED_HWID is not None:
        return _CACHED_HWID

    components = []
    os_name = platform.system()

    if os_name == "Windows":
        # 1. Obtener MachineGuid del registro de Windows (rápido y sin permisos de admin)
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY
            )
            val, _ = winreg.QueryValueEx(key, "MachineGuid")
            winreg.CloseKey(key)
            if val:
                components.append(f"WIN_GUID:{val.strip()}")
        except Exception:
            pass

        # 2. Obtener UUID de placa base vía PowerShell CIM (sin abrir ventana de consola)
        try:
            cmd = ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystemProduct).UUID"]
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = 0
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3,
                startupinfo=startupinfo,
                creationflags=creationflags
            )
            board_uuid = res.stdout.strip()
            if board_uuid and board_uuid.lower() != "none":
                components.append(f"BOARD_UUID:{board_uuid}")
        except Exception:
            pass

    elif os_name == "Linux":
        # Lectura de machine-id en Linux
        for p in ["/etc/machine-id", "/var/lib/dbus/machine-id"]:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        components.append(f"LINUX_MID:{f.read().strip()}")
                        break
                except Exception:
                    pass

    elif os_name == "Darwin":
        # Lectura de IOPlatformUUID en macOS
        try:
            res = subprocess.run(
                ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                capture_output=True, text=True, timeout=3
            )
            for line in res.stdout.splitlines():
                if "IOPlatformUUID" in line:
                    uuid_val = line.split("=")[-1].replace('"', '').strip()
                    components.append(f"MAC_UUID:{uuid_val}")
                    break
        except Exception:
            pass

    # 3. Componente de red MAC address (disponible universalmente)
    try:
        mac_node = uuid.getnode()
        components.append(f"MAC:{mac_node}")
    except Exception:
        pass

    # Fallback con plataforma en caso extremo
    if not components:
        components.append(f"FALLBACK:{platform.node()}-{platform.machine()}")

    raw_signature = "|".join(components)
    sha = hashlib.sha256(raw_signature.encode("utf-8")).hexdigest().upper()

    # Formato ergonómico de 16 caracteres: POS-AAAA-BBBB-CCCC-DDDD
    part1 = sha[0:4]
    part2 = sha[4:8]
    part3 = sha[8:12]
    part4 = sha[12:16]

    _CACHED_HWID = f"POS-{part1}-{part2}-{part3}-{part4}"
    return _CACHED_HWID


def get_public_key() -> str:
    """Devuelve la clave pública RSA (desde archivo o embebida)."""
    for p in [PUBLIC_KEY_FILE_PATH, DATA_DIR / "tools" / "public_key.pem"]:
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                pass
    return EMBEDDED_PUBLIC_KEY


def clear_license_cache():
    """Limpia el caché de validación en memoria."""
    global _CACHE_VALIDATION, _CACHE_TIMESTAMP
    _CACHE_VALIDATION = None
    _CACHE_TIMESTAMP = 0.0


def verify_license(
    license_path: Optional[Path] = None,
    raw_token: Optional[str] = None,
    force_refresh: bool = False
) -> LicenseValidationResult:
    """
    Verifica la autenticidad y vigencia de la licencia.
    Retorna LicenseValidationResult.
    """
    global _CACHE_VALIDATION, _CACHE_TIMESTAMP

    now_ts = datetime.datetime.now().timestamp()
    if not force_refresh and raw_token is None and _CACHE_VALIDATION is not None:
        if (now_ts - _CACHE_TIMESTAMP) < _CACHE_TTL_SECONDS:
            return _CACHE_VALIDATION

    current_hwid = get_hardware_id()
    path_to_check = license_path or DEFAULT_LICENSE_PATH

    token_str = raw_token
    if token_str is None:
        if not path_to_check.exists():
            result = LicenseValidationResult(
                is_valid=False,
                status="NO_LICENSE",
                message="No se encontró el archivo de licencia (license.key). Por favor active su sistema.",
                hwid_current=current_hwid
            )
            _CACHE_VALIDATION = result
            _CACHE_TIMESTAMP = now_ts
            return result

        try:
            with open(path_to_check, "r", encoding="utf-8") as f:
                token_str = f.read().strip()
        except Exception as e:
            result = LicenseValidationResult(
                is_valid=False,
                status="ERROR",
                message=f"Error al leer el archivo de licencia: {str(e)}",
                hwid_current=current_hwid
            )
            _CACHE_VALIDATION = result
            _CACHE_TIMESTAMP = now_ts
            return result

    if not token_str:
        result = LicenseValidationResult(
            is_valid=False,
            status="NO_LICENSE",
            message="El archivo de licencia se encuentra vacío.",
            hwid_current=current_hwid
        )
        _CACHE_VALIDATION = result
        _CACHE_TIMESTAMP = now_ts
        return result

    try:
        # Detectar algoritmo en la cabecera del token (HS256 como estándar del Token Manager)
        try:
            unverified_header = jwt.get_unverified_header(token_str)
            alg = unverified_header.get("alg", "HS256")
        except Exception:
            alg = "HS256"

        if alg == "RS256":
            public_key = get_public_key()
            payload = jwt.decode(
                token_str,
                public_key,
                algorithms=["RS256"],
                options={"verify_exp": True}
            )
        else:
            # Token Manager utiliza HS256 firmado con JWT_SECRET_KEY
            payload = jwt.decode(
                token_str,
                JWT_SECRET_KEY,
                algorithms=["HS256"],
                options={"verify_exp": True}
            )

        licensed_hwid = (payload.get("hwid") or payload.get("hardware_id") or "").strip().upper()
        client_name = payload.get("client_name") or payload.get("business_name") or "Cliente"
        plan = payload.get("plan") or payload.get("system_name") or "PRO"
        exp_ts = payload.get("exp")

        expires_at = datetime.datetime.fromtimestamp(exp_ts, tz=datetime.timezone.utc) if exp_ts else None
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        days_remaining = max(0, (expires_at - now_utc).days) if expires_at else 0

        # Verificación estricta de Hardware Binding
        if licensed_hwid and licensed_hwid != current_hwid.strip().upper():
            result = LicenseValidationResult(
                is_valid=False,
                status="HWID_MISMATCH",
                message=(
                    f"La licencia no corresponde a este equipo. "
                    f"Hardware ID del equipo: {current_hwid} | "
                    f"Hardware ID en licencia: {licensed_hwid}"
                ),
                hwid_current=current_hwid,
                hwid_licensed=licensed_hwid,
                client_name=client_name,
                plan=plan,
                expires_at=expires_at,
                days_remaining=days_remaining,
                raw_payload=payload
            )
            _CACHE_VALIDATION = result
            _CACHE_TIMESTAMP = now_ts
            return result

        # Licencia 100% válida y activa
        result = LicenseValidationResult(
            is_valid=True,
            status="VALID",
            message="Licencia activa y verificada correctamente.",
            hwid_current=current_hwid,
            hwid_licensed=licensed_hwid,
            client_name=client_name,
            plan=plan,
            expires_at=expires_at,
            days_remaining=days_remaining,
            raw_payload=payload
        )
        _CACHE_VALIDATION = result
        _CACHE_TIMESTAMP = now_ts
        return result

    except jwt.ExpiredSignatureError:
        result = LicenseValidationResult(
            is_valid=False,
            status="EXPIRED",
            message="Su licencia ha expirado. Por favor renueve su suscripción con el proveedor.",
            hwid_current=current_hwid
        )
        _CACHE_VALIDATION = result
        _CACHE_TIMESTAMP = now_ts
        return result

    except jwt.InvalidSignatureError:
        result = LicenseValidationResult(
            is_valid=False,
            status="INVALID_SIGNATURE",
            message="Firma criptográfica inválida. La licencia fue adulterada o no fue emitida por el proveedor autorizado.",
            hwid_current=current_hwid
        )
        _CACHE_VALIDATION = result
        _CACHE_TIMESTAMP = now_ts
        return result

    except jwt.InvalidTokenError as e:
        result = LicenseValidationResult(
            is_valid=False,
            status="CORRUPTED",
            message=f"La licencia tiene un formato inválido o está dañada ({str(e)}).",
            hwid_current=current_hwid
        )
        _CACHE_VALIDATION = result
        _CACHE_TIMESTAMP = now_ts
        return result

    except Exception as e:
        result = LicenseValidationResult(
            is_valid=False,
            status="ERROR",
            message=f"Error inesperado al validar la licencia: {str(e)}",
            hwid_current=current_hwid
        )
        _CACHE_VALIDATION = result
        _CACHE_TIMESTAMP = now_ts
        return result


def save_license_token(token_content: str, dest_path: Optional[Path] = None) -> LicenseValidationResult:
    """
    Guarda el token provisto en el archivo de licencia y ejecuta verificación inmediata.
    """
    path_to_write = dest_path or DEFAULT_LICENSE_PATH
    clean_token = token_content.strip()

    # Primero validamos el token en memoria antes de escribirlo
    val_res = verify_license(raw_token=clean_token, force_refresh=True)

    if val_res.is_valid:
        with open(path_to_write, "w", encoding="utf-8") as f:
            f.write(clean_token)
        clear_license_cache()
        # Re-verificar contra el archivo
        return verify_license(license_path=path_to_write, force_refresh=True)

    return val_res
