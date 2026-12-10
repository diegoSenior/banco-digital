"""Servicio centralizado de notificaciones por correo electrónico HTML vía SMTP (STARTTLS)."""

from datetime import datetime
from decimal import Decimal
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
import html
import logging
import smtplib

from app.config import (
    EMAIL_FROM_NAME,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USER,
)
from app.utils.time_utils import FORMATO_FECHA_CDMX, ahora_cdmx, formatear_fecha_cdmx

logger = logging.getLogger("nopalpay.email")


def _fecha_cdmx_str(fecha: datetime | None) -> str:
    """Devuelve la fecha formateada en hora oficial de Ciudad de México (DD/MM/YYYY HH:MM:SS)."""
    objetivo = fecha if fecha is not None else ahora_cdmx()
    return formatear_fecha_cdmx(objetivo, FORMATO_FECHA_CDMX)


def _formatear_mxn(monto: Decimal) -> str:
    """Formatea un monto Decimal con precisión exacta de dos decimales en pesos mexicanos."""
    return f"${monto:,.2f} MXN"


def _construir_html_nopalpay(
    titulo: str,
    saludo: str,
    introduccion: str,
    detalles: list[tuple[str, str]],
    etiqueta_destacada: str | None = None,
    valor_destacado: str | None = None,
    aviso_adicional: str | None = None,
    es_alerta_seguridad: bool = False,
) -> str:
    """Construye una plantilla HTML minimalista con fondo blanco y acentos en Verde Nopal (#15803D)."""
    titulo_html = html.escape(titulo)
    saludo_html = html.escape(saludo)
    intro_html = html.escape(introduccion)

    bloque_destacado = ""
    if etiqueta_destacada and valor_destacado:
        etiqueta_h = html.escape(etiqueta_destacada)
        valor_h = html.escape(valor_destacado)
        bloque_destacado = f"""
        <div style="background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 10px; padding: 16px; text-align: center; margin: 18px 0;">
          <div style="font-size: 11px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: #15803D; margin-bottom: 4px;">
            {etiqueta_h}
          </div>
          <div style="font-size: 24px; font-weight: 700; color: #0F172A;">
            {valor_h}
          </div>
        </div>
        """

    filas_html = []
    for clave, valor in detalles:
        clave_h = html.escape(clave)
        valor_h = html.escape(valor)
        filas_html.append(
            f"""
            <tr>
              <td style="padding: 9px 12px; border-bottom: 1px solid #E2E8F0; color: #64748B; font-size: 13px; width: 42%;">
                {clave_h}
              </td>
              <td style="padding: 9px 12px; border-bottom: 1px solid #E2E8F0; color: #0F172A; font-size: 13px; font-weight: 600; text-align: right;">
                {valor_h}
              </td>
            </tr>
            """
        )

    bloque_aviso = ""
    if aviso_adicional:
        aviso_h = html.escape(aviso_adicional)
        borde_aviso = "#FECACA" if es_alerta_seguridad else "#BBF7D0"
        fondo_aviso = "#FEF2F2" if es_alerta_seguridad else "#F8FAFC"
        color_aviso = "#991B1B" if es_alerta_seguridad else "#334155"
        bloque_aviso = f"""
        <div style="margin-top: 18px; padding: 12px 14px; background-color: {fondo_aviso}; border: 1px solid {borde_aviso}; border-radius: 8px; font-size: 12px; line-height: 1.5; color: {color_aviso};">
          {aviso_h}
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <title>{titulo_html}</title>
  </head>
  <body style="margin: 0; padding: 24px 12px; background-color: #F8FAFC; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif; color: #0F172A;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width: 580px; margin: 0 auto; background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px; overflow: hidden;">
      <tr>
        <td style="background-color: #15803D; padding: 20px 24px;">
          <div style="font-size: 20px; font-weight: 700; color: #FFFFFF; letter-spacing: -0.01em;">
            NopalPay
          </div>
          <div style="font-size: 12px; color: #DCFCE7; margin-top: 2px;">
            Banca Digital &bull; Ciudad de México
          </div>
        </td>
      </tr>
      <tr>
        <td style="padding: 24px;">
          <h1 style="margin: 0 0 12px 0; font-size: 18px; color: #0F172A;">
            {titulo_html}
          </h1>
          <p style="margin: 0 0 10px 0; font-size: 14px; color: #0F172A;">
            {saludo_html}
          </p>
          <p style="margin: 0 0 16px 0; font-size: 14px; line-height: 1.55; color: #475569;">
            {intro_html}
          </p>
          {bloque_destacado}
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse: collapse; margin-top: 8px; border-top: 1px solid #E2E8F0;">
            {''.join(filas_html)}
          </table>
          {bloque_aviso}
        </td>
      </tr>
      <tr>
        <td style="background-color: #FFFFFF; border-top: 1px solid #E2E8F0; padding: 16px 24px; text-align: center;">
          <p style="margin: 0; font-size: 11px; color: #64748B;">
            NopalPay Banca Digital &mdash; Tan segura que si intentan tocar tu lana, se espinan.
          </p>
          <p style="margin: 4px 0 0 0; font-size: 11px; color: #94A3B8;">
            Correo informativo automático. Si no reconoces esta actividad, contáctanos en soporte@nopalpay.mx.
          </p>
        </td>
      </tr>
    </table>
  </body>
</html>
"""


def _construir_texto_plano(
    titulo: str,
    saludo: str,
    introduccion: str,
    detalles: list[tuple[str, str]],
    aviso_adicional: str | None = None,
) -> str:
    """Genera una versión en texto plano equivalente para clientes sin soporte HTML."""
    lineas = [
        f"NopalPay - {titulo}",
        "=" * 48,
        saludo,
        "",
        introduccion,
        "",
    ]
    for clave, valor in detalles:
        lineas.append(f"- {clave}: {valor}")
    if aviso_adicional:
        lineas.extend(["", aviso_adicional])
    lineas.extend(["", "NopalPay Banca Digital - soporte@nopalpay.mx"])
    return "\n".join(lineas)


def _enviar_correo_html(
    destinatario_email: str,
    asunto: str,
    cuerpo_texto: str,
    cuerpo_html: str,
    etiqueta_evento: str,
    resumen_log: str,
) -> None:
    """Envía un correo MIME (texto + HTML) vía SMTP con STARTTLS de forma segura y no bloqueante.

    Si las credenciales SMTP no están configuradas o ocurre algún error de red,
    el evento se registra limpiamente en los logs sin interrumpir ninguna operación.
    """
    if not destinatario_email:
        logger.warning("[EMAIL %s] Destinatario vacío; se omite el envío.", etiqueta_evento)
        return

    if not SMTP_USER or not SMTP_PASSWORD:
        logger.info(
            "[EMAIL SIMULADO - SMTP sin configurar] Evento=%s | Para=%s | Asunto=%s | %s",
            etiqueta_evento,
            destinatario_email,
            asunto,
            resumen_log,
        )
        return

    try:
        mensaje = MIMEMultipart("alternative")
        mensaje["Subject"] = asunto
        mensaje["From"] = formataddr((EMAIL_FROM_NAME, SMTP_USER))
        mensaje["To"] = destinatario_email

        mensaje.attach(MIMEText(cuerpo_texto, "plain", "utf-8"))
        mensaje.attach(MIMEText(cuerpo_html, "html", "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as servidor:
            servidor.ehlo()
            servidor.starttls()
            servidor.ehlo()
            servidor.login(SMTP_USER, SMTP_PASSWORD)
            servidor.sendmail(SMTP_USER, [destinatario_email], mensaje.as_string())

        logger.info(
            "[EMAIL ENVIADO] Evento=%s | Para=%s | %s",
            etiqueta_evento,
            destinatario_email,
            resumen_log,
        )
    except Exception as error:
        logger.warning(
            "[EMAIL ERROR SMTP] Evento=%s | Para=%s | Motivo=%s | %s",
            etiqueta_evento,
            destinatario_email,
            error,
            resumen_log,
        )


def enviar_correo_bienvenida(
    destinatario_email: str,
    nombre_titular: str,
    numero_cuenta: str,
    clabe: str,
    saldo_inicial: Decimal,
    fecha: datetime | None = None,
) -> None:
    """Envía el correo de bienvenida tras registrar una nueva cuenta en NopalPay."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "¡Bienvenido a NopalPay!"
    saludo = f"Hola {nombre_titular},"
    intro = (
        "Tu cuenta bancaria digital en NopalPay fue creada exitosamente. "
        "Ya puedes recibir depósitos, consultar tu saldo y realizar operaciones de inmediato."
    )
    detalles = [
        ("Titular", nombre_titular),
        ("Número de cuenta", numero_cuenta),
        ("CLABE Interbancaria", clabe),
        ("Saldo inicial (bono)", _formatear_mxn(saldo_inicial)),
        ("Estatus KYC", "PENDIENTE (límite inicial $1,000.00 MXN)"),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    aviso = (
        "Aviso KYC: Mientras tu cuenta permanezca en estado PENDIENTE, tus transferencias tienen un límite "
        "máximo de $1,000.00 MXN por operación. Sube tu identificación oficial (INE o Pasaporte) desde tu panel "
        "para pasar a cuenta VERIFICADA y operar sin límite KYC."
    )
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        etiqueta_destacada="Bono de Bienvenida Acreditado",
        valor_destacado=_formatear_mxn(saldo_inicial),
        aviso_adicional=aviso,
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles, aviso)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto="Bienvenido a NopalPay - Tu nueva cuenta bancaria está lista",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="REGISTRO",
        resumen_log=f"Cuenta={numero_cuenta} CLABE={clabe} FechaCDMX={fecha_str}",
    )


def enviar_correo_kyc_verificado(
    destinatario_email: str,
    nombre_titular: str,
    numero_cuenta: str,
    fecha: datetime | None = None,
) -> None:
    """Envía confirmación cuando el expediente KYC es validado y la cuenta pasa a VERIFICADA."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "Expediente KYC Verificado"
    saludo = f"Hola {nombre_titular},"
    intro = (
        "Validamos correctamente tu documento de identificación oficial. "
        "Tu cuenta NopalPay ahora se encuentra en estatus VERIFICADA y ya puedes realizar operaciones sin límite KYC."
    )
    detalles = [
        ("Titular", nombre_titular),
        ("Número de cuenta", numero_cuenta),
        ("Nuevo estatus KYC", "VERIFICADA"),
        ("Límite operativo", "Operaciones sin límite KYC"),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    aviso = (
        "Gracias por mantener tu expediente actualizado. Tu identidad y tus recursos se encuentran protegidos "
        "bajo nuestros controles de seguridad bancaria."
    )
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        etiqueta_destacada="Estatus de Cuenta",
        valor_destacado="VERIFICADA",
        aviso_adicional=aviso,
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles, aviso)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto="NopalPay - Tu cuenta ha sido VERIFICADA",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="KYC_VERIFICADO",
        resumen_log=f"Cuenta={numero_cuenta} Estatus=VERIFICADA FechaCDMX={fecha_str}",
    )


def enviar_comprobante_transferencia_interna_emisor(
    destinatario_email: str,
    nombre_emisor: str,
    folio: str,
    monto: Decimal,
    destinatario_nombre: str,
    cuenta_destino: str,
    concepto: str,
    saldo_restante: Decimal,
    fecha: datetime | None = None,
) -> None:
    """Envía al emisor el comprobante de cargo de una transferencia interna NopalPay."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "Comprobante de Transferencia NopalPay"
    saludo = f"Hola {nombre_emisor},"
    intro = "Tu transferencia interna NopalPay se procesó de forma inmediata."
    detalles = [
        ("Folio de operación", folio),
        ("Tipo de operación", "Transferencia Interna NopalPay"),
        ("Destinatario", destinatario_nombre),
        ("Cuenta destino", cuenta_destino),
        ("Concepto", concepto),
        ("Monto enviado", f"-{_formatear_mxn(monto)}"),
        ("Saldo restante", _formatear_mxn(saldo_restante)),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        etiqueta_destacada="Monto Transferido",
        valor_destacado=f"-{_formatear_mxn(monto)}",
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto=f"NopalPay - Comprobante de transferencia {folio}",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="TRANSFERENCIA_INTERNA_EMISOR",
        resumen_log=f"Folio={folio} Monto={monto:.2f} SaldoRestante={saldo_restante:.2f} FechaCDMX={fecha_str}",
    )


def enviar_notificacion_abono_recibido(
    destinatario_email: str,
    nombre_receptor: str,
    folio: str,
    monto: Decimal,
    remitente_nombre: str,
    cuenta_origen: str,
    concepto: str,
    nuevo_saldo: Decimal,
    fecha: datetime | None = None,
) -> None:
    """Envía al receptor la notificación de abono recibido por transferencia interna NopalPay."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "¡Recibiste un Abono en tu Cuenta!"
    saludo = f"Hola {nombre_receptor},"
    intro = "Se ha acreditado una transferencia interna en tu cuenta NopalPay."
    detalles = [
        ("Folio de operación", folio),
        ("Tipo de operación", "Abono Recibido NopalPay"),
        ("Remitente", remitente_nombre),
        ("Cuenta origen", cuenta_origen),
        ("Concepto", concepto),
        ("Monto recibido", f"+{_formatear_mxn(monto)}"),
        ("Saldo disponible actual", _formatear_mxn(nuevo_saldo)),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        etiqueta_destacada="Monto Recibido",
        valor_destacado=f"+{_formatear_mxn(monto)}",
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto=f"NopalPay - Recibiste {_formatear_mxn(monto)} (Folio {folio})",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="TRANSFERENCIA_INTERNA_RECEPTOR",
        resumen_log=f"Folio={folio} Monto={monto:.2f} NuevoSaldo={nuevo_saldo:.2f} FechaCDMX={fecha_str}",
    )


def enviar_comprobante_spei(
    destinatario_email: str,
    nombre_emisor: str,
    folio: str,
    monto: Decimal,
    clabe_destino: str,
    beneficiario_nombre: str,
    concepto: str,
    saldo_restante: Decimal,
    fecha: datetime | None = None,
) -> None:
    """Envía comprobante de transferencia interbancaria SPEI externa."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "Comprobante de Envío SPEI Interbancario"
    saludo = f"Hola {nombre_emisor},"
    intro = "Tu transferencia interbancaria SPEI fue procesada exitosamente."
    detalles = [
        ("Folio de rastreo", folio),
        ("Tipo de operación", "Transferencia SPEI Externa"),
        ("Beneficiario", beneficiario_nombre),
        ("CLABE / Cuenta destino", clabe_destino),
        ("Concepto", concepto),
        ("Monto enviado", f"-{_formatear_mxn(monto)}"),
        ("Saldo restante", _formatear_mxn(saldo_restante)),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        etiqueta_destacada="Envío SPEI Realizado",
        valor_destacado=f"-{_formatear_mxn(monto)}",
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto=f"NopalPay - Comprobante SPEI {folio}",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="TRANSFERENCIA_SPEI",
        resumen_log=f"Folio={folio} CLABE={clabe_destino} Monto={monto:.2f} FechaCDMX={fecha_str}",
    )


def enviar_comprobante_pago_servicio(
    destinatario_email: str,
    nombre_titular: str,
    folio: str,
    servicio: str,
    referencia: str,
    monto: Decimal,
    saldo_restante: Decimal,
    fecha: datetime | None = None,
) -> None:
    """Envía comprobante de pago de servicio (CFE Luz, Agua CDMX, etc.)."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "Comprobante de Pago de Servicio"
    saludo = f"Hola {nombre_titular},"
    intro = f"Tu pago del servicio {servicio} fue aplicado correctamente."
    detalles = [
        ("Folio de operación", folio),
        ("Servicio", servicio),
        ("Referencia / Contrato", referencia),
        ("Monto pagado", f"-{_formatear_mxn(monto)}"),
        ("Saldo restante", _formatear_mxn(saldo_restante)),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        etiqueta_destacada="Pago Aplicado",
        valor_destacado=f"-{_formatear_mxn(monto)}",
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto=f"NopalPay - Comprobante de pago {servicio} ({folio})",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="PAGO_SERVICIO",
        resumen_log=f"Folio={folio} Servicio={servicio} Ref={referencia} Monto={monto:.2f} FechaCDMX={fecha_str}",
    )


def enviar_notificacion_descarga_reporte(
    destinatario_email: str,
    nombre_titular: str,
    numero_cuenta: str,
    tipo_documento: str,
    fecha: datetime | None = None,
) -> None:
    """Envía notificación de seguridad cuando se descarga un reporte oficial de la cuenta."""
    fecha_str = _fecha_cdmx_str(fecha)
    titulo = "Alerta de Seguridad: Descarga de Reporte Oficial"
    saludo = f"Hola {nombre_titular},"
    intro = (
        "Te informamos que se generó y descargó un documento oficial asociado a tu cuenta NopalPay."
    )
    detalles = [
        ("Documento generado", tipo_documento),
        ("Titular", nombre_titular),
        ("Número de cuenta", numero_cuenta),
        ("Fecha y hora (CDMX)", fecha_str),
    ]
    aviso = (
        "Si tú realizaste esta descarga, no necesitas hacer nada. En caso de no reconocer esta actividad, "
        "cambia tu contraseña de inmediato y comunícate con nuestro equipo en soporte@nopalpay.mx."
    )
    cuerpo_html = _construir_html_nopalpay(
        titulo=titulo,
        saludo=saludo,
        introduccion=intro,
        detalles=detalles,
        aviso_adicional=aviso,
        es_alerta_seguridad=True,
    )
    cuerpo_texto = _construir_texto_plano(titulo, saludo, intro, detalles, aviso)
    _enviar_correo_html(
        destinatario_email=destinatario_email,
        asunto=f"NopalPay - Aviso de seguridad: descarga de {tipo_documento}",
        cuerpo_texto=cuerpo_texto,
        cuerpo_html=cuerpo_html,
        etiqueta_evento="DESCARGA_REPORTE",
        resumen_log=f"Cuenta={numero_cuenta} Documento={tipo_documento} FechaCDMX={fecha_str}",
    )
