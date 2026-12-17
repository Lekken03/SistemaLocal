#!/usr/bin/env python
"""
Generador de Licencias Criptográficas para Sistema ERP / POS
Uso exclusivo del desarrollador / administrador del software.
Firma tokens JWT utilizando la clave privada RSA (RS256).
"""

import os
import sys
import argparse
import datetime
from pathlib import Path
import jwt

# Ruta base del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.core.license_manager import get_hardware_id, SECRET_KEY

DEFAULT_PRIVATE_KEY_PATH = BASE_DIR / "tools" / "private_key.pem"


def load_private_key(key_path: Path = DEFAULT_PRIVATE_KEY_PATH) -> str:
    if not key_path.exists():
        raise FileNotFoundError(
            f"No se encontró la clave privada en: {key_path}\n"
            "Ejecute la inicialización de claves primero."
        )
    with open(key_path, "r", encoding="utf-8") as f:
        return f.read()


def generate_license_token(
    hwid: str,
    client_name: str,
    days: int = 365,
    plan: str = "PRO",
    algorithm: str = "HS256",
    secret_key: str = None,
    private_key_pem: str = None
) -> str:
    """Genera un JWT firmado con HS256 (Token Manager estándar) o RS256 conteniendo el Hardware ID y vigencia."""
    now = datetime.datetime.now(datetime.timezone.utc)
    expiration = now + datetime.timedelta(days=days)

    payload = {
        "hardware_id": hwid.strip().upper(),
        "hwid": hwid.strip().upper(),
        "client_name": client_name.strip(),
        "plan": plan.upper(),
        "system_name": "Nova App",
        "type": "erp_pos_license",
        "iat": int(now.timestamp()),
        "exp": int(expiration.timestamp()),
        "exp_iso": expiration.isoformat(),
        "issued_by": "TokenManager-Authority",
    }

    if algorithm == "HS256":
        key = secret_key or SECRET_KEY
        token = jwt.encode(payload, key, algorithm="HS256")
    else:
        if private_key_pem is None:
            private_key_pem = load_private_key()
        token = jwt.encode(payload, private_key_pem, algorithm="RS256")

    return token


def main():
    parser = argparse.ArgumentParser(
        description="Generador de Licencias RSA para ERP/POS On-Premise"
    )
    parser.add_argument("--hwid", type=str, help="Hardware ID del cliente (ej. POS-XXXX-XXXX-XXXX-XXXX)")
    parser.add_argument("--client", type=str, default="Cliente Local", help="Nombre del negocio o cliente")
    parser.add_argument("--days", type=int, default=365, help="Días de validez de la licencia (default: 365)")
    parser.add_argument("--plan", type=str, default="PRO", help="Nivel de plan: BASICO, PRO, ENTERPRISE")
    parser.add_argument("--out", type=str, default="license.key", help="Ruta del archivo de salida (default: license.key)")
    parser.add_argument("--current-hwid", action="store_true", help="Usa el Hardware ID de esta máquina")
    parser.add_argument("--show-hwid", action="store_true", help="Muestra el Hardware ID de esta máquina y sale")

    args = parser.parse_args()

    current_hwid = get_hardware_id()

    if args.show-hwid if hasattr(args, 'show_hwid') and args.show_hwid else False:
        print(f"\n==========================================")
        print(f" Hardware ID de este equipo:")
        print(f" {current_hwid}")
        print(f"==========================================\n")
        return

    hwid_target = current_hwid if args.current_hwid else args.hwid

    if not hwid_target:
        print("\n[!] Error: Debe especificar un --hwid o utilizar --current-hwid para auto-licenciar este equipo.")
        print(f"El Hardware ID de este equipo es: {current_hwid}")
        parser.print_help()
        sys.exit(1)

    print(f"\n--- Generando Licencia Criptográfica ---")
    print(f"Cliente:     {args.client}")
    print(f"Hardware ID: {hwid_target}")
    print(f"Días:        {args.days} días")
    print(f"Plan:        {args.plan}")

    token = generate_license_token(
        hwid=hwid_target,
        client_name=args.client,
        days=args.days,
        plan=args.plan
    )

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = BASE_DIR / out_path

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(token.strip())

    print(f"[OK] Licencia generada exitosamente en: {out_path}")
    print(f"Token (primeros 50 caracteres): {token[:50]}...\n")


if __name__ == "__main__":
    main()
