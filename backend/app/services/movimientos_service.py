"""Servicios de consulta y formateo de movimientos bancarios."""

from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from app.models import Movimiento
from app.schemas import MovimientoResponse
from app.utils.time_utils import a_cdmx


def serializar_movimiento(mov: Movimiento, usuario_id: int) -> MovimientoResponse:
    """Convierte un registro ORM de movimiento en su representación unificada para el usuario."""
    tipo_op = mov.tipo or "TRANSFERENCIA_INTERNA"

    if tipo_op == "DEPOSITO":
        return MovimientoResponse(
            id=mov.id,
            folio=mov.folio,
            tipo="RECIBIDA",
            tipo_operacion="DEPOSITO",
            es_ingreso=True,
            cuenta_origen_id=mov.cuenta_origen_id,
            cuenta_destino_id=mov.cuenta_destino_id,
            cuenta_destino_externa=mov.cuenta_destino_externa,
            beneficiario_nombre=mov.beneficiario_nombre,
            contraparte_nombre="Depósito / Recarga NopalPay",
            contraparte_cuenta=mov.cuenta_destino.numero_cuenta if mov.cuenta_destino else None,
            monto=mov.monto,
            concepto=mov.concepto or "Depósito / Recarga de saldo",
            creado_en=a_cdmx(mov.creado_en),
        )

    if tipo_op == "PAGO_SERVICIO":
        servicio = mov.beneficiario_nombre or "Pago de servicio"
        return MovimientoResponse(
            id=mov.id,
            folio=mov.folio,
            tipo="ENVIADA",
            tipo_operacion="PAGO_SERVICIO",
            es_ingreso=False,
            cuenta_origen_id=mov.cuenta_origen_id,
            cuenta_destino_id=mov.cuenta_destino_id,
            cuenta_destino_externa=mov.cuenta_destino_externa,
            beneficiario_nombre=servicio,
            contraparte_nombre=servicio,
            contraparte_cuenta=mov.cuenta_destino_externa,
            monto=mov.monto,
            concepto=mov.concepto or f"Pago de servicio {servicio}",
            creado_en=a_cdmx(mov.creado_en),
        )

    if tipo_op == "TRANSFERENCIA_SPEI":
        beneficiario = mov.beneficiario_nombre or "Beneficiario SPEI"
        return MovimientoResponse(
            id=mov.id,
            folio=mov.folio,
            tipo="ENVIADA",
            tipo_operacion="TRANSFERENCIA_SPEI",
            es_ingreso=False,
            cuenta_origen_id=mov.cuenta_origen_id,
            cuenta_destino_id=mov.cuenta_destino_id,
            cuenta_destino_externa=mov.cuenta_destino_externa,
            beneficiario_nombre=beneficiario,
            contraparte_nombre=f"{beneficiario} (SPEI)",
            contraparte_cuenta=mov.cuenta_destino_externa,
            monto=mov.monto,
            concepto=mov.concepto or "Transferencia SPEI",
            creado_en=a_cdmx(mov.creado_en),
        )

    # Transferencia interna entre cuentas de NopalPay
    es_saliente = mov.cuenta_origen_id == usuario_id
    contraparte = mov.cuenta_destino if es_saliente else mov.cuenta_origen
    return MovimientoResponse(
        id=mov.id,
        folio=mov.folio,
        tipo="ENVIADA" if es_saliente else "RECIBIDA",
        tipo_operacion="TRANSFERENCIA_INTERNA",
        es_ingreso=not es_saliente,
        cuenta_origen_id=mov.cuenta_origen_id,
        cuenta_destino_id=mov.cuenta_destino_id,
        cuenta_destino_externa=mov.cuenta_destino_externa,
        beneficiario_nombre=contraparte.nombre_completo if contraparte else mov.beneficiario_nombre,
        contraparte_nombre=contraparte.nombre_completo if contraparte else "Cuenta NopalPay",
        contraparte_cuenta=contraparte.numero_cuenta if contraparte else None,
        monto=mov.monto,
        concepto=mov.concepto or "Transferencia NopalPay",
        creado_en=a_cdmx(mov.creado_en),
    )


def obtener_historial_usuario(
    db: Session,
    usuario_id: int,
    limite: int | None = None,
) -> list[MovimientoResponse]:
    """Obtiene los movimientos del usuario ordenados del más reciente al más antiguo."""
    consulta = (
        db.query(Movimiento)
        .options(
            joinedload(Movimiento.cuenta_origen),
            joinedload(Movimiento.cuenta_destino),
        )
        .filter(
            or_(
                Movimiento.cuenta_origen_id == usuario_id,
                Movimiento.cuenta_destino_id == usuario_id,
            )
        )
        .order_by(desc(Movimiento.creado_en), desc(Movimiento.id))
    )
    if limite is not None:
        consulta = consulta.limit(limite)

    movimientos = consulta.all()
    return [serializar_movimiento(mov, usuario_id) for mov in movimientos]
