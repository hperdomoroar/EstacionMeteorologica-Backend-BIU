import os
from datetime import UTC, datetime, timedelta
from typing import Callable

import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy.orm import Session

from database import get_db
from modelo import Sensor

load_dotenv()

password_hash = PasswordHash((Argon2Hasher(),))
bearer_scheme = HTTPBearer(auto_error=False)


def hash_key(key: str) -> str:
    return password_hash.hash(key)


def verify_key(key: str, hashed_key: str) -> bool:
    try:
        return password_hash.verify(key, hashed_key)
    except UnknownHashError:
        return False


def jwt_expiration_seconds() -> int:
    seconds = int(os.getenv("JWT_EXPIRES_SECONDS", "3600"))
    if seconds < 1:
        raise RuntimeError("JWT_EXPIRES_SECONDS debe ser mayor que cero")
    return seconds


def _jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("Configure una clave JWT de al menos 32 caracteres en .env")
    return secret


def create_access_token(
    sensor_id: str, permissions: list[str], expires_seconds: int | None = None
) -> str:
    duration = expires_seconds if expires_seconds is not None else jwt_expiration_seconds()
    if duration < 1:
        raise ValueError("La duración del JWT debe ser mayor que cero")
    now = datetime.now(UTC)
    claims = {
        "sub": sensor_id,
        "exp": now + timedelta(seconds=duration),
        "permisos": permissions,
    }
    return jwt.encode(claims, _jwt_secret(), algorithm="HS256")


def decode_access_token(token: str) -> dict:
    try:
        claims = jwt.decode(
            token,
            _jwt_secret(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "permisos"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    if not isinstance(claims.get("sub"), str) or not isinstance(claims.get("permisos"), list):
        raise HTTPException(status_code=401, detail="Token inválido", headers={"WWW-Authenticate": "Bearer"})
    if not all(isinstance(permission, str) for permission in claims["permisos"]):
        raise HTTPException(status_code=401, detail="Token inválido", headers={"WWW-Authenticate": "Bearer"})
    return claims


def check_permission(sensor: Sensor, permission: str) -> None:
    current_permissions = sensor.permisos if isinstance(sensor.permisos, list) else []
    if permission not in current_permissions:
        raise HTTPException(status_code=403, detail="El dispositivo no tiene este permiso")


def check_sensor_access(sensor: Sensor, requested_sensor_id: str) -> Sensor:
    if not sensor.activo:
        raise HTTPException(status_code=401, detail="Dispositivo inactivo")
    if sensor.sensor_id != requested_sensor_id:
        raise HTTPException(status_code=403, detail="Acceso denegado a otro dispositivo")
    return sensor


def get_current_sensor(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Sensor:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Se requiere un Bearer token", headers={"WWW-Authenticate": "Bearer"})
    claims = decode_access_token(credentials.credentials)
    sensor = db.get(Sensor, claims["sub"])
    if sensor is None or not sensor.activo:
        raise HTTPException(status_code=401, detail="Dispositivo inexistente o inactivo", headers={"WWW-Authenticate": "Bearer"})
    return sensor


def require_permission(permission: str) -> Callable:
    def dependency(sensor: Sensor = Depends(get_current_sensor)) -> Sensor:
        check_permission(sensor, permission)
        return sensor

    return dependency


def require_sensor_access(
    sensor_id: str, sensor: Sensor = Depends(get_current_sensor)
) -> Sensor:
    return check_sensor_access(sensor, sensor_id)
