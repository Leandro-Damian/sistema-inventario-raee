from __future__ import annotations

import csv
import io
import math
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.constants import (
    CATEGORIAS,
    DISPOSICIONES,
    ESTADOS,
    FACTORES_FORMA,
    INTERFACES_ALMACENAMIENTO,
    SALUD_SMART,
    TIPOS_CABLE,
    TIPOS_UNIDAD_ALMACENAMIENTO,
)
from app.database import get_db
from app.models import Item, ItemEspecificacion
from app.services.fichas import (
    categorias_equivalentes,
    claves_ficha,
    especificaciones_desde_ficha,
    fichas_para_edicion,
    normalizar_categoria,
    sincronizar_especificaciones,
    valores_ficha,
)
from app.services.inventario import crear_items
from app.templating import page

router = APIRouter(prefix="/inventario")


@router.get("")
def listado(request: Request, db: Session = Depends(get_db)):
    q = (request.query_params.get("q") or "").strip()
    estado = (request.query_params.get("estado") or "").strip()
    categoria = normalizar_categoria(request.query_params.get("categoria"))

    stmt = select(Item)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                Item.codigo.like(like),
                Item.marca.like(like),
                Item.modelo.like(like),
                Item.numero_serie.like(like),
            )
        )
    if estado:
        stmt = stmt.where(Item.estado == estado)
    if categoria:
        stmt = stmt.where(Item.categoria.in_(categorias_equivalentes(categoria)))

    items = db.scalars(stmt.order_by(Item.codigo.desc())).all()

    if request.query_params.get("export") == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            ["Código", "Categoría", "Subcategoría", "Marca", "Modelo", "Estado",
             "Peso unitario (kg)", "Ingreso", "Especificaciones"]
        )
        for it in items:
            specs = "; ".join(f"{s.clave}: {s.valor}" for s in it.especificaciones)
            writer.writerow(
                [it.codigo, it.categoria, it.subcategoria, it.marca, it.modelo, it.estado,
                 f"{it.peso_unitario:.3f}", it.ingreso.codigo if it.ingreso else "", specs]
            )
        return Response(
            content="\ufeff" + buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="inventario.csv"'},
        )

    return page(
        request,
        "inventario/lista.html",
        items=items,
        q=q,
        estado=estado,
        categoria=categoria,
        estados=ESTADOS,
        categorias=CATEGORIAS,
    )


@router.get("/{item_id}")
def detalle(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)
    claves = claves_ficha(item.categoria)
    return page(
        request,
        "inventario/detalle.html",
        item=item,
        estados=ESTADOS,
        categoria_visible=normalizar_categoria(item.categoria),
        ficha_item=valores_ficha(item),
        especificaciones_libres=[e for e in item.especificaciones if e.clave not in claves],
    )


def _contexto_editar(request: Request, item: Item):
    return page(
        request,
        "inventario/editar.html",
        item=item,
        categoria_actual=normalizar_categoria(item.categoria),
        fichas_edicion=fichas_para_edicion(item),
        categorias=CATEGORIAS,
        tipos_unidad=TIPOS_UNIDAD_ALMACENAMIENTO,
        factores_forma=FACTORES_FORMA,
        interfaces=INTERFACES_ALMACENAMIENTO,
        salud=SALUD_SMART,
        disposiciones=DISPOSICIONES,
    )


@router.get("/{item_id}/editar")
def editar_form(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)
    return _contexto_editar(request, item)


@router.post("/{item_id}/editar")
async def editar(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)

    form = await request.form()

    def txt(name: str) -> str:
        return str(form.get(name) or "").strip()

    def volver_error(mensaje: str) -> RedirectResponse:
        return RedirectResponse(
            f"/inventario/{item_id}/editar?error=" + quote(mensaje), status_code=303
        )

    categoria_anterior = item.categoria
    categoria = normalizar_categoria(txt("categoria"))
    if categoria not in CATEGORIAS:
        return volver_error("Categoría inválida")

    subcategoria_sel = txt("subcategoria")
    subcategoria_otro = txt("subcategoria_otro")
    if categoria == "Cables":
        subcategoria = subcategoria_otro if subcategoria_sel in ("Otros", "Otro") else subcategoria_sel
        if not subcategoria:
            subcategoria = subcategoria_otro or subcategoria_sel
    else:
        subcategoria = ""

    try:
        peso_unitario = float(txt("peso_unitario").replace(",", "."))
    except ValueError:
        return volver_error("El peso unitario debe ser un número válido")
    if not math.isfinite(peso_unitario) or peso_unitario < 0:
        return volver_error("El peso unitario no puede ser negativo")

    # Solo se actualizan los campos editables. Estado, fecha, código, ingreso,
    # donación y origen se preservan intactos.
    item.categoria = categoria
    item.subcategoria = subcategoria
    item.marca = txt("marca")
    item.modelo = txt("modelo")
    item.peso_unitario = peso_unitario

    if categoria == "Unidades de Almacenamiento":
        item.numero_serie = txt("numero_serie")
        item.tipo_unidad = txt("tipo_unidad")
        item.factor_forma = txt("factor_forma")
        interfaz_sel = txt("interfaz")
        interfaz_otro = txt("interfaz_otro")
        item.interfaz = (interfaz_otro or "Otro") if interfaz_sel == "Otro" else interfaz_sel
        item.capacidad = txt("capacidad")
        item.salud_smart = txt("salud_smart")
        item.disposicion = txt("disposicion")

    sincronizar_especificaciones(
        db,
        item,
        categoria,
        especificaciones_desde_ficha(form, categoria),
        categoria_anterior=categoria_anterior,
    )

    db.commit()
    return RedirectResponse(
        f"/inventario/{item_id}?ok=" + quote("Datos del ítem actualizados"), status_code=303
    )


@router.post("/{item_id}/estado")
async def cambiar_estado(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)
    form = await request.form()
    estado = str(form.get("estado") or "").strip()
    if estado not in ESTADOS:
        return RedirectResponse(
            f"/inventario/{item_id}?error=" + quote("Estado inválido"), status_code=303
        )
    item.estado = estado
    if estado != "Donado":
        item.donacion_id = None
        item.fecha_donacion = None
    db.commit()
    return RedirectResponse(
        f"/inventario/{item_id}?ok=" + quote("Estado actualizado"), status_code=303
    )


@router.post("/{item_id}/especificaciones")
async def agregar_especificacion(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)
    form = await request.form()
    clave = str(form.get("clave") or "").strip()
    valor = str(form.get("valor") or "").strip()
    if clave:
        db.add(ItemEspecificacion(item_id=item.id, clave=clave, valor=valor))
        db.commit()
    return RedirectResponse(
        f"/inventario/{item_id}?ok=" + quote("Especificación agregada"), status_code=303
    )


@router.post("/{item_id}/especificaciones/{esp_id}")
async def editar_especificacion(
    item_id: int, esp_id: int, request: Request, db: Session = Depends(get_db)
):
    esp = db.get(ItemEspecificacion, esp_id)
    if esp is None or esp.item_id != item_id:
        return RedirectResponse(
            f"/inventario/{item_id}?error=" + quote("Especificación no encontrada"), status_code=303
        )
    form = await request.form()
    clave = str(form.get("clave") or "").strip()
    valor = str(form.get("valor") or "").strip()
    if not clave:
        return RedirectResponse(
            f"/inventario/{item_id}?error=" + quote("La clave no puede quedar vacía"),
            status_code=303,
        )
    esp.clave = clave
    esp.valor = valor
    db.commit()
    return RedirectResponse(
        f"/inventario/{item_id}?ok=" + quote("Especificación actualizada"), status_code=303
    )


@router.post("/{item_id}/especificaciones/{esp_id}/eliminar")
def eliminar_especificacion(item_id: int, esp_id: int, request: Request, db: Session = Depends(get_db)):
    esp = db.get(ItemEspecificacion, esp_id)
    if esp is not None and esp.item_id == item_id:
        db.delete(esp)
        db.commit()
    return RedirectResponse(f"/inventario/{item_id}?ok=" + quote("Especificación eliminada"), status_code=303)


@router.get("/{item_id}/desguace")
def desguace_form(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)
    return page(
        request,
        "inventario/desguace.html",
        item=item,
        categorias=CATEGORIAS,
    )


@router.post("/{item_id}/desguace")
async def desguace(item_id: int, request: Request, db: Session = Depends(get_db)):
    item = db.get(Item, item_id)
    if item is None:
        return RedirectResponse("/inventario?error=" + quote("Ítem no encontrado"), status_code=303)
    form = await request.form()

    def txt(name: str) -> str:
        return str(form.get(name) or "").strip()

    try:
        n = int(txt("componente_count") or 0)
    except ValueError:
        n = 0

    for i in range(n):
        categoria = txt(f"comp_categoria_{i}")
        if not categoria:
            continue
        try:
            cantidad = max(1, int(txt(f"comp_cantidad_{i}") or 1))
        except ValueError:
            cantidad = 1
        try:
            peso = float(txt(f"comp_peso_{i}") or 0)
        except ValueError:
            peso = 0.0
        crear_items(
            db,
            ingreso=item.ingreso,
            categoria=categoria,
            marca=txt(f"comp_marca_{i}"),
            modelo=txt(f"comp_modelo_{i}"),
            cantidad=cantidad,
            peso_unitario=peso,
            estado="Recuperado",
            origen_id=item.id,
            fecha=datetime.now(),
        )

    estado_final = txt("estado_final")
    if estado_final in ("Desguazado", "Reciclado"):
        item.estado = estado_final
    db.commit()
    return RedirectResponse(
        f"/inventario/{item_id}?ok=" + quote("Desguace registrado"), status_code=303
    )
