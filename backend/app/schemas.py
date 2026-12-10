"""Esquemas Pydantic v2 para validación de entradas y serialización de respuestas."""

from datetime import datetime
from decimal import Decimal, InvalidOperation
import re

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.utils.time_utils import a_cdmx

SERVICIOS_PERMITIDOS = (
    "CFE Luz",
    "Agua CDMX",
    "Internet / Telefonía",
    "Gas Natural",
)


def _validar_monto_decimal(valor: object, minimo: Decimal, maximo: Decimal) -> Decimal:
    """Valida estrictamente que el monto sea Decimal finito dentro del rango y con máximo 2 decimales."""
    if isinstance(valor, bool) or valor is None:
        raise ValueError("El monto debe ser un número decimal válido.")
    try:
        # Convertir floats vía str evita imprecisiones binarias
        numero = Decimal(str(valor)) if isinstance(valor, float) else Decimal(valor)
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ValueError("El monto debe ser un número decimal válido.") from error

    if not numero.is_finite():
        raise ValueError("El monto debe ser un número finito.")
    if numero < minimo:
        raise ValueError(f"El monto mínimo permitido es de ${minimo:,.2f} MXN.")
    if numero > maximo:
        raise ValueError(f"El monto máximo permitido es de ${maximo:,.2f} MXN.")

    exponente = numero.normalize().as_tuple().exponent
    if isinstance(exponente, int) and exponente < -2:
        raise ValueError("El monto puede tener como máximo 2 decimales.")

    return numero.quantize(Decimal("0.01"))


def _limpiar_texto_seguro(valor: str | None, defecto: str = "", max_len: int = 150) -> str:
    """Elimina caracteres de control y normaliza espacios en textos de usuario."""
    if not valor:
        return defecto
    sin_control = re.sub(r"[\x00-\x1f\x7f]+", " ", valor)
    limpio = " ".join(sin_control.strip().split())
    if not limpio:
        return defecto
    if len(limpio) > max_len:
        raise ValueError(f"El texto no debe exceder {max_len} caracteres.")
    return limpio


class RegisterRequest(BaseModel):
    """Datos requeridos para registrar una nueva cuenta en NopalPay."""

    nombre_completo: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)

    @field_validator("nombre_completo")
    @classmethod
    def limpiar_nombre(cls, valor: str) -> str:
        """Elimina espacios extremos y valida que el nombre no quede vacío."""
        limpio = _limpiar_texto_seguro(valor, defecto="", max_len=150)
        if len(limpio) < 2:
            raise ValueError("El nombre completo debe tener al menos 2 caracteres.")
        return limpio

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: EmailStr) -> str:
        """Normaliza el correo electrónico a minúsculas."""
        return str(valor).strip().lower()

    @field_validator("password")
    @classmethod
    def validar_password_bytes(cls, valor: str) -> str:
        """Verifica que la contraseña cumpla el mínimo y no exceda 72 bytes para bcrypt."""
        if len(valor) < 8:
            raise ValueError("La contraseña debe tener al menos 8 caracteres.")
        if len(valor.encode("utf-8")) > 72:
            raise ValueError("La contraseña no debe exceder 72 bytes.")
        return valor


class LoginRequest(BaseModel):
    """Credenciales para iniciar sesión en NopalPay."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: EmailStr) -> str:
        """Normaliza el correo electrónico a minúsculas."""
        return str(valor).strip().lower()


class UsuarioResponse(BaseModel):
    """Perfil público del usuario autenticado (sin exponer password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre_completo: str
    email: EmailStr
    numero_cuenta: str
    clabe: str
    saldo: Decimal
    estado_kyc: str
    documento_ruta: str | None = None
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def convertir_creado_en_cdmx(cls, valor: datetime) -> datetime:
        """Garantiza que la fecha serializada esté en zona horaria America/Mexico_City."""
        return a_cdmx(valor)


class AuthResponse(BaseModel):
    """Respuesta de autenticación con token JWT y perfil del usuario."""

    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioResponse


class MovimientoResponse(BaseModel):
    """Representación unificada de un movimiento bancario en el historial del usuario."""

    id: int
    folio: str
    tipo: str
    tipo_operacion: str
    es_ingreso: bool
    cuenta_origen_id: int | None
    cuenta_destino_id: int | None
    cuenta_destino_externa: str | None = None
    beneficiario_nombre: str | None = None
    contraparte_nombre: str | None = None
    contraparte_cuenta: str | None = None
    monto: Decimal
    concepto: str | None
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def convertir_creado_en_cdmx(cls, valor: datetime) -> datetime:
        """Garantiza que la fecha del movimiento esté en zona horaria America/Mexico_City."""
        return a_cdmx(valor)


class MeResponse(UsuarioResponse):
    """Respuesta de perfil completo junto con historial de movimientos."""

    movimientos: list[MovimientoResponse]


class KycUploadResponse(BaseModel):
    """Respuesta tras cargar y verificar un documento de identidad KYC."""

    mensaje: str
    estado_kyc: str
    documento_ruta: str


class TransferenciaRequest(BaseModel):
    """Datos de entrada para transferencias internas NopalPay o SPEI externas."""

    cuenta_destino: str
    beneficiario: str | None = Field(default=None, max_length=120)
    monto: Decimal
    concepto: str = Field(default="Transferencia NopalPay", max_length=150)

    @field_validator("cuenta_destino")
    @classmethod
    def limpiar_cuenta_destino(cls, valor: str) -> str:
        """Elimina espacios; el formato numérico exacto se valida en el endpoint para responder HTTP 400."""
        return valor.strip().replace(" ", "")

    @field_validator("beneficiario")
    @classmethod
    def limpiar_beneficiario(cls, valor: str | None) -> str | None:
        """Limpia el nombre opcional del beneficiario externo."""
        if valor is None:
            return None
        limpio = _limpiar_texto_seguro(valor, defecto="", max_len=120)
        return limpio or None

    @field_validator("monto", mode="before")
    @classmethod
    def validar_monto_estricto(cls, valor: object) -> Decimal:
        """Valida monto > 0, máximo 2 decimales y <= 500,000.00 MXN."""
        return _validar_monto_decimal(valor, Decimal("0.01"), Decimal("500000.00"))

    @field_validator("concepto")
    @classmethod
    def limpiar_concepto(cls, valor: str) -> str:
        """Elimina caracteres de control y aplica valor por defecto si viene vacío."""
        return _limpiar_texto_seguro(valor, defecto="Transferencia NopalPay", max_len=150)


class TransferenciaResponse(BaseModel):
    """Comprobante de transferencia ejecutada exitosamente (interna o SPEI)."""

    mensaje: str
    folio: str
    tipo_operacion: str
    monto: Decimal
    concepto: str
    cuenta_destino: str
    destinatario: str
    nuevo_saldo: Decimal
    saldo_actual: Decimal
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def convertir_creado_en_cdmx(cls, valor: datetime) -> datetime:
        """Garantiza que la fecha del comprobante esté en zona horaria America/Mexico_City."""
        return a_cdmx(valor)


class PagoServicioRequest(BaseModel):
    """Datos de entrada para pago de servicios públicos o privados."""

    servicio: str
    referencia: str = Field(..., min_length=8, max_length=20)
    monto: Decimal

    @field_validator("servicio")
    @classmethod
    def validar_servicio(cls, valor: str) -> str:
        """Verifica que el servicio pertenezca al catálogo admitido."""
        limpio = _limpiar_texto_seguro(valor, defecto="", max_len=60)
        if limpio not in SERVICIOS_PERMITIDOS:
            raise ValueError(
                f"Servicio inválido. Opciones válidas: {', '.join(SERVICIOS_PERMITIDOS)}."
            )
        return limpio

    @field_validator("referencia")
    @classmethod
    def validar_referencia(cls, valor: str) -> str:
        """Valida que la referencia tenga entre 8 y 20 caracteres alfanuméricos."""
        limpio = valor.strip().replace(" ", "")
        if not re.fullmatch(r"[A-Za-z0-9\-]{8,20}", limpio):
            raise ValueError("La referencia debe tener entre 8 y 20 caracteres alfanuméricos.")
        return limpio.upper()

    @field_validator("monto", mode="before")
    @classmethod
    def validar_monto_servicio(cls, valor: object) -> Decimal:
        """Valida monto > 0, máximo 2 decimales y <= 500,000.00 MXN."""
        return _validar_monto_decimal(valor, Decimal("0.01"), Decimal("500000.00"))


class PagoServicioResponse(BaseModel):
    """Comprobante de pago de servicio realizado."""

    mensaje: str
    folio: str
    tipo_operacion: str
    servicio: str
    referencia: str
    monto: Decimal
    nuevo_saldo: Decimal
    saldo_actual: Decimal
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def convertir_creado_en_cdmx(cls, valor: datetime) -> datetime:
        """Garantiza que la fecha del comprobante esté en zona horaria America/Mexico_City."""
        return a_cdmx(valor)


class DepositoRequest(BaseModel):
    """Datos de entrada para abonar / recargar saldo a la cuenta propia."""

    monto: Decimal
    concepto: str = Field(default="Depósito / Recarga NopalPay", max_length=150)

    @field_validator("monto", mode="before")
    @classmethod
    def validar_monto_deposito(cls, valor: object) -> Decimal:
        """Valida que la recarga esté entre $1.00 y $50,000.00 MXN con máximo 2 decimales."""
        return _validar_monto_decimal(valor, Decimal("1.00"), Decimal("50000.00"))

    @field_validator("concepto")
    @classmethod
    def limpiar_concepto_deposito(cls, valor: str) -> str:
        """Limpia el concepto del depósito."""
        return _limpiar_texto_seguro(valor, defecto="Depósito / Recarga NopalPay", max_len=150)


class DepositoResponse(BaseModel):
    """Comprobante de depósito o recarga en cuenta."""

    mensaje: str
    folio: str
    tipo_operacion: str
    monto: Decimal
    concepto: str
    nuevo_saldo: Decimal
    saldo_actual: Decimal
    creado_en: datetime

    @field_validator("creado_en", mode="after")
    @classmethod
    def convertir_creado_en_cdmx(cls, valor: datetime) -> datetime:
        """Garantiza que la fecha del comprobante esté en zona horaria America/Mexico_City."""
        return a_cdmx(valor)
