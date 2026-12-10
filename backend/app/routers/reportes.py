"""Rutas para generación y descarga de reportes financieros en PDF, Excel y Word."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Movimiento, Usuario
from app.security import get_current_user
from app.services.email_service import enviar_notificacion_descarga_reporte
from app.services.export_service import generar_constancia_word, generar_movimientos_excel
from app.services.movimientos_service import obtener_historial_usuario
from app.services.pdf_service import generar_estado_cuenta_pdf, generar_ticket_movimiento_pdf
from app.utils.time_utils import ahora_cdmx

router = APIRouter(tags=["Reportes"])


@router.get("/api/reportes/estado-cuenta.pdf")
def descargar_estado_cuenta_pdf(
    background_tasks: BackgroundTasks,
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Genera y descarga el estado de cuenta oficial en PDF exclusivamente del usuario del JWT."""
    movimientos = obtener_historial_usuario(db, usuario_actual.id)
    pdf_bytes = generar_estado_cuenta_pdf(usuario_actual, movimientos)

    background_tasks.add_task(
        enviar_notificacion_descarga_reporte,
        destinatario_email=usuario_actual.email,
        nombre_titular=usuario_actual.nombre_completo,
        numero_cuenta=usuario_actual.numero_cuenta,
        tipo_documento="Estado de Cuenta Oficial (PDF)",
        fecha=ahora_cdmx(),
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="estado-cuenta-{usuario_actual.numero_cuenta}.pdf"'
        },
    )


@router.get("/api/reportes/movimientos.xlsx")
def descargar_movimientos_excel(
    background_tasks: BackgroundTasks,
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Exporta el historial de movimientos del usuario autenticado en un archivo Excel (.xlsx)."""
    movimientos = obtener_historial_usuario(db, usuario_actual.id)
    excel_bytes = generar_movimientos_excel(usuario_actual, movimientos)

    background_tasks.add_task(
        enviar_notificacion_descarga_reporte,
        destinatario_email=usuario_actual.email,
        nombre_titular=usuario_actual.nombre_completo,
        numero_cuenta=usuario_actual.numero_cuenta,
        tipo_documento="Exportación de Movimientos (Excel .xlsx)",
        fecha=ahora_cdmx(),
    )

    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="movimientos-{usuario_actual.numero_cuenta}.xlsx"'
        },
    )


@router.get("/api/reportes/constancia.docx")
def descargar_constancia_word(
    background_tasks: BackgroundTasks,
    usuario_actual: Usuario = Depends(get_current_user),
):
    """Genera y descarga una constancia bancaria oficial en Word (.docx) del titular autenticado."""
    docx_bytes = generar_constancia_word(usuario_actual)

    background_tasks.add_task(
        enviar_notificacion_descarga_reporte,
        destinatario_email=usuario_actual.email,
        nombre_titular=usuario_actual.nombre_completo,
        numero_cuenta=usuario_actual.numero_cuenta,
        tipo_documento="Constancia Bancaria Oficial (Word .docx)",
        fecha=ahora_cdmx(),
    )

    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="constancia-{usuario_actual.numero_cuenta}.docx"'
        },
    )


@router.get("/api/movimientos/{folio}/ticket.pdf")
def descargar_ticket_movimiento_pdf(
    folio: str,
    usuario_actual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Genera y descarga el ticket PDF individual únicamente si el usuario es emisor o receptor."""
    mov = (
        db.query(Movimiento)
        .options(
            joinedload(Movimiento.cuenta_origen),
            joinedload(Movimiento.cuenta_destino),
        )
        .filter(Movimiento.folio == folio.strip())
        .first()
    )
    if mov is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró un movimiento con ese folio",
        )

    if usuario_actual.id not in (mov.cuenta_origen_id, mov.cuenta_destino_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para descargar el ticket de este movimiento",
        )

    pdf_bytes = generar_ticket_movimiento_pdf(mov, usuario_actual)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="ticket-{mov.folio}.pdf"'
        },
    )
