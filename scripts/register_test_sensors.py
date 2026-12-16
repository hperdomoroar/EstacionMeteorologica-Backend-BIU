import getpass
import json
import os
import secrets
import sys
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from security import hash_key

CREDENTIALS_FILE = ROOT / ".sensor-test-credentials.json"
TEMP_FILE = ROOT / ".sensor-test-credentials.json.tmp"
ALL_PERMISSIONS = ["lecturas:crear", "lecturas:leer", "lecturas:actualizar"]
DEVICES = [
    ("SENSOR_001", True, ALL_PERMISSIONS),
    ("SENSOR_002", True, ALL_PERMISSIONS),
    ("SENSOR_003", False, ALL_PERMISSIONS),
    ("SENSOR_004", True, ["lecturas:leer"]),
]


def main() -> int:
    load_dotenv(ROOT / ".env")
    print("El registro requiere permisos administrativos de MySQL.")
    root_password = getpass.getpass("Contraseña MySQL de root (no se guarda): ")
    try:
        connection = pymysql.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user="root",
            password=root_password,
            database=os.getenv("DB_NAME", "estacion_meteorologica"),
            charset="utf8mb4",
            autocommit=False,
        )
    except pymysql.MySQLError as exc:
        code = exc.args[0] if exc.args else "desconocido"
        print(f"No se pudo conectar como root (error MySQL {code}).")
        return 1
    finally:
        root_password = ""

    original_keys = {sensor_id: secrets.token_urlsafe(32) for sensor_id, _, _ in DEVICES}
    credential_data = {
        sensor_id: {"clave": original_keys[sensor_id], "activo": active}
        for sensor_id, active, _ in DEVICES
    }
    try:
        file_descriptor = os.open(TEMP_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(file_descriptor, "w") as credentials_file:
            credentials_file.write(json.dumps(credential_data, indent=2) + "\n")
        TEMP_FILE.chmod(0o600)
        with connection.cursor() as cursor:
            for sensor_id, active, permissions in DEVICES:
                cursor.execute(
                    """INSERT INTO sensores (sensor_id, clave_hash, activo, permisos)
                       VALUES (%s, %s, %s, %s)
                       ON DUPLICATE KEY UPDATE clave_hash=VALUES(clave_hash),
                         activo=VALUES(activo), permisos=VALUES(permisos)""",
                    (sensor_id, hash_key(original_keys[sensor_id]), active, json.dumps(permissions)),
                )
        connection.commit()
        TEMP_FILE.replace(CREDENTIALS_FILE)
        CREDENTIALS_FILE.chmod(0o600)
    except Exception as exc:
        connection.rollback()
        TEMP_FILE.unlink(missing_ok=True)
        code = exc.args[0] if getattr(exc, "args", ()) else "desconocido"
        print(f"Falló el registro; no se imprimen credenciales (error {code}).")
        return 1
    finally:
        connection.close()

    print(f"Dispositivos registrados. Claves locales guardadas en {CREDENTIALS_FILE.name} (ignorado por Git).")
    print("Si vuelves a ejecutar este script, las claves se regeneran y cambian en MySQL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
