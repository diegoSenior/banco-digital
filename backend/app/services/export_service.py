"""Servicio de generación de reportes complementarios en Excel (.xlsx) y Word (.docx)."""

from decimal import Decimal
import hashlib
from io import BytesIO

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.config import SECRET_KEY
from app.models import Usuario
from app.schemas import MovimientoResponse
from app.utils.time_utils import FORMATO_FECHA_CDMX, ahora_cdmx, formatear_fecha_cdmx


def generar_movimientos_excel(usuario: Usuario, movimientos: list[MovimientoResponse]) -> bytes:
    """Genera un libro Excel (.xlsx) formateado con identidad verde nopal y totales."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Movimientos NopalPay"

    # Estilos corporativos
    relleno_nopal = PatternFill(start_color="15803D", end_color="15803D", fill_type="solid")
    relleno_nopal_oscuro = PatternFill(start_color="166534", end_color="166534", fill_type="solid")
    relleno_suave = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    relleno_totales = PatternFill(start_color="F0FDF4", end_color="F0FDF4", fill_type="solid")

    fuente_titulo = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    fuente_subtitulo = Font(name="Calibri", size=10, color="DCFCE7")
    fuente_cabecera = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    fuente_etiqueta = Font(name="Calibri", size=10, bold=True, color="0F172A")
    fuente_normal = Font(name="Calibri", size=10, color="0F172A")
    fuente_ingreso = Font(name="Calibri", size=10, bold=True, color="15803D")
    fuente_egreso = Font(name="Calibri", size=10, bold=True, color="DC2626")

    borde_suave = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    # Banda de título
    ws.merge_cells("A1:G1")
    ws["A1"] = "NopalPay — Historial Oficial de Movimientos"
    ws["A1"].font = fuente_titulo
    ws["A1"].fill = relleno_nopal
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:G2")
    ws["A2"] = f"Titular: {usuario.nombre_completo}  |  Cuenta: {usuario.numero_cuenta}  |  CLABE: {usuario.clabe}"
    ws["A2"].font = fuente_subtitulo
    ws["A2"].fill = relleno_nopal
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Datos rápidos del titular y saldo
    ws["A4"] = "Estatus KYC:"
    ws["A4"].font = fuente_etiqueta
    ws["B4"] = usuario.estado_kyc
    ws["B4"].font = fuente_ingreso if usuario.estado_kyc == "VERIFICADA" else fuente_egreso

    ws["D4"] = "Saldo Actual (MXN):"
    ws["D4"].font = fuente_etiqueta
    ws["E4"] = float(usuario.saldo)
    ws["E4"].font = fuente_etiqueta
    ws["E4"].number_format = "$#,##0.00"

    ws["F4"] = "Emitido (CDMX):"
    ws["F4"].font = fuente_etiqueta
    ws["G4"] = ahora_cdmx().strftime(FORMATO_FECHA_CDMX)
    ws["G4"].font = fuente_normal

    # Encabezados de tabla
    fila_cabecera = 6
    cabeceras = [
        "Fecha / Hora",
        "Folio",
        "Tipo de Operación",
        "Contraparte / Destino",
        "Concepto",
        "Ingreso (MXN)",
        "Egreso (MXN)",
    ]
    ws.row_dimensions[fila_cabecera].height = 24
    for col_idx, titulo in enumerate(cabeceras, start=1):
        celda = ws.cell(row=fila_cabecera, column=col_idx, value=titulo)
        celda.font = fuente_cabecera
        celda.fill = relleno_nopal_oscuro
        celda.border = borde_suave
        celda.alignment = Alignment(
            horizontal="right" if col_idx >= 6 else "left",
            vertical="center",
        )

    etiquetas_op = {
        "TRANSFERENCIA_INTERNA": "Transferencia NopalPay",
        "TRANSFERENCIA_SPEI": "Transferencia SPEI",
        "PAGO_SERVICIO": "Pago de Servicio",
        "DEPOSITO": "Depósito / Recarga",
    }

    total_ingresos = Decimal("0.00")
    total_egresos = Decimal("0.00")
    fila_actual = fila_cabecera + 1

    for idx, mov in enumerate(movimientos):
        fecha_fmt = formatear_fecha_cdmx(mov.creado_en)
        tipo_legible = etiquetas_op.get(mov.tipo_operacion, mov.tipo_operacion)
        ingreso = float(mov.monto) if mov.es_ingreso else 0.0
        egreso = float(mov.monto) if not mov.es_ingreso else 0.0

        if mov.es_ingreso:
            total_ingresos += mov.monto
        else:
            total_egresos += mov.monto

        valores = [
            fecha_fmt,
            mov.folio,
            tipo_legible,
            mov.contraparte_nombre or "NopalPay",
            mov.concepto or "-",
            ingreso,
            egreso,
        ]
        ws.row_dimensions[fila_actual].height = 20
        for col_idx, valor in enumerate(valores, start=1):
            celda = ws.cell(row=fila_actual, column=col_idx, value=valor)
            celda.border = borde_suave
            if idx % 2 == 1:
                celda.fill = relleno_suave

            if col_idx == 6:
                celda.number_format = "$#,##0.00"
                celda.alignment = Alignment(horizontal="right", vertical="center")
                celda.font = fuente_ingreso if ingreso > 0 else fuente_normal
            elif col_idx == 7:
                celda.number_format = "$#,##0.00"
                celda.alignment = Alignment(horizontal="right", vertical="center")
                celda.font = fuente_egreso if egreso > 0 else fuente_normal
            else:
                celda.font = fuente_normal
                celda.alignment = Alignment(horizontal="left", vertical="center")

        fila_actual += 1

    # Fila de totales
    fila_totales = fila_actual + 1
    ws.row_dimensions[fila_totales].height = 22
    ws.cell(row=fila_totales, column=5, value="TOTALES:").font = fuente_etiqueta
    ws.cell(row=fila_totales, column=5).alignment = Alignment(horizontal="right", vertical="center")
    ws.cell(row=fila_totales, column=5).fill = relleno_totales
    ws.cell(row=fila_totales, column=5).border = borde_suave

    celda_ing = ws.cell(row=fila_totales, column=6, value=float(total_ingresos))
    celda_ing.font = fuente_ingreso
    celda_ing.number_format = "$#,##0.00"
    celda_ing.fill = relleno_totales
    celda_ing.border = borde_suave
    celda_ing.alignment = Alignment(horizontal="right", vertical="center")

    celda_egr = ws.cell(row=fila_totales, column=7, value=float(total_egresos))
    celda_egr.font = fuente_egreso
    celda_egr.number_format = "$#,##0.00"
    celda_egr.fill = relleno_totales
    celda_egr.border = borde_suave
    celda_egr.alignment = Alignment(horizontal="right", vertical="center")

    anchos = [22, 16, 24, 28, 36, 16, 22]
    for idx, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = ancho

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _aplicar_fondo_celda(celda, hex_color: str) -> None:
    """Aplica relleno de color sólido a una celda de tabla en python-docx."""
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    celda._tc.get_or_add_tcPr().append(shading)


def _aplicar_bordes_tabla(tabla) -> None:
    """Define bordes grises suaves (#E2E8F0) en la tabla de constancia Word."""
    tbl_pr = tabla._tbl.tblPr
    bordes = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{lado}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "E2E8F0")
        bordes.append(el)
    tbl_pr.append(bordes)


def generar_constancia_word(usuario: Usuario) -> bytes:
    """Genera una constancia bancaria oficial en formato Word (.docx) para el titular."""
    doc = Document()

    # Configuración de márgenes limpios
    for seccion in doc.sections:
        seccion.top_margin = Inches(0.8)
        seccion.bottom_margin = Inches(0.8)
        seccion.left_margin = Inches(0.9)
        seccion.right_margin = Inches(0.9)

    verde_nopal = RGBColor(0x15, 0x80, 0x3D)
    oscuro = RGBColor(0x0F, 0x17, 0x2A)
    gris = RGBColor(0x47, 0x55, 0x69)

    # Encabezado institucional
    p_marca = doc.add_paragraph()
    r_marca = p_marca.add_run("NopalPay")
    r_marca.bold = True
    r_marca.font.size = Pt(22)
    r_marca.font.color.rgb = verde_nopal

    p_eslogan = doc.add_paragraph()
    r_eslogan = p_eslogan.add_run("Tan segura que si intentan tocar tu lana, se espinan.")
    r_eslogan.italic = True
    r_eslogan.font.size = Pt(10)
    r_eslogan.font.color.rgb = gris

    p_titulo = doc.add_paragraph()
    p_titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_titulo.paragraph_format.space_before = Pt(14)
    p_titulo.paragraph_format.space_after = Pt(10)
    r_titulo = p_titulo.add_run("CONSTANCIA BANCARIA OFICIAL DE CUENTA")
    r_titulo.bold = True
    r_titulo.font.size = Pt(14)
    r_titulo.font.color.rgb = oscuro

    fecha_emision = ahora_cdmx().strftime(FORMATO_FECHA_CDMX)
    p_fecha = doc.add_paragraph()
    p_fecha.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r_fecha = p_fecha.add_run(f"Ciudad de México, a {fecha_emision}")
    r_fecha.font.size = Pt(10)
    r_fecha.font.color.rgb = gris

    p_intro = doc.add_paragraph()
    p_intro.paragraph_format.space_before = Pt(8)
    p_intro.paragraph_format.space_after = Pt(12)
    r_intro = p_intro.add_run(
        "A quien corresponda:\n\n"
        "Por medio del presente documento, NopalPay hace constar que la persona titular indicada a continuación "
        "mantiene una cuenta bancaria digital activa y registrada en nuestra plataforma, con los siguientes datos vigentes:"
    )
    r_intro.font.size = Pt(10.5)
    r_intro.font.color.rgb = oscuro

    # Tabla con datos oficiales del titular
    tabla = doc.add_table(rows=7, cols=2)
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    _aplicar_bordes_tabla(tabla)

    # Fila de encabezado en Verde Nopal
    celda_h0 = tabla.cell(0, 0)
    celda_h1 = tabla.cell(0, 1)
    _aplicar_fondo_celda(celda_h0, "15803D")
    _aplicar_fondo_celda(celda_h1, "15803D")
    r_h0 = celda_h0.paragraphs[0].add_run("Concepto")
    r_h0.bold = True
    r_h0.font.size = Pt(10)
    r_h0.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    r_h1 = celda_h1.paragraphs[0].add_run("Información Registrada")
    r_h1.bold = True
    r_h1.font.size = Pt(10)
    r_h1.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    datos = [
        ("Nombre del titular", usuario.nombre_completo),
        ("Correo electrónico", usuario.email),
        ("Número de cuenta", usuario.numero_cuenta),
        ("CLABE Interbancaria", usuario.clabe),
        ("Estatus KYC", usuario.estado_kyc),
        ("Saldo actual disponible", f"${usuario.saldo:,.2f} MXN"),
    ]

    for idx, (campo, valor) in enumerate(datos, start=1):
        c0 = tabla.cell(idx, 0)
        c1 = tabla.cell(idx, 1)
        if idx % 2 == 1:
            _aplicar_fondo_celda(c0, "F8FAFC")
            _aplicar_fondo_celda(c1, "F8FAFC")

        r0 = c0.paragraphs[0].add_run(campo)
        r0.bold = True
        r0.font.size = Pt(10)
        r0.font.color.rgb = oscuro

        r1 = c1.paragraphs[0].add_run(valor)
        r1.font.size = Pt(10)
        if campo == "Estatus KYC":
            r1.bold = True
            r1.font.color.rgb = verde_nopal if usuario.estado_kyc == "VERIFICADA" else RGBColor(0xDC, 0x26, 0x26)
        elif campo == "Saldo actual disponible":
            r1.bold = True
            r1.font.color.rgb = verde_nopal
        else:
            r1.font.color.rgb = oscuro

    # Sello digital de validación
    sello = hashlib.sha256(
        f"{usuario.id}|{usuario.numero_cuenta}|{usuario.clabe}|{usuario.saldo}|{fecha_emision}|{SECRET_KEY}".encode("utf-8")
    ).hexdigest().upper()

    p_cierre = doc.add_paragraph()
    p_cierre.paragraph_format.space_before = Pt(16)
    r_cierre = p_cierre.add_run(
        "Se expide la presente constancia digital para los fines legales o administrativos que al titular convengan.\n"
    )
    r_cierre.font.size = Pt(10)
    r_cierre.font.color.rgb = oscuro

    p_sello = doc.add_paragraph()
    p_sello.paragraph_format.space_before = Pt(8)
    r_sello_lbl = p_sello.add_run("Sello de validación electrónica NopalPay:\n")
    r_sello_lbl.bold = True
    r_sello_lbl.font.size = Pt(8.5)
    r_sello_lbl.font.color.rgb = verde_nopal

    r_sello_val = p_sello.add_run(f"{sello}\nContacto de soporte: soporte@nopalpay.mx")
    r_sello_val.font.size = Pt(8)
    r_sello_val.font.color.rgb = gris

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
