"""Modelos ORM de SQLAlchemy correspondientes al esquema de PostgreSQL."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Usuario(Base):
    """Representa a un cliente bancario y su cuenta en NopalPay."""

    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("saldo >= 0", name="usuarios_saldo_check"),
        CheckConstraint("estado_kyc IN ('PENDIENTE', 'VERIFICADA')", name="usuarios_estado_kyc_check"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nombre_completo: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    numero_cuenta: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)
    clabe: Mapped[str] = mapped_column(String(18), unique=True, nullable=False, index=True)
    saldo: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    estado_kyc: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDIENTE")
    documento_ruta: Mapped[str | None] = mapped_column(String(255), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
    )


class Movimiento(Base):
    """Representa transferencias internas, SPEI externas, pagos de servicios y depósitos."""

    __tablename__ = "movimientos"
    __table_args__ = (
        CheckConstraint("monto > 0", name="movimientos_monto_check"),
        CheckConstraint(
            "tipo IN ('TRANSFERENCIA_INTERNA', 'TRANSFERENCIA_SPEI', 'PAGO_SERVICIO', 'DEPOSITO')",
            name="movimientos_tipo_check",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    folio: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    tipo: Mapped[str] = mapped_column(String(30), nullable=False, default="TRANSFERENCIA_INTERNA")
    cuenta_origen_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"), nullable=True)
    cuenta_destino_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("usuarios.id"), nullable=True)
    cuenta_destino_externa: Mapped[str | None] = mapped_column(String(20), nullable=True)
    beneficiario_nombre: Mapped[str | None] = mapped_column(String(120), nullable=True)
    monto: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    concepto: Mapped[str | None] = mapped_column(String(150), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.current_timestamp(),
    )

    # Relaciones para consultar fácilmente datos de origen y destino internos
    cuenta_origen: Mapped[Usuario | None] = relationship("Usuario", foreign_keys=[cuenta_origen_id])
    cuenta_destino: Mapped[Usuario | None] = relationship("Usuario", foreign_keys=[cuenta_destino_id])
