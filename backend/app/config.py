"""Configuración centralizada de variables de entorno para NopalPay."""

import os
from pathlib import Path

# URL de conexión a PostgreSQL; se adapta para usar explícitamente el driver psycopg2
_raw_db_url = os.getenv(
    "DATABASE_URL",
    "postgresql://nopalpay:nopalpay_pass@db:5432/nopalpay_db",
)
if _raw_db_url.startswith("postgresql://"):
    DATABASE_URL = _raw_db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
else:
    DATABASE_URL = _raw_db_url

# Configuración de JWT para autenticación Bearer
SECRET_KEY = os.getenv("SECRET_KEY", "clave_super_secreta_nopal_2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120"))

# Configuración SMTP para notificaciones por correo electrónico
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_FROM_NAME = os.getenv("EMAIL_FROM_NAME", "NopalPay Banca Digital").strip() or "NopalPay Banca Digital"

# Directorio de almacenamiento seguro para documentos KYC
_uploads_env = os.getenv("UPLOADS_DIR", "/app/uploads")
UPLOADS_DIR = Path(_uploads_env)
if not UPLOADS_DIR.exists() and Path("/app").exists():
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
elif not UPLOADS_DIR.exists():
    # Respaldo para ejecución local fuera de Docker
    UPLOADS_DIR = Path(__file__).resolve().parents[2] / "uploads"
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# Directorio y archivo principal del frontend servido por FastAPI
FRONTEND_DIR = Path("/app/frontend")
if not FRONTEND_DIR.exists():
    FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
FRONTEND_INDEX = FRONTEND_DIR / "index.html"
