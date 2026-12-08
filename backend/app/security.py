"""Utilidades de seguridad: hash con bcrypt directo y autenticación JWT."""

from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, SECRET_KEY
from app.database import get_db
from app.models import Usuario

# Esquema Bearer para extraer el token JWT del encabezado Authorization
esquema_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Genera un hash seguro usando bcrypt directamente (sin passlib)."""
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("La contraseña excede el límite de 72 bytes de bcrypt.")
    sal = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, sal).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Compara una contraseña en texto plano contra su hash bcrypt."""
    try:
        password_bytes = plain_password.encode("utf-8")
        if len(password_bytes) > 72:
            return False
        return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Firma un token JWT con expiración configurable."""
    a_codificar = data.copy()
    expiracion = datetime.now(timezone.utc) + (
        expires_delta if expires_delta is not None else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    a_codificar.update({"exp": expiracion})
    return jwt.encode(a_codificar, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(
    credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    """Obtiene y valida al usuario autenticado exclusivamente desde el token JWT."""
    error_no_autorizado = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No autenticado: token faltante, inválido o expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credenciales is None or credenciales.scheme.lower() != "bearer":
        raise error_no_autorizado

    try:
        payload = jwt.decode(credenciales.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if sub is None:
            raise error_no_autorizado
        user_id = int(sub)
    except (JWTError, ValueError, TypeError) as error:
        raise error_no_autorizado from error

    usuario = db.query(Usuario).filter(Usuario.id == user_id).first()
    if usuario is None:
        raise error_no_autorizado

    return usuario
