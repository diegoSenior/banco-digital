"""Rutas para transferencias universales: internas NopalPay y externas SPEI."""

from decimal import Decimal
import re
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Movimiento, Usuario
from app.schemas import TransferenciaRequest, TransferenciaResponse
from app.security import get_current_user
from app.services.email_service import (
    enviar_comprobante_spei,
    enviar_comprobante_transferencia_interna_emisor,
    enviar_notificacion_abono_recibido,
)

router = APIRouter(tags=["Transferencias"])

LIMITE_KYC_PENDIENTE = Decimal("1000.00")


@router.post(
    "/api/transferencias",
    response_model=TransferenciaResponse,
    status_code=status.HTTP_201_CREATED,
)
def realizar_transferencia(
    datos: TransferenciaRequest,
    background_tasks: BackgroundTasks,
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ejecuta una transferencia interna atómica o una transferencia SPEI externa."""
    # Valida formato numérico de 10 a 18 dígitos (cuenta, tarjeta o CLABE); letras/símbolos -> HTTP 400
    if not re.fullmatch(r"\d{10,18}", datos.cuenta_destino):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cuenta destino inválida: debe tener entre 10 y 18 dígitos numéricos (sin letras ni símbolos).",
        )

    # Regla de límite KYC para cuentas PENDIENTE
    if usuario_actual.estado_kyc == "PENDIENTE" and datos.monto > LIMITE_KYC_PENDIENTE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta no verificada: sube tu identificación oficial para transferir más de $1,000.00 MXN",
        )

    # Busca si el destino corresponde a una cuenta o CLABE interna de NopalPay
    destino_interno = None
    if len(datos.cuenta_destino) in (10, 18):
        destino_interno = (
            db.query(Usuario.id)
            .filter(
                (Usuario.numero_cuenta == datos.cuenta_destino)
                | (Usuario.clabe == datos.cuenta_destino)
            )
            .first()
        )

    folio = f"NP-{uuid.uuid4().hex[:8].upper()}"
    destinatario: Usuario | None = None

    if destino_interno:
        # Impide transferir hacia la propia cuenta
        if datos.cuenta_destino in (usuario_actual.numero_cuenta, usuario_actual.clabe) or destino_interno.id == usuario_actual.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No puedes realizar una transferencia a tu propia cuenta",
            )

        # Bloqueo ordenado por ID con populate_existing para refrescar los valores reales tras el bloqueo
        ids_ordenados = sorted([usuario_actual.id, destino_interno.id])
        filas_bloqueadas = (
            db.query(Usuario)
            .filter(Usuario.id.in_(ids_ordenados))
            .order_by(Usuario.id.asc())
            .with_for_update()
            .populate_existing()
            .all()
        )
        mapa = {u.id: u for u in filas_bloqueadas}
        remitente = mapa.get(usuario_actual.id)
        destinatario = mapa.get(destino_interno.id)

        if not remitente or not destinatario:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No fue posible localizar las cuentas para completar la transferencia",
            )

        if remitente.estado_kyc == "PENDIENTE" and datos.monto > LIMITE_KYC_PENDIENTE:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cuenta no verificada: sube tu identificación oficial para transferir más de $1,000.00 MXN",
            )

        if remitente.saldo < datos.monto:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Saldo insuficiente para realizar esta transferencia",
            )

        remitente.saldo = remitente.saldo - datos.monto
        destinatario.saldo = destinatario.saldo + datos.monto
        nombre_destino = destinatario.nombre_completo
        tipo_operacion = "TRANSFERENCIA_INTERNA"

        movimiento = Movimiento(
            folio=folio,
            tipo=tipo_operacion,
            cuenta_origen_id=remitente.id,
            cuenta_destino_id=destinatario.id,
            beneficiario_nombre=nombre_destino,
            monto=datos.monto,
            concepto=datos.concepto,
        )
    else:
        # Transferencia SPEI externa (10 a 18 dígitos fuera de NopalPay) con refresco tras el bloqueo
        remitente = (
            db.query(Usuario)
            .filter(Usuario.id == usuario_actual.id)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if not remitente:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No fue posible localizar tu cuenta",
            )

        if remitente.estado_kyc == "PENDIENTE" and datos.monto > LIMITE_KYC_PENDIENTE:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cuenta no verificada: sube tu identificación oficial para transferir más de $1,000.00 MXN",
            )

        if remitente.saldo < datos.monto:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Saldo insuficiente para realizar esta transferencia SPEI",
            )

        remitente.saldo = remitente.saldo - datos.monto
        nombre_destino = datos.beneficiario or "Beneficiario SPEI"
        tipo_operacion = "TRANSFERENCIA_SPEI"

        movimiento = Movimiento(
            folio=folio,
            tipo=tipo_operacion,
            cuenta_origen_id=remitente.id,
            cuenta_destino_id=None,
            cuenta_destino_externa=datos.cuenta_destino,
            beneficiario_nombre=nombre_destino,
            monto=datos.monto,
            concepto=datos.concepto,
        )

    db.add(movimiento)
    db.commit()
    db.refresh(remitente)
    if destinatario is not None:
        db.refresh(destinatario)
    db.refresh(movimiento)

    # Notificaciones en segundo plano sin bloquear el 201 Created ni pruebas de carga
    concepto_final = movimiento.concepto or (
        "Transferencia SPEI" if tipo_operacion == "TRANSFERENCIA_SPEI" else "Transferencia NopalPay"
    )
    if tipo_operacion == "TRANSFERENCIA_INTERNA" and destinatario is not None:
        background_tasks.add_task(
            enviar_comprobante_transferencia_interna_emisor,
            destinatario_email=remitente.email,
            nombre_emisor=remitente.nombre_completo,
            folio=movimiento.folio,
            monto=movimiento.monto,
            destinatario_nombre=destinatario.nombre_completo,
            cuenta_destino=datos.cuenta_destino,
            concepto=concepto_final,
            saldo_restante=remitente.saldo,
            fecha=movimiento.creado_en,
        )
        background_tasks.add_task(
            enviar_notificacion_abono_recibido,
            destinatario_email=destinatario.email,
            nombre_receptor=destinatario.nombre_completo,
            folio=movimiento.folio,
            monto=movimiento.monto,
            remitente_nombre=remitente.nombre_completo,
            cuenta_origen=remitente.numero_cuenta,
            concepto=concepto_final,
            nuevo_saldo=destinatario.saldo,
            fecha=movimiento.creado_en,
        )
    else:
        background_tasks.add_task(
            enviar_comprobante_spei,
            destinatario_email=remitente.email,
            nombre_emisor=remitente.nombre_completo,
            folio=movimiento.folio,
            monto=movimiento.monto,
            clabe_destino=datos.cuenta_destino,
            beneficiario_nombre=nombre_destino,
            concepto=concepto_final,
            saldo_restante=remitente.saldo,
            fecha=movimiento.creado_en,
        )

    mensaje = (
        f"Transferencia SPEI enviada a {nombre_destino}"
        if tipo_operacion == "TRANSFERENCIA_SPEI"
        else f"Transferencia NopalPay enviada a {nombre_destino}"
    )

    return TransferenciaResponse(
        mensaje=mensaje,
        folio=movimiento.folio,
        tipo_operacion=tipo_operacion,
        monto=movimiento.monto,
        concepto=movimiento.concepto or "Transferencia NopalPay",
        cuenta_destino=datos.cuenta_destino,
        destinatario=nombre_destino,
        nuevo_saldo=remitente.saldo,
        saldo_actual=remitente.saldo,
        creado_en=movimiento.creado_en,
    )
