from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import TIPO_MOVIMIENTO_ALTA, TIPO_MOVIMIENTO_SALIDA
from app.database import get_db
from app.models import Entidad, MovimientoMaterial, TipoMaterial
from app.templating import page

router = APIRouter(prefix="/materiales")


def _redir(ok: str | None = None, error: str | None = None) -> RedirectResponse:
    if error:
        return RedirectResponse("/materiales?error=" + quote(error), status_code=303)
    return RedirectResponse("/materiales?ok=" + quote(ok or "OK"), status_code=303)


def _parse_fecha(raw: str) -> datetime:
    raw = (raw or "").strip()
    if not raw:
        return datetime.now()
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return datetime.now()


def _saldo_material(db: Session, tipo_material_id: int, excluir_movimiento_id: int | None = None) -> float:
    q = select(MovimientoMaterial).where(MovimientoMaterial.tipo_material_id == tipo_material_id)
    if excluir_movimiento_id is not None:
        q = q.where(MovimientoMaterial.id != excluir_movimiento_id)
    movimientos = db.scalars(q).all()
    saldo = 0.0
    for m in movimientos:
        saldo += float(m.kg) if m.tipo == TIPO_MOVIMIENTO_ALTA else -float(m.kg)
    return round(saldo + 0.0, 9)


def _delta(tipo: str, kg: float) -> float:
    return kg if tipo == TIPO_MOVIMIENTO_ALTA else -kg


@router.get("")
def listado(request: Request, db: Session = Depends(get_db)):
    tipos = db.scalars(select(TipoMaterial).order_by(TipoMaterial.nombre)).all()
    altas = dict(
        db.execute(
            select(MovimientoMaterial.tipo_material_id, func.coalesce(func.sum(MovimientoMaterial.kg), 0.0))
            .where(MovimientoMaterial.tipo == TIPO_MOVIMIENTO_ALTA)
            .group_by(MovimientoMaterial.tipo_material_id)
        ).all()
    )
    salidas = dict(
        db.execute(
            select(MovimientoMaterial.tipo_material_id, func.coalesce(func.sum(MovimientoMaterial.kg), 0.0))
            .where(MovimientoMaterial.tipo == TIPO_MOVIMIENTO_SALIDA)
            .group_by(MovimientoMaterial.tipo_material_id)
        ).all()
    )
    filas = []
    for t in tipos:
        entrada = float(altas.get(t.id, 0.0) or 0.0)
        salida = float(salidas.get(t.id, 0.0) or 0.0)
        filas.append({"tipo": t, "entradas": entrada, "salidas": salida, "stock": entrada - salida})

    movimientos = db.scalars(
        select(MovimientoMaterial).order_by(MovimientoMaterial.fecha.desc(), MovimientoMaterial.id.desc()).limit(50)
    ).all()
    recicladores = db.scalars(
        select(Entidad).where(Entidad.activa.is_(True)).order_by(Entidad.razon_social)
    ).all()
    return page(
        request,
        "materiales/lista.html",
        filas=filas,
        movimientos=movimientos,
        recicladores=recicladores,
    )


@router.post("/tipos")
async def crear_tipo(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    nombre = str(form.get("nombre") or "").strip()
    try:
        factor = float(str(form.get("factor_co2e") or "0").replace(",", "."))
    except ValueError:
        return _redir(error="El factor CO2e debe ser un número válido.")
    if not nombre:
        return _redir(error="El nombre del material es obligatorio.")
    if factor < 0:
        return _redir(error="El factor CO2e no puede ser negativo.")
    existe = db.scalar(select(TipoMaterial).where(TipoMaterial.nombre == nombre))
    if existe is not None:
        return _redir(error="Ese tipo de material ya existe.")
    db.add(TipoMaterial(nombre=nombre, factor_co2e=factor, activo=True))
    db.commit()
    return _redir(ok="Tipo de material creado.")


@router.post("/tipos/{tipo_id}/editar")
async def editar_tipo(tipo_id: int, request: Request, db: Session = Depends(get_db)):
    tipo = db.get(TipoMaterial, tipo_id)
    if tipo is None:
        return _redir(error="Tipo de material no encontrado.")
    form = await request.form()
    nombre = str(form.get("nombre") or "").strip()
    try:
        factor = float(str(form.get("factor_co2e") or "0").replace(",", "."))
    except ValueError:
        return _redir(error="El factor CO2e debe ser un número válido.")
    if not nombre:
        return _redir(error="El nombre del material es obligatorio.")
    if factor < 0:
        return _redir(error="El factor CO2e no puede ser negativo.")
    existe = db.scalar(select(TipoMaterial).where(TipoMaterial.nombre == nombre, TipoMaterial.id != tipo_id))
    if existe is not None:
        return _redir(error="Ya existe otro tipo de material con ese nombre.")
    tipo.nombre = nombre
    tipo.factor_co2e = factor
    db.commit()
    return _redir(ok="Tipo de material actualizado.")


@router.post("/tipos/{tipo_id}/toggle")
async def toggle_tipo(tipo_id: int, db: Session = Depends(get_db)):
    tipo = db.get(TipoMaterial, tipo_id)
    if tipo is None:
        return _redir(error="Tipo de material no encontrado.")
    tipo.activo = not bool(tipo.activo)
    db.commit()
    estado = "activado" if tipo.activo else "desactivado"
    return _redir(ok=f"Material '{tipo.nombre}' {estado}.")


@router.post("/tipos/{tipo_id}/eliminar")
async def eliminar_tipo(tipo_id: int, db: Session = Depends(get_db)):
    tipo = db.get(TipoMaterial, tipo_id)
    if tipo is None:
        return _redir(error="Tipo de material no encontrado.")
    tiene_movimientos = db.scalar(
        select(func.count(MovimientoMaterial.id)).where(MovimientoMaterial.tipo_material_id == tipo_id)
    ) or 0
    if tiene_movimientos > 0:
        return _redir(
            error=(
                f"No se puede eliminar '{tipo.nombre}' porque tiene {int(tiene_movimientos)} movimiento(s) asociado(s). "
                "Para conservar el historial, desactivalo en lugar de borrarlo."
            )
        )
    db.delete(tipo)
    db.commit()
    return _redir(ok=f"Tipo de material '{tipo.nombre}' eliminado.")


def _validar_movimiento_form(db: Session, form) -> tuple[dict | None, str | None]:
    def txt(name: str) -> str:
        return str(form.get(name) or "").strip()

    tipo = txt("tipo")
    if tipo not in (TIPO_MOVIMIENTO_ALTA, TIPO_MOVIMIENTO_SALIDA):
        return None, "Movimiento inválido. Debe ser alta o salida."
    try:
        tipo_material_id = int(txt("tipo_material_id"))
    except (TypeError, ValueError):
        return None, "Seleccioná un material válido."
    if db.get(TipoMaterial, tipo_material_id) is None:
        return None, "Material inexistente."
    try:
        kg = float(txt("kg").replace(",", "."))
    except (TypeError, ValueError):
        return None, "Ingresá un peso (kg) válido."
    if kg <= 0:
        return None, "El peso debe ser mayor a 0 kg."
    fecha = _parse_fecha(txt("fecha"))
    reciclador_raw = txt("reciclador_id")
    reciclador_id = None
    if reciclador_raw:
        try:
            reciclador_id = int(reciclador_raw)
        except ValueError:
            return None, "Reciclador inválido."
        if db.get(Entidad, reciclador_id) is None:
            return None, "Reciclador inexistente."
    return {
        "tipo_material_id": tipo_material_id,
        "tipo": tipo,
        "kg": kg,
        "fecha": fecha,
        "referencia": txt("referencia"),
        "observacion": txt("observacion"),
        "reciclador_id": reciclador_id,
    }, None


def _validar_stock_no_negativo(
    db: Session,
    *,
    tipo_material_id: int,
    tipo: str,
    kg: float,
    excluir_movimiento_id: int | None = None,
) -> str | None:
    base = _saldo_material(db, tipo_material_id, excluir_movimiento_id=excluir_movimiento_id)
    resultante = round(base + _delta(tipo, kg), 9)
    if resultante < -0.0000001:
        material = db.get(TipoMaterial, tipo_material_id)
        nombre = material.nombre if material else "Material"
        return (
            f"La operación dejaría el stock de '{nombre}' en negativo ({resultante:.2f} kg). "
            "Revisá las entradas/salidas o corregí el peso."
        )
    return None


@router.post("/movimientos")
async def crear_movimiento(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    data, err = _validar_movimiento_form(db, form)
    if err:
        return _redir(error=err)
    assert data is not None
    err_stock = _validar_stock_no_negativo(
        db,
        tipo_material_id=data["tipo_material_id"],
        tipo=data["tipo"],
        kg=data["kg"],
    )
    if err_stock:
        return _redir(error=err_stock)
    db.add(MovimientoMaterial(**data))
    db.commit()
    return _redir(ok="Movimiento registrado.")


@router.post("/movimientos/{mov_id}/editar")
async def editar_movimiento(mov_id: int, request: Request, db: Session = Depends(get_db)):
    mov = db.get(MovimientoMaterial, mov_id)
    if mov is None:
        return _redir(error="Movimiento no encontrado.")
    form = await request.form()
    data, err = _validar_movimiento_form(db, form)
    if err:
        return _redir(error=err)
    assert data is not None

    # Validar stock resultante para material(es) afectado(s), excluyendo el movimiento original.
    old_tipo_id = mov.tipo_material_id
    new_tipo_id = data["tipo_material_id"]
    if old_tipo_id == new_tipo_id:
        err_stock = _validar_stock_no_negativo(
            db,
            tipo_material_id=new_tipo_id,
            tipo=data["tipo"],
            kg=data["kg"],
            excluir_movimiento_id=mov.id,
        )
        if err_stock:
            return _redir(error=err_stock)
    else:
        # El material anterior queda sin este movimiento: su stock no debe quedar negativo.
        saldo_old = _saldo_material(db, old_tipo_id, excluir_movimiento_id=mov.id)
        if saldo_old < -0.0000001:
            old = db.get(TipoMaterial, old_tipo_id)
            nombre_old = old.nombre if old else "Material anterior"
            return _redir(
                error=(
                    f"No se puede mover este registro: el stock de '{nombre_old}' quedaría negativo "
                    f"({saldo_old:.2f} kg) al quitarle este movimiento."
                )
            )
        err_stock_new = _validar_stock_no_negativo(
            db,
            tipo_material_id=new_tipo_id,
            tipo=data["tipo"],
            kg=data["kg"],
            excluir_movimiento_id=None,
        )
        if err_stock_new:
            return _redir(error=err_stock_new)

    for k, v in data.items():
        setattr(mov, k, v)
    db.commit()
    return _redir(ok="Movimiento actualizado.")


@router.post("/movimientos/{mov_id}/eliminar")
async def eliminar_movimiento(mov_id: int, db: Session = Depends(get_db)):
    mov = db.get(MovimientoMaterial, mov_id)
    if mov is None:
        return _redir(error="Movimiento no encontrado.")
    saldo_resultante = _saldo_material(db, mov.tipo_material_id, excluir_movimiento_id=mov.id)
    if saldo_resultante < -0.0000001:
        material = db.get(TipoMaterial, mov.tipo_material_id)
        nombre = material.nombre if material else "Material"
        return _redir(
            error=(
                f"No se puede eliminar el movimiento porque el stock de '{nombre}' quedaría negativo "
                f"({saldo_resultante:.2f} kg). Corregí primero los movimientos relacionados."
            )
        )
    db.delete(mov)
    db.commit()
    return _redir(ok="Movimiento eliminado.")
