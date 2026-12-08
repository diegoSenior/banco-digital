"""Configuración de la conexión y sesiones de SQLAlchemy con PostgreSQL."""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATABASE_URL

# Motor de base de datos con pool ampliado para alta concurrencia y verificación previa
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=20, max_overflow=20)

# Fábrica de sesiones transaccionales
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Clase base para todos los modelos ORM de NopalPay."""


def get_db() -> Generator[Session, None, None]:
    """Provee una sesión de base de datos por petición y garantiza su cierre."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
