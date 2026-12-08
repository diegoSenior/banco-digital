"""Rutas para pago de servicios en NopalPay."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Movimiento, Usuario
from app.schemas import PagoServicioRequest, PagoServicioResponse
from app.security import get_current_user

router = APIRouter(tags=["Servicios"])


@router.post(
    "/api/servicios/pagar",
    response_model=PagoServicioResponse,
    status_code=status.HTTP_201_CREATED,
)
def pagar_servicio(
    datos: PagoServicioRequest,
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Descuenta el saldo del titular de forma atómica y registra un movimiento PAGO_SERVICIO."""
    remitente = (
        db.query(Usuario)
        .filter(Usuario.id == usuario_actual.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not remitente:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cuenta de usuario no encontrada",
        )

    if remitente.saldo < datos.monto:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Saldo insuficiente para realizar el pago del servicio",
        )

    folio = f"NP-{uuid.uuid4().hex[:8].upper()}"
    remitente.saldo = remitente.saldo - datos.monto
    concepto = f"Pago de servicio {datos.servicio} (Ref. {datos.referencia})"[:150]

    movimiento = Movimiento(
        folio=folio,
        tipo="PAGO_SERVICIO",
        cuenta_origen_id=remitente.id,
        cuenta_destino_id=None,
        cuenta_destino_externa=datos.referencia,
        beneficiario_nombre=datos.servicio,
        monto=datos.monto,
        concepto=concepto,
    )
    db.add(movimiento)
    db.commit()
    db.refresh(remitente)
    db.refresh(movimiento)

    return PagoServicioResponse(
        mensaje=f"Pago de {datos.servicio} realizado con éxito",
        folio=movimiento.folio,
        tipo_operacion="PAGO_SERVICIO",
        servicio=datos.servicio,
        referencia=datos.referencia,
        monto=movimiento.monto,
        nuevo_saldo=remitente.saldo,
        saldo_actual=remitente.saldo,
        creado_en=movimiento.creado_en,
    )
