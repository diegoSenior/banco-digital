"""Servicio de envío de comprobantes de transferencia por correo electrónico (SMTP)."""

from datetime import datetime
from decimal import Decimal
from email.message import EmailMessage
import html
import logging
import smtplib

from app.config import SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER

logger = logging.getLogger("nopalpay.email")


def _registrar_comprobante_consola(
    destinatario_email: str,
    folio: str,
    monto: Decimal,
    cuenta_destino: str,
    destinatario_nombre: str,
    concepto: str,
    fecha: datetime,
    motivo: str,
) -> None:
    """Imprime en consola el comprobante cuando no hay configuración SMTP o falla la conexión."""
    fecha_str = fecha.strftime("%Y-%m-%d %H:%M:%S")
    mensaje = (
        f"[COMPROBANTE NOPALPAY - {motivo}]\n"
        f"  Para: {destinatario_email}\n"
        f"  Folio: {folio}\n"
        f"  Monto: ${monto:,.2f} MXN\n"
        f"  Destino: {destinatario_nombre} ({cuenta_destino})\n"
        f"  Concepto: {concepto}\n"
        f"  Fecha: {fecha_str}"
    )
    logger.info(mensaje)
    print(mensaje, flush=True)


def enviar_comprobante_transferencia(
    destinatario_email: str,
    nombre_remitente: str,
    folio: str,
    monto: Decimal,
    cuenta_destino: str,
    destinatario_nombre: str,
    concepto: str,
    fecha: datetime,
) -> None:
    """Envía un comprobante HTML/texto vía SMTP; nunca propaga excepciones hacia el endpoint."""
    fecha_str = fecha.strftime("%d/%m/%Y %H:%M:%S")

    if not SMTP_USER:
        _registrar_comprobante_consola(
            destinatario_email=destinatario_email,
            folio=folio,
            monto=monto,
            cuenta_destino=cuenta_destino,
            destinatario_nombre=destinatario_nombre,
            concepto=concepto,
            fecha=fecha,
            motivo="SMTP_USER vacío (modo consola)",
        )
        return

    try:
        correo = EmailMessage()
        correo["Subject"] = f"NopalPay - Comprobante de transferencia {folio}"
        correo["From"] = SMTP_USER
        correo["To"] = destinatario_email

        cuerpo_texto = (
            f"Hola {nombre_remitente},\n\n"
            f"Tu transferencia en NopalPay fue realizada con éxito.\n\n"
            f"Folio: {folio}\n"
            f"Monto: ${monto:,.2f} MXN\n"
            f"Destinatario: {destinatario_nombre}\n"
            f"Cuenta destino: {cuenta_destino}\n"
            f"Concepto: {concepto}\n"
            f"Fecha: {fecha_str}\n\n"
            f"NopalPay - Tu lana bien blindada."
        )

        # Escapa valores dinámicos antes de incrustarlos en HTML
        remitente_html = html.escape(nombre_remitente)
        folio_html = html.escape(folio)
        destinatario_html = html.escape(destinatario_nombre)
        cuenta_html = html.escape(cuenta_destino)
        concepto_html = html.escape(concepto)

        cuerpo_html = f"""
        <html>
          <body style="font-family: Arial, sans-serif; background-color: #0b1210; color: #f8faf9; padding: 24px;">
            <div style="max-width: 540px; margin: 0 auto; background-color: #131f1b; border: 1px solid #1f7a4c; border-radius: 12px; padding: 24px;">
              <h2 style="color: #2ebd74; margin-top: 0;">NopalPay - Comprobante de Transferencia</h2>
              <p>Hola <strong>{remitente_html}</strong>, tu movimiento se procesó exitosamente:</p>
              <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
                <tr><td style="padding: 6px 0; color: #a3b8ae;">Folio:</td><td style="padding: 6px 0;"><strong>{folio_html}</strong></td></tr>
                <tr><td style="padding: 6px 0; color: #a3b8ae;">Monto:</td><td style="padding: 6px 0;"><strong>${monto:,.2f} MXN</strong></td></tr>
                <tr><td style="padding: 6px 0; color: #a3b8ae;">Destinatario:</td><td style="padding: 6px 0;">{destinatario_html}</td></tr>
                <tr><td style="padding: 6px 0; color: #a3b8ae;">Cuenta destino:</td><td style="padding: 6px 0;">{cuenta_html}</td></tr>
                <tr><td style="padding: 6px 0; color: #a3b8ae;">Concepto:</td><td style="padding: 6px 0;">{concepto_html}</td></tr>
                <tr><td style="padding: 6px 0; color: #a3b8ae;">Fecha:</td><td style="padding: 6px 0;">{fecha_str}</td></tr>
              </table>
              <p style="font-size: 12px; color: #a3b8ae; margin-bottom: 0;">NopalPay - Tu lana bien blindada.</p>
            </div>
          </body>
        </html>
        """

        correo.set_content(cuerpo_texto)
        correo.add_alternative(cuerpo_html, subtype="html")

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as servidor:
            servidor.ehlo()
            servidor.starttls()
            servidor.ehlo()
            if SMTP_PASSWORD:
                servidor.login(SMTP_USER, SMTP_PASSWORD)
            servidor.send_message(correo)

        logger.info("Comprobante %s enviado correctamente a %s", folio, destinatario_email)
    except Exception as error:
        logger.warning("No se pudo enviar el correo SMTP para %s: %s", folio, error)
        _registrar_comprobante_consola(
            destinatario_email=destinatario_email,
            folio=folio,
            monto=monto,
            cuenta_destino=cuenta_destino,
            destinatario_nombre=destinatario_nombre,
            concepto=concepto,
            fecha=fecha,
            motivo="Fallo de conexión SMTP (respaldo en consola)",
        )
