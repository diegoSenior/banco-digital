"""Utilidades centralizadas de fecha y hora en la zona oficial de Ciudad de México."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

# Zona horaria oficial de Ciudad de México (America/Mexico_City)
CDMX_TZ = ZoneInfo("America/Mexico_City")

# Formato estándar bancario para reportes, comprobantes y correos
FORMATO_FECHA_CDMX = "%d/%m/%Y %H:%M:%S"


def ahora_cdmx() -> datetime:
    """Devuelve la fecha y hora actual con zona horaria America/Mexico_City."""
    return datetime.now(CDMX_TZ)


def a_cdmx(dt: datetime | None) -> datetime | None:
    """Convierte cualquier datetime de PostgreSQL o Python a America/Mexico_City.

    Si el objeto datetime llega sin zona horaria (naive), se asume UTC antes de
    convertirlo a la hora oficial de Ciudad de México.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(CDMX_TZ)


def formatear_fecha_cdmx(dt: datetime | None, formato: str = FORMATO_FECHA_CDMX) -> str:
    """Formatea un datetime en hora de Ciudad de México usando DD/MM/YYYY HH:MM:SS."""
    fecha_cdmx = a_cdmx(dt)
    if fecha_cdmx is None:
        return "-"
    return fecha_cdmx.strftime(formato)
