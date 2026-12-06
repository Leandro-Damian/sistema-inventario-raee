from __future__ import annotations

import re

from app.database import SessionLocal
from app.models import Ingreso, Item, ItemEspecificacion
from tests.conftest import make_entidad, make_ingreso, make_item


def _specs(item: Item) -> dict[str, str]:
    return {esp.clave: esp.valor for esp in item.especificaciones}


def _item(db, item_id: int) -> Item:
    db.expire_all()
    return db.get(Item, item_id)


def _agregar_specs(item_id: int, valores: dict[str, str]) -> None:
    with SessionLocal() as session:
        for clave, valor in valores.items():
            session.add(ItemEspecificacion(item_id=item_id, clave=clave, valor=valor))
        session.commit()


def test_ingreso_memoria_ram_guarda_ficha_y_otro(client, db):
    generador_id = make_entidad("Generador RAM")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "20",
        "item_count": "1",
        "item_categoria_0": "Memorias RAM",
        "item_marca_0": "Kingston",
        "item_modelo_0": "ValueRAM",
        "item_cantidad_0": "2",
        "item_peso_0": "0.05",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Otro",
        "item_ficha_otro_0_0": "DDR6 experimental",
        "item_ficha_0_1": "DIMM",
        "item_ficha_0_2": "UDIMM",
        "item_ficha_0_3": "16",
        "item_ficha_0_4": "No",
        "item_ficha_0_5": "Sí",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    ingreso = db.get(Ingreso, ingreso_id)
    assert ingreso.peso_declarado == 20.0

    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.codigo).all()
    assert len(items) == 2
    for item in items:
        assert item.categoria == "Memorias RAM"
        specs = _specs(item)
        assert specs["Tecnología RAM"] == "DDR6 experimental"
        assert specs["Formato del módulo"] == "DIMM"
        assert specs["Tipo de buffer"] == "UDIMM"
        assert specs["Capacidad (GB)"] == "16"
        assert specs["ECC"] == "No"
        assert specs["Extraíble"] == "Sí"

    detalle = client.get(f"/inventario/{items[0].id}").text
    assert "Ficha de Memorias RAM" in detalle
    assert "DDR6 experimental" in detalle
    assert "16" in detalle


def test_agregar_items_memoria_ram_soldada_fuerza_no_extraible(client, db):
    ingreso_id = make_ingreso()
    datos = {
        "item_count": "1",
        "item_categoria_0": "Memorias RAM",
        "item_marca_0": "Samsung",
        "item_modelo_0": "LPDDR5 onboard",
        "item_cantidad_0": "1",
        "item_peso_0": "0.01",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "LPDDRx",
        "item_ficha_0_1": "Soldada",
        "item_ficha_0_2": "No aplica / Estándar",
        "item_ficha_0_3": "8",
        "item_ficha_0_4": "No",
        "item_ficha_0_5": "Sí",  # inconsistente a propósito: el servidor debe normalizar
    }
    r = client.post(f"/ingresos/{ingreso_id}/items/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303

    db.expire_all()
    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Formato del módulo"] == "Soldada"
    assert specs["Extraíble"] == "No"
    assert specs["Capacidad (GB)"] == "8"
    assert db.get(Ingreso, ingreso_id).peso_declarado == 100.0


def test_editar_memoria_ram_precarga_otro_y_regla_soldada(client, db):
    item_id = make_item(categoria="Memorias RAM", peso=0.02, estado="Recuperado")
    _agregar_specs(
        item_id,
        {
            "Tecnología RAM": "DDR6 experimental",
            "Formato del módulo": "Soldada",
            "Tipo de buffer": "No aplica / Estándar",
            "Capacidad (GB)": "8",
            "ECC": "No",
            "Extraíble": "Sí",  # inconsistente en datos viejos: la UI debe corregirlo
        },
    )

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "Ficha específica de Memorias RAM" in form
    assert "DDR6 experimental" in form
    assert 'name="ficha_5_0"' in form
    assert 'name="ficha_5_1"' in form
    assert "ramFormato" in form
    assert "Fijado en" in form
    # El select de Extraíble debe estar deshabilitado cuando el formato precargado es Soldada
    assert ':disabled="ramFormato === ' in form

    # Guardar cambios manteniendo Soldada: el servidor debe persistir Extraíble=No
    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Memorias RAM",
            "marca": "Micron",
            "modelo": "Onboard",
            "peso_unitario": "0.02",
            "ficha_5_0": "DDR5",
            "ficha_5_1": "Soldada",
            "ficha_5_2": "No aplica / Estándar",
            "ficha_5_3": "16",
            "ficha_5_4": "No",
            "ficha_5_5": "Sí",  # intenta forzar Sí, debe quedar No
        },
        follow_redirects=False,
    )
    assert r.status_code == 303

    item = _item(db, item_id)
    assert item.estado == "Recuperado"
    assert item.ingreso.peso_declarado == 100.0
    specs = _specs(item)
    assert specs["Tecnología RAM"] == "DDR5"
    assert specs["Formato del módulo"] == "Soldada"
    assert specs["Capacidad (GB)"] == "16"
    assert specs["Extraíble"] == "No"

    # Cambiar a DIMM debe permitir Extraíble Sí
    r2 = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Memorias RAM",
            "marca": "Micron",
            "modelo": "UDIMM",
            "peso_unitario": "0.03",
            "ficha_5_0": "DDR5",
            "ficha_5_1": "DIMM",
            "ficha_5_2": "UDIMM",
            "ficha_5_3": "16",
            "ficha_5_4": "No",
            "ficha_5_5": "Sí",
        },
        follow_redirects=False,
    )
    assert r2.status_code == 303
    item = _item(db, item_id)
    specs = _specs(item)
    assert specs["Formato del módulo"] == "DIMM"
    assert specs["Extraíble"] == "Sí"

    recargado = client.get(f"/inventario/{item_id}/editar").text
    assert 'name="ficha_5_5"' in recargado
    assert "DIMM" in recargado


def test_editar_memoria_ram_otro_precarga_y_persiste(client, db):
    item_id = make_item(categoria="Memorias RAM", peso=0.02)
    _agregar_specs(
        item_id,
        {
            "Tecnología RAM": "DDR6 experimental",
            "Formato del módulo": "DIMM",
            "Tipo de buffer": "UDIMM",
            "Capacidad (GB)": "32",
            "ECC": "Sí",
            "Extraíble": "Sí",
        },
    )

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "DDR6 experimental" in form

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Memorias RAM",
            "marca": "Kingston",
            "modelo": "Fury",
            "peso_unitario": "0.04",
            "ficha_5_0": "Otro",
            "ficha_otro_5_0": "DDR7 preview",
            "ficha_5_1": "DIMM",
            "ficha_5_2": "Otro",
            "ficha_otro_5_2": "Buffered raro",
            "ficha_5_3": "64",
            "ficha_5_4": "No",
            "ficha_5_5": "Sí",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    specs = _specs(_item(db, item_id))
    assert specs["Tecnología RAM"] == "DDR7 preview"
    assert specs["Tipo de buffer"] == "Buffered raro"
    assert specs["Capacidad (GB)"] == "64"

    recargado = client.get(f"/inventario/{item_id}/editar").text
    assert "DDR7 preview" in recargado
    assert "Buffered raro" in recargado


def test_editar_ram_a_otra_categoria_limpia_ficha(client, db):
    item_id = make_item(categoria="Memorias RAM", peso=0.02)
    _agregar_specs(
        item_id,
        {
            "Tecnología RAM": "DDR4",
            "Formato del módulo": "SO-DIMM",
            "Tipo de buffer": "UDIMM",
            "Capacidad (GB)": "8",
            "ECC": "No",
            "Extraíble": "Sí",
        },
    )

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Periféricos",
            "marca": "Genérico",
            "modelo": "",
            "peso_unitario": "0.02",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    item = _item(db, item_id)
    assert item.categoria == "Periféricos"
    assert _specs(item) == {}
