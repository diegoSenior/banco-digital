"""Servicio de generación de estados de cuenta y tickets individuales en PDF usando fpdf2."""

from decimal import Decimal
import hashlib

from fpdf import FPDF

from app.config import SECRET_KEY
from app.models import Movimiento, Usuario
from app.schemas import MovimientoResponse
from app.utils.time_utils import FORMATO_FECHA_CDMX, ahora_cdmx, formatear_fecha_cdmx


def _texto_pdf(texto: str | None) -> str:
    """Convierte texto a Latin-1 seguro para las fuentes integradas de FPDF."""
    if not texto:
        return ""
    reemplazos = {
        "—": "-",
        "–": "-",
        "“": '"',
        "”": '"',
        "‘": "'",
        "’": "'",
        "€": "EUR",
        "•": "-",
    }
    limpio = texto
    for origen, destino in reemplazos.items():
        limpio = limpio.replace(origen, destino)
    return limpio.encode("latin-1", "replace").decode("latin-1")


def _dibujar_nopal_vectorial(pdf: FPDF, x: float, y: float, escala: float = 1.0) -> None:
    """Dibuja el logotipo geométrico del nopal con primitivas vectoriales de fpdf2."""
    # Recuadro base en verde oscuro elegante
    pdf.set_fill_color(22, 101, 52)
    pdf.rect(x, y, 13 * escala, 13 * escala, style="F", round_corners=True, corner_radius=2.5 * escala)

    # Penca central blanca
    pdf.set_fill_color(255, 255, 255)
    pdf.rect(x + 5.2 * escala, y + 3.2 * escala, 2.6 * escala, 7.0 * escala, style="F", round_corners=True, corner_radius=1.2 * escala)

    # Penca izquierda
    pdf.rect(x + 2.8 * escala, y + 4.8 * escala, 2.0 * escala, 4.0 * escala, style="F", round_corners=True, corner_radius=0.9 * escala)

    # Penca derecha
    pdf.rect(x + 8.2 * escala, y + 4.2 * escala, 2.0 * escala, 4.0 * escala, style="F", round_corners=True, corner_radius=0.9 * escala)

    # Tuna superior en verde menta claro
    pdf.set_fill_color(187, 247, 208)
    pdf.circle(x + 6.5 * escala, y + 2.4 * escala, 0.7 * escala, style="F")


class EstadoCuentaPDF(FPDF):
    """Documento PDF institucional de Estado de Cuenta Digital NopalPay."""

    def __init__(self, fecha_emision: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.fecha_emision = fecha_emision

    def header(self) -> None:
        """Dibuja la banda superior Verde Nopal (#15803D), logotipo vectorial y título."""
        self.set_fill_color(21, 128, 61)
        self.rect(0, 0, 210, 30, style="F")

        _dibujar_nopal_vectorial(self, x=10, y=8.5, escala=1.0)

        self.set_xy(26, 7.5)
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 18)
        self.cell(90, 8, _texto_pdf("NopalPay"))

        self.set_xy(26, 16)
        self.set_font("Helvetica", "", 10)
        self.set_text_color(220, 252, 231)
        self.cell(90, 6, _texto_pdf("Estado de Cuenta Digital"))

        self.set_xy(125, 10)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(255, 255, 255)
        self.cell(75, 5, _texto_pdf(f"Emisión: {self.fecha_emision}"), align="R")

        self.set_xy(125, 16)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(220, 252, 231)
        self.cell(75, 5, _texto_pdf("Tan segura que si intentan tocar tu lana, se espinan."), align="R")

        self.set_y(36)

    def footer(self) -> None:
        """Pie de página con fecha de emisión, validación electrónica y paginación."""
        self.set_y(-15)
        self.set_draw_color(226, 232, 240)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "I", 7.5)
        self.set_text_color(100, 116, 139)
        self.cell(
            125,
            6,
            _texto_pdf(f"Validación electrónica NopalPay | Emitido el {self.fecha_emision}"),
            align="L",
        )
        self.cell(65, 6, _texto_pdf(f"Página {self.page_no()}/{{nb}}"), align="R")


def generar_estado_cuenta_pdf(usuario: Usuario, movimientos: list[MovimientoResponse]) -> bytes:
    """Construye el estado de cuenta bancario profesional con dos tarjetas paralelas y tabla estilizada."""
    fecha_emision = ahora_cdmx().strftime(FORMATO_FECHA_CDMX)
    pdf = EstadoCuentaPDF(fecha_emision=fecha_emision)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    total_ingresos = sum((m.monto for m in movimientos if m.es_ingreso), Decimal("0.00"))
    total_egresos = sum((m.monto for m in movimientos if not m.es_ingreso), Decimal("0.00"))

    # Dos tarjetas paralelas con bordes suaves redondeados
    y_tarjetas = 36
    alto_tarjetas = 46

    # Tarjeta izquierda: Datos del Titular
    pdf.set_fill_color(255, 255, 255)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(10, y_tarjetas, 92, alto_tarjetas, style="DF", round_corners=True, corner_radius=3)

    pdf.set_xy(14, y_tarjetas + 4)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(21, 128, 61)
    pdf.cell(84, 5, _texto_pdf("DATOS DEL TITULAR"))

    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 23, 42)
    pdf.set_xy(14, y_tarjetas + 11)
    pdf.cell(84, 5.5, _texto_pdf(usuario.nombre_completo[:36]))

    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(71, 85, 105)
    pdf.set_xy(14, y_tarjetas + 18)
    pdf.cell(84, 5, _texto_pdf(f"Correo: {usuario.email[:36]}"))
    pdf.set_xy(14, y_tarjetas + 24)
    pdf.cell(84, 5, _texto_pdf(f"Cuenta: {usuario.numero_cuenta}"))
    pdf.set_xy(14, y_tarjetas + 30)
    pdf.cell(84, 5, _texto_pdf(f"CLABE: {usuario.clabe}"))

    pdf.set_xy(14, y_tarjetas + 36)
    pdf.set_font("Helvetica", "B", 8.5)
    if usuario.estado_kyc == "VERIFICADA":
        pdf.set_text_color(21, 128, 61)
    else:
        pdf.set_text_color(220, 38, 38)
    pdf.cell(84, 5, _texto_pdf(f"Estatus KYC: {usuario.estado_kyc}"))

    # Tarjeta derecha: Resumen del Periodo
    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(108, y_tarjetas, 92, alto_tarjetas, style="DF", round_corners=True, corner_radius=3)

    pdf.set_xy(112, y_tarjetas + 4)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(21, 128, 61)
    pdf.cell(84, 5, _texto_pdf("RESUMEN DEL PERIODO"))

    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(71, 85, 105)
    pdf.set_xy(112, y_tarjetas + 12)
    pdf.cell(42, 5.5, _texto_pdf("Total Ingresos:"))
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(21, 128, 61)
    pdf.cell(42, 5.5, _texto_pdf(f"+${total_ingresos:,.2f} MXN"), align="R")

    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(71, 85, 105)
    pdf.set_xy(112, y_tarjetas + 19)
    pdf.cell(42, 5.5, _texto_pdf("Total Egresos:"))
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(220, 38, 38)
    pdf.cell(42, 5.5, _texto_pdf(f"-${total_egresos:,.2f} MXN"), align="R")

    # Separador interno y Saldo Disponible destacado
    pdf.set_draw_color(226, 232, 240)
    pdf.line(112, y_tarjetas + 27, 196, y_tarjetas + 27)

    pdf.set_xy(112, y_tarjetas + 29.5)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(84, 5, _texto_pdf("SALDO DISPONIBLE"))

    pdf.set_xy(112, y_tarjetas + 35)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(84, 7, _texto_pdf(f"${usuario.saldo:,.2f} MXN"))

    # Título de la tabla de movimientos
    pdf.set_y(90)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(120, 7, _texto_pdf("Detalle de Movimientos"))
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(70, 7, _texto_pdf(f"{len(movimientos)} operaciones"), align="R")
    pdf.ln(8)

    # Encabezado de tabla en verde oscuro (#166534)
    anchos = [35, 27, 94, 34]
    titulos = ["Fecha (CDMX)", "Folio", "Descripción / Destino", "Monto"]

    def _dibujar_cabecera_tabla() -> None:
        pdf.set_fill_color(22, 101, 52)
        pdf.set_text_color(255, 255, 255)
        pdf.set_draw_color(22, 101, 52)
        pdf.set_font("Helvetica", "B", 8.5)
        for ancho, titulo in zip(anchos, titulos):
            alineacion = "R" if titulo == "Monto" else "L"
            pdf.cell(ancho, 8, _texto_pdf(titulo), border=1, align=alineacion, fill=True)
        pdf.ln()

    _dibujar_cabecera_tabla()

    if not movimientos:
        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(226, 232, 240)
        pdf.set_text_color(100, 116, 139)
        pdf.set_font("Helvetica", "I", 9)
        pdf.cell(190, 10, _texto_pdf("No existen movimientos registrados en esta cuenta."), border=1, align="C", fill=True)
        return bytes(pdf.output())

    for indice, mov in enumerate(movimientos):
        if pdf.get_y() > 264:
            pdf.add_page()
            _dibujar_cabecera_tabla()

        # Filas alternadas (#F8FAFC y blanco)
        if indice % 2 == 0:
            pdf.set_fill_color(248, 250, 252)
        else:
            pdf.set_fill_color(255, 255, 255)
        pdf.set_draw_color(226, 232, 240)

        fecha_fmt = formatear_fecha_cdmx(mov.creado_en)
        contraparte = mov.contraparte_nombre or "NopalPay"
        concepto = mov.concepto or "Operación NopalPay"
        descripcion = f"{contraparte} - {concepto}"
        if len(descripcion) > 52:
            descripcion = descripcion[:49] + "..."

        signo = "+" if mov.es_ingreso else "-"
        monto_fmt = f"{signo}${mov.monto:,.2f}"

        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(anchos[0], 7.5, _texto_pdf(fecha_fmt), border=1, fill=True)
        pdf.set_font("Helvetica", "B", 8)
        pdf.cell(anchos[1], 7.5, _texto_pdf(mov.folio[:14]), border=1, fill=True)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(anchos[2], 7.5, _texto_pdf(descripcion), border=1, fill=True)

        pdf.set_font("Helvetica", "B", 8.5)
        if mov.es_ingreso:
            pdf.set_text_color(21, 128, 61)
        else:
            pdf.set_text_color(220, 38, 38)
        pdf.cell(anchos[3], 7.5, _texto_pdf(monto_fmt), border=1, align="R", fill=True)
        pdf.ln()

    return bytes(pdf.output())


def generar_ticket_movimiento_pdf(mov: Movimiento, usuario: Usuario) -> bytes:
    """Genera un ticket individual tipo recibo bancario NopalPay con sello digital."""
    pdf = FPDF(orientation="P", unit="mm", format="A5")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    # Encabezado Verde Nopal
    pdf.set_fill_color(21, 128, 61)
    pdf.rect(0, 0, 148, 28, style="F")
    _dibujar_nopal_vectorial(pdf, x=10, y=7.5, escala=0.95)

    pdf.set_xy(25, 7)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(110, 7, _texto_pdf("NopalPay"))

    pdf.set_xy(25, 14.5)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(220, 252, 231)
    pdf.cell(110, 5, _texto_pdf("Comprobante Electrónico de Operación"))

    # Tarjeta principal del recibo
    pdf.set_fill_color(255, 255, 255)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(10, 34, 128, 134, style="DF", round_corners=True, corner_radius=3)

    etiquetas_tipo = {
        "TRANSFERENCIA_INTERNA": "Transferencia Interna NopalPay",
        "TRANSFERENCIA_SPEI": "Transferencia SPEI Externa",
        "PAGO_SERVICIO": "Pago de Servicio",
        "DEPOSITO": "Depósito / Recarga de Saldo",
    }
    tipo_op = mov.tipo or "TRANSFERENCIA_INTERNA"
    nombre_op = etiquetas_tipo.get(tipo_op, "Movimiento Bancario")

    es_ingreso = (
        tipo_op == "DEPOSITO"
        or (tipo_op == "TRANSFERENCIA_INTERNA" and mov.cuenta_destino_id == usuario.id)
    )
    signo = "+" if es_ingreso else "-"

    # Monto destacado
    pdf.set_xy(14, 40)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(120, 5, _texto_pdf("MONTO DE LA OPERACIÓN"), align="C")

    pdf.set_xy(14, 46)
    pdf.set_font("Helvetica", "B", 20)
    if es_ingreso:
        pdf.set_text_color(21, 128, 61)
    else:
        pdf.set_text_color(15, 23, 42)
    pdf.cell(120, 10, _texto_pdf(f"{signo}${mov.monto:,.2f} MXN"), align="C")

    pdf.set_xy(14, 57)
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(21, 128, 61)
    pdf.cell(120, 5, _texto_pdf(nombre_op), align="C")

    pdf.set_draw_color(226, 232, 240)
    pdf.line(16, 65, 132, 65)

    # Detalles del movimiento en hora oficial de Ciudad de México
    fecha_fmt = formatear_fecha_cdmx(mov.creado_en)
    origen_txt = mov.cuenta_origen.nombre_completo if mov.cuenta_origen else "NopalPay / Abono directo"
    if tipo_op == "PAGO_SERVICIO":
        destino_txt = f"{mov.beneficiario_nombre or 'Servicio'} (Ref. {mov.cuenta_destino_externa or '-'})"
    elif tipo_op == "TRANSFERENCIA_SPEI":
        destino_txt = f"{mov.beneficiario_nombre or 'Beneficiario SPEI'} ({mov.cuenta_destino_externa or '-'})"
    elif tipo_op == "DEPOSITO":
        destino_txt = f"{usuario.nombre_completo} (Cuenta {usuario.numero_cuenta})"
    else:
        destino_txt = mov.cuenta_destino.nombre_completo if mov.cuenta_destino else (mov.beneficiario_nombre or "-")

    filas = [
        ("Folio de rastreo:", mov.folio),
        ("Fecha y hora:", fecha_fmt),
        ("Cuenta origen:", origen_txt),
        ("Destino / Servicio:", destino_txt),
        ("Concepto:", mov.concepto or "-"),
        ("Titular que consulta:", f"{usuario.nombre_completo} ({usuario.numero_cuenta})"),
    ]

    y_actual = 70
    for etiqueta, valor in filas:
        pdf.set_xy(16, y_actual)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(40, 6, _texto_pdf(etiqueta))

        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(76, 5.5, _texto_pdf(valor[:75]))
        y_actual = max(y_actual + 8.5, pdf.get_y() + 2)

    # Sello digital criptográfico
    cadena_sello = f"{mov.folio}|{mov.monto}|{tipo_op}|{fecha_fmt}|{SECRET_KEY}"
    sello = hashlib.sha256(cadena_sello.encode("utf-8")).hexdigest().upper()

    pdf.set_fill_color(248, 250, 252)
    pdf.set_draw_color(226, 232, 240)
    pdf.rect(16, 132, 116, 28, style="DF", round_corners=True, corner_radius=2)

    pdf.set_xy(19, 135)
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_text_color(21, 128, 61)
    pdf.cell(110, 4.5, _texto_pdf("SELLO DIGITAL NOPALPAY"))

    pdf.set_xy(19, 141)
    pdf.set_font("Courier", "", 7)
    pdf.set_text_color(71, 85, 105)
    pdf.multi_cell(110, 4, _texto_pdf(sello))

    pdf.set_xy(10, 174)
    pdf.set_font("Helvetica", "I", 7.5)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(128, 5, _texto_pdf("Documento válido como comprobante informativo NopalPay."), align="C")

    return bytes(pdf.output())
