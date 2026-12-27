from __future__ import annotations

from datetime import datetime
from html import escape
from io import BytesIO
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Donacion, Entidad, Item
from app.services.codigos import next_code
from app.templating import page

router = APIRouter(prefix="/donaciones")


@router.get("")
def listado(request: Request, db: Session = Depends(get_db)):
    donaciones = db.scalars(select(Donacion).order_by(Donacion.fecha.desc())).all()
    return page(request, "donaciones/lista.html", donaciones=donaciones)


@router.get("/nueva")
def nueva(request: Request, db: Session = Depends(get_db)):
    receptores = db.scalars(
        select(Entidad)
        .where(Entidad.activa.is_(True), Entidad.tipo == "Receptor de donaciones")
        .order_by(Entidad.razon_social)
    ).all()
    candidatos = db.scalars(
        select(Item)
        .where(Item.estado.in_(["Para donar", "Recuperado"]))
        .order_by(Item.codigo)
    ).all()
    return page(
        request,
        "donaciones/form.html",
        receptores=receptores,
        candidatos=candidatos,
    )


@router.post("/nueva")
async def crear(request: Request, db: Session = Depends(get_db)):
    form = await request.form()

    def txt(name: str) -> str:
        return str(form.get(name) or "").strip()

    try:
        entidad_id = int(txt("entidad_id"))
        fecha = datetime.fromisoformat(txt("fecha")) if txt("fecha") else datetime.now()
    except (TypeError, ValueError):
        return RedirectResponse(
            "/donaciones/nueva?error=" + quote("Receptor o fecha inválidos"), status_code=303
        )
    if db.get(Entidad, entidad_id) is None:
        return RedirectResponse(
            "/donaciones/nueva?error=" + quote("Receptor no encontrado"), status_code=303
        )

    ids = []
    for raw in form.getlist("item_ids"):
        try:
            ids.append(int(raw))
        except (TypeError, ValueError):
            continue
    if not ids:
        return RedirectResponse(
            "/donaciones/nueva?error=" + quote("Seleccioná al menos un equipo"), status_code=303
        )

    items = db.scalars(select(Item).where(Item.id.in_(ids))).all()
    items = [i for i in items if i.estado in ("Para donar", "Recuperado")]
    if not items:
        return RedirectResponse(
            "/donaciones/nueva?error=" + quote("Los equipos seleccionados no están disponibles"),
            status_code=303,
        )

    donacion = Donacion(
        codigo=next_code(db, "DON", 5, fecha.year),
        entidad_id=entidad_id,
        fecha=fecha,
        observaciones=txt("observaciones"),
    )
    db.add(donacion)
    db.flush()
    for it in items:
        it.estado = "Donado"
        it.donacion_id = donacion.id
        it.fecha_donacion = fecha
    db.commit()
    return RedirectResponse(
        f"/donaciones/{donacion.id}?ok=" + quote("Donación registrada"), status_code=303
    )


@router.get("/{donacion_id}")
def detalle(donacion_id: int, request: Request, db: Session = Depends(get_db)):
    donacion = db.get(Donacion, donacion_id)
    if donacion is None:
        return RedirectResponse("/donaciones?error=" + quote("Donación no encontrada"), status_code=303)
    return page(request, "donaciones/detalle.html", donacion=donacion)


def _agrupar_items_entrega(items: list[Item]) -> list[dict]:
    """Agrupa ítems idénticos para el acta de entrega (mismo equipo y marca/modelo)."""
    grupos: list[dict] = []
    indice: dict[tuple[str, str, str], int] = {}
    for it in items:
        clave = (it.categoria.strip(), it.marca.strip(), it.modelo.strip())
        if clave in indice:
            grupos[indice[clave]]["cantidad"] += 1
        else:
            indice[clave] = len(grupos)
            grupos.append(
                {
                    "categoria": it.categoria,
                    "marca": it.marca,
                    "modelo": it.modelo,
                    "cantidad": 1,
                }
            )
    return grupos


def _normalizar_variante(variante: str) -> str:
    return variante if variante in {"trazabilidad", "entrega"} else "trazabilidad"


def _datos_acta(db: Session, donacion_id: int, variante: str) -> tuple[Donacion, str, list[Item], int, float, list[dict]] | RedirectResponse:
    donacion = db.get(Donacion, donacion_id)
    if donacion is None:
        return RedirectResponse("/donaciones?error=" + quote("Donación no encontrada"), status_code=303)
    variante = _normalizar_variante(variante)
    items = list(donacion.items)
    total_equipos = len(items)
    peso_total = sum((it.peso_unitario or 0.0) for it in items)
    grupos_entrega = _agrupar_items_entrega(items) if variante == "entrega" else []
    return donacion, variante, items, total_equipos, peso_total, grupos_entrega


@router.get("/{donacion_id}/acta")
def acta(
    donacion_id: int,
    request: Request,
    variante: str = "trazabilidad",
    db: Session = Depends(get_db),
):
    datos = _datos_acta(db, donacion_id, variante)
    if isinstance(datos, RedirectResponse):
        return datos
    donacion, variante, _items, _total_equipos, _peso_total, grupos_entrega = datos
    return page(
        request,
        "donaciones/acta.html",
        donacion=donacion,
        variante=variante,
        grupos_entrega=grupos_entrega,
        total_equipos=_total_equipos,
        peso_total=_peso_total,
    )


# ---------------------------------------------------------------------------
# Exportación del acta: PDF (A4) y Excel (.xlsx), sin archivos temporales
# ---------------------------------------------------------------------------

_PDF_EMERALD = colors.HexColor("#059669")
_PDF_DARK = colors.HexColor("#0f172a")
_PDF_MUTED = colors.HexColor("#64748b")
_PDF_LINE = colors.HexColor("#cbd5e1")


def _pdf_estilo(nombre: str, size: float, leading: float, color=_PDF_DARK, bold: bool = False, align=0):
    return ParagraphStyle(
        nombre,
        fontName="Helvetica-Bold" if bold else "Helvetica",
        fontSize=size,
        leading=leading,
        textColor=color,
        alignment=align,
    )


def _generar_pdf_acta(
    donacion: Donacion,
    variante: str,
    items: list[Item],
    total_equipos: int,
    peso_total: float,
    grupos_entrega: list[dict],
) -> bytes:
    entidad = donacion.entidad.razon_social or donacion.entidad.nombre_corto or ""
    etiqueta = "Trazabilidad interna" if variante == "trazabilidad" else "Entrega a institución / escuela"

    def dibujar(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setStrokeColor(_PDF_EMERALD)
        canvas.setLineWidth(1.5)
        canvas.line(14 * mm, h - 32 * mm, w - 14 * mm, h - 32 * mm)
        canvas.setFillColor(_PDF_DARK)
        canvas.setFont("Helvetica-Bold", 13)
        canvas.drawString(14 * mm, h - 19 * mm, "Electrogreem S.R.L.")
        canvas.setFillColor(_PDF_MUTED)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(14 * mm, h - 24 * mm, "Gestión integral de RAEE · Tucumán, Argentina")
        canvas.drawRightString(w - 14 * mm, h - 19 * mm, f"Acta N° {donacion.codigo}")
        canvas.drawRightString(w - 14 * mm, h - 24 * mm, etiqueta)
        canvas.setStrokeColor(_PDF_LINE)
        canvas.setLineWidth(0.5)
        canvas.line(14 * mm, 18 * mm, w - 14 * mm, 18 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawCentredString(w / 2, 12 * mm, "Electrogreem S.R.L. · Ingeniería Electrónica RAEES")
        canvas.drawRightString(w - 14 * mm, 12 * mm, f"Página {doc.page}")
        canvas.restoreState()

    style_titulo = _pdf_estilo("titulo", 13, 16, bold=True, align=1)
    style_cuerpo = _pdf_estilo("cuerpo", 9.5, 13)
    style_celda = _pdf_estilo("celda", 8, 10)
    style_celda_der = _pdf_estilo("celdad", 8, 10, align=2)
    style_cab = _pdf_estilo("cab", 8, 10, bold=True)
    style_cab_der = _pdf_estilo("cabd", 8, 10, bold=True, align=2)
    style_firma = _pdf_estilo("firma", 8, 10, align=1)
    style_nota = _pdf_estilo("nota", 7.5, 10, color=_PDF_MUTED)

    if variante == "trazabilidad":
        encabezados = ["Código", "Equipo", "Marca / Modelo", "Peso"]
        filas = [
            [
                Paragraph(escape(it.codigo), style_celda),
                Paragraph(escape(it.categoria), style_celda),
                Paragraph(escape(f"{it.marca} {it.modelo}".strip()), style_celda),
                Paragraph(escape(f"{(it.peso_unitario or 0.0):.3f} kg"), style_celda_der),
            ]
            for it in items
        ]
        cabecera = [
            Paragraph(escape(h), style_cab_der if i == 3 else style_cab)
            for i, h in enumerate(encabezados)
        ]
        anchos = [38 * mm, 50 * mm, 68 * mm, 26 * mm]
    else:
        encabezados = ["Equipo", "Marca / Modelo", "Cant."]
        filas = [
            [
                Paragraph(escape(g["categoria"]), style_celda),
                Paragraph(escape(f"{g['marca']} {g['modelo']}".strip()), style_celda),
                Paragraph(escape(str(g["cantidad"])), style_celda_der),
            ]
            for g in grupos_entrega
        ]
        cabecera = [
            Paragraph(escape(h), style_cab_der if i == 2 else style_cab)
            for i, h in enumerate(encabezados)
        ]
        anchos = [62 * mm, 98 * mm, 22 * mm]

    if not filas:
        colspan = len(encabezados)
        filas = [[Paragraph("Sin ítems", style_celda), "", "", ""][:colspan]]
        filas[0][0] = Paragraph("Sin ítems", style_celda)

    tabla = Table([cabecera, *filas], colWidths=anchos, repeatRows=1, hAlign="LEFT")
    estilo_tabla = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("TEXTCOLOR", (0, 0), (-1, -1), _PDF_DARK),
        ("GRID", (0, 0), (-1, -1), 0.4, _PDF_LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if len(filas) > 1:
        estilo_tabla.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]))
    tabla.setStyle(TableStyle(estilo_tabla))

    fecha = donacion.fecha
    meta = (
        f"En la ciudad de San Miguel de Tucumán, a {fecha.strftime('%d')} de {fecha.strftime('%m')} "
        f"de {fecha.strftime('%Y')}, Electrogreem S.R.L. entrega en calidad de donación a "
        f"<b>{escape(entidad)}</b> los equipos detallados a continuación, en estado operativo "
        "y aptos para su reutilización."
    )
    totales = f"Total de equipos: <b>{total_equipos}</b>"
    if variante == "trazabilidad":
        totales += f" &nbsp;·&nbsp; Peso total: <b>{peso_total:.2f} kg</b>"

    historias: list = [
        Paragraph("ACTA DE ENTREGA Y DONACIÓN DE EQUIPOS", style_titulo),
        Spacer(1, 6 * mm),
        Paragraph(meta, style_cuerpo),
        Spacer(1, 5 * mm),
        tabla,
        Spacer(1, 4 * mm),
        Paragraph(totales, style_cuerpo),
    ]
    if donacion.observaciones:
        historias.append(Spacer(1, 2 * mm))
        historias.append(Paragraph(f"<b>Observaciones:</b> {escape(donacion.observaciones)}", style_cuerpo))
    historias.append(Spacer(1, 4 * mm))
    historias.append(
        Paragraph(
            "Los equipos donados han sido verificados y se entregan con la finalidad de promover la "
            "inclusión digital y la economía circular, conforme a la normativa vigente en materia de "
            "residuos de aparatos eléctricos y electrónicos.",
            style_nota,
        )
    )

    firma_izq = Paragraph(escape("Gerencia - Electrogreem S.R.L."), style_firma)
    firma_der = Paragraph(escape(f"{entidad} — Receptor"), style_firma)
    bloque_firmas = Table(
        [
            [firma_izq, firma_der],
            [Paragraph("Firma y aclaración", style_firma), Paragraph("Firma y aclaración", style_firma)],
        ],
        colWidths=[91 * mm, 91 * mm],
    )
    bloque_firmas.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (0, 0), 0.6, _PDF_MUTED),
                ("LINEABOVE", (1, 0), (1, 0), 0.6, _PDF_MUTED),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 2),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    historias.append(KeepTogether([Spacer(1, 12 * mm), bloque_firmas]))

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=38 * mm,
        bottomMargin=22 * mm,
        title=f"Acta de donación {donacion.codigo} ({variante})",
        author="Electrogreem S.R.L.",
    )
    doc.build(historias, onFirstPage=dibujar, onLaterPages=dibujar)
    return buf.getvalue()


def _auto_ancho(ws, desde_fila: int, hasta_fila: int, num_columnas: int) -> None:
    for col in range(1, num_columnas + 1):
        mas_largo = 0
        for fila in range(1, hasta_fila + 1):
            valor = ws.cell(row=fila, column=col).value
            if valor is None or (isinstance(valor, str) and valor.startswith("=")):
                continue
            texto = str(valor)
            # Las celdas con salto de línea se miden por su línea más larga
            mas_largo = max(mas_largo, max((len(p) for p in texto.split("\n")), default=0))
        ws.column_dimensions[get_column_letter(col)].width = min(max(mas_largo + 3, 12), 60)
    _ = desde_fila


def _generar_excel_acta(
    donacion: Donacion,
    variante: str,
    items: list[Item],
    total_equipos: int,
    peso_total: float,
    grupos_entrega: list[dict],
) -> bytes:
    entidad = donacion.entidad.razon_social or donacion.entidad.nombre_corto or ""
    etiqueta = "Trazabilidad interna" if variante == "trazabilidad" else "Entrega a institución / escuela"

    wb = Workbook()
    ws = wb.active
    ws.title = "Acta de donación"

    borde = Border(
        left=Side(style="thin", color="cbd5e1"),
        right=Side(style="thin", color="cbd5e1"),
        top=Side(style="thin", color="cbd5e1"),
        bottom=Side(style="thin", color="cbd5e1"),
    )
    relleno_cab = PatternFill("solid", fgColor="059669")
    relleno_total = PatternFill("solid", fgColor="ECFDF5")

    ws["A1"] = "Electrogreem S.R.L."
    ws["A1"].font = Font(bold=True, size=14, color="059669")
    ws["A2"] = "Gestión integral de RAEE · Tucumán, Argentina"
    ws["A2"].font = Font(size=9, color="64748B")

    ws["A4"] = "Acta N°"
    ws["B4"] = donacion.codigo
    ws["C4"] = "Variante"
    ws["D4"] = etiqueta
    ws["A5"] = "Fecha"
    ws["B5"] = donacion.fecha.strftime("%d/%m/%Y")
    ws["C5"] = "Institución receptora"
    ws["D5"] = entidad
    ws["A6"] = "Observaciones"
    ws["B6"] = donacion.observaciones or ""
    for celda in ("A4", "C4", "A5", "C5", "A6"):
        ws[celda].font = Font(bold=True, color="334155")
    ws["B6"].alignment = Alignment(wrap_text=True)
    ws.merge_cells("B6:D6")

    fila_cab = 8
    if variante == "trazabilidad":
        encabezados = ["Código", "Equipo", "Marca / Modelo", "Peso (kg)"]
        filas_datos = [
            (it.codigo, it.categoria, f"{it.marca} {it.modelo}".strip(), float(it.peso_unitario or 0.0))
            for it in items
        ]
        col_ultima = 4
    else:
        encabezados = ["Equipo", "Marca / Modelo", "Cant."]
        filas_datos = [
            (g["categoria"], f"{g['marca']} {g['modelo']}".strip(), int(g["cantidad"]))
            for g in grupos_entrega
        ]
        col_ultima = 3

    for col, titulo in enumerate(encabezados, start=1):
        c = ws.cell(row=fila_cab, column=col, value=titulo)
        c.fill = relleno_cab
        c.font = Font(bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = borde

    fila_inicio = fila_cab + 1
    for offset, fila in enumerate(filas_datos):
        r = fila_inicio + offset
        for col, valor in enumerate(fila, start=1):
            c = ws.cell(row=r, column=col, value=valor)
            c.border = borde
            c.alignment = Alignment(vertical="center", horizontal="right" if col == col_ultima else "left")
        if variante == "trazabilidad":
            ws.cell(row=r, column=4).number_format = "0.000"

    fila_fin = fila_inicio + len(filas_datos) - 1
    fila_total = max(fila_fin + 1, fila_inicio)

    def celda_total(fila: int, col: int, valor):
        c = ws.cell(row=fila, column=col, value=valor)
        c.fill = relleno_total
        c.font = Font(bold=True, color="065F46")
        c.border = borde
        c.alignment = Alignment(horizontal="right" if col == col_ultima else "left")
        return c

    if variante == "trazabilidad":
        celda_total(fila_total, 1, "Total de equipos")
        c_eq = celda_total(fila_total, 4, f"=COUNTA(A{fila_inicio}:A{fila_fin})")
        c_eq.number_format = "0"
        celda_total(fila_total + 1, 1, "Peso total")
        c_peso = celda_total(fila_total + 1, 4, f"=SUM(D{fila_inicio}:D{fila_fin})")
        c_peso.number_format = "0.00"
        ultima_fila = fila_total + 1
    else:
        celda_total(fila_total, 1, "Total de equipos")
        c_eq = celda_total(fila_total, 3, f"=SUM(C{fila_inicio}:C{fila_fin})")
        c_eq.number_format = "0"
        ultima_fila = fila_total

    firma_fila = ultima_fila + 2
    ws.cell(row=firma_fila, column=1, value="Gerencia - Electrogreem S.R.L.").font = Font(bold=True, color="334155")
    ws.cell(row=firma_fila, column=3 if variante == "trazabilidad" else 2, value=f"{entidad} — Receptor").font = Font(
        bold=True, color="334155"
    )
    ws.cell(row=firma_fila + 1, column=1, value="Firma y aclaración").font = Font(color="64748B")
    ws.cell(row=firma_fila + 1, column=3 if variante == "trazabilidad" else 2, value="Firma y aclaración").font = Font(
        color="64748B"
    )
    ws.cell(row=firma_fila + 3, column=1, value="Electrogreem S.R.L. · Ingeniería Electrónica RAEES").font = Font(
        size=8, color="94A3B8"
    )

    _auto_ancho(ws, fila_inicio, firma_fila + 3, col_ultima)
    ws.freeze_panes = f"A{fila_inicio}"
    ws.sheet_view.showGridLines = False
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _respuesta_descarga(contenido: bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=contenido,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{donacion_id}/acta/pdf")
def acta_pdf(
    donacion_id: int,
    variante: str = "trazabilidad",
    db: Session = Depends(get_db),
):
    datos = _datos_acta(db, donacion_id, variante)
    if isinstance(datos, RedirectResponse):
        return datos
    donacion, variante, items, total_equipos, peso_total, grupos_entrega = datos
    pdf = _generar_pdf_acta(donacion, variante, items, total_equipos, peso_total, grupos_entrega)
    codigo = donacion.codigo.replace("/", "_").replace('"', "") or str(donacion.id)
    return _respuesta_descarga(
        pdf,
        "application/pdf",
        f"acta-{variante}-{codigo}.pdf",
    )


@router.get("/{donacion_id}/acta/excel")
def acta_excel(
    donacion_id: int,
    variante: str = "trazabilidad",
    db: Session = Depends(get_db),
):
    datos = _datos_acta(db, donacion_id, variante)
    if isinstance(datos, RedirectResponse):
        return datos
    donacion, variante, items, total_equipos, peso_total, grupos_entrega = datos
    xlsx = _generar_excel_acta(donacion, variante, items, total_equipos, peso_total, grupos_entrega)
    codigo = donacion.codigo.replace("/", "_").replace('"', "") or str(donacion.id)
    return _respuesta_descarga(
        xlsx,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        f"acta-{variante}-{codigo}.xlsx",
    )
