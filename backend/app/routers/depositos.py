"""Rutas para abonos y recargas de saldo en NopalPay."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Movimiento, Usuario
from app.schemas import DepositoRequest, DepositoResponse
from app.security import get_current_user

router = APIRouter(tags=["Depósitos"])


@router.post(
    "/api/depositos",
    response_model=DepositoResponse,
    status_code=status.HTTP_201_CREATED,
)
def abonar_saldo(
    datos: DepositoRequest,
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Abona saldo entre $1.00 y $50,000.00 MXN a la cuenta propia generando movimiento DEPOSITO."""
    titular = (
        db.query(Usuario)
        .filter(Usuario.id == usuario_actual.id)
        .with_for_update()
        .populate_existing()
        .first()
    )
    if not titular:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cuenta de usuario no encontrada",
        )

    folio = f"NP-{uuid.uuid4().hex[:8].upper()}"
    titular.saldo = titular.saldo + datos.monto

    movimiento = Movimiento(
        folio=folio,
        tipo="DEPOSITO",
        cuenta_origen_id=None,
        cuenta_destino_id=titular.id,
        beneficiario_nombre=titular.nombre_completo,
        monto=datos.monto,
        concepto=datos.concepto,
    )
    db.add(movimiento)
    db.commit()
    db.refresh(titular)
    db.refresh(movimiento)

    return DepositoResponse(
        mensaje="Recarga de saldo aplicada exitosamente",
        folio=movimiento.folio,
        tipo_operacion="DEPOSITO",
        monto=movimiento.monto,
        concepto=movimiento.concepto or "Depósito / Recarga NopalPay",
        nuevo_saldo=titular.saldo,
        saldo_actual=titular.saldo,
        creado_en=movimiento.creado_en,
    )
