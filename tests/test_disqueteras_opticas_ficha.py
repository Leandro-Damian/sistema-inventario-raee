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


def test_ingreso_disquetera_guarda_ficha_y_otro(client, db):
    generador_id = make_entidad("Generador disqueteras")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "10",
        "item_count": "1",
        "item_categoria_0": "Disqueteras",
        "item_marca_0": "Sony",
        "item_modelo_0": "MPF920",
        "item_cantidad_0": "2",
        "item_peso_0": "0.4",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Otro",
        "item_ficha_otro_0_0": '8"',
        "item_ficha_0_1": "Faja / Floppy (34 pines)",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.codigo).all()
    assert len(items) == 2
    for item in items:
        assert item.categoria == "Disqueteras"
        specs = _specs(item)
        assert specs["Formato / Pulgada"] == '8"'
        assert specs["Interfaz"] == "Faja / Floppy (34 pines)"

    detalle = client.get(f"/inventario/{items[0].id}").text
    assert "Ficha de Disqueteras" in detalle
    assert "8" in detalle
    assert "Faja / Floppy (34 pines)" in detalle


def test_agregar_y_editar_disquetera_con_otro(client, db):
    ingreso_id = make_ingreso()
    r = client.post(
        f"/ingresos/{ingreso_id}/items/nuevo",
        data={
            "item_count": "1",
            "item_categoria_0": "Disqueteras",
            "item_marca_0": "Teac",
            "item_modelo_0": "FD-235",
            "item_cantidad_0": "1",
            "item_peso_0": "0.3",
            "item_attr_count_0": "0",
            "item_ficha_0_0": '3.5"',
            "item_ficha_0_1": "USB",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Formato / Pulgada"] == '3.5"'
    assert specs["Interfaz"] == "USB"

    form = client.get(f"/inventario/{item.id}/editar").text
    assert "Ficha específica de Disqueteras" in form
    assert 'name="ficha_6_0"' in form

    r2 = client.post(
        f"/inventario/{item.id}/editar",
        data={
            "categoria": "Disqueteras",
            "marca": "Teac",
            "modelo": "FD-55",
            "peso_unitario": "0.5",
            "ficha_6_0": '5.25"',
            "ficha_6_1": "Otro",
            "ficha_otro_6_1": "ISA proprietary",
        },
        follow_redirects=False,
    )
    assert r2.status_code == 303
    specs = _specs(_item(db, item.id))
    assert specs["Formato / Pulgada"] == '5.25"'
    assert specs["Interfaz"] == "ISA proprietary"

    recargado = client.get(f"/inventario/{item.id}/editar").text
    assert "ISA proprietary" in recargado

    # Cambio de categoría limpia ficha
    r3 = client.post(
        f"/inventario/{item.id}/editar",
        data={
            "categoria": "Periféricos",
            "marca": "Teac",
            "modelo": "FD-55",
            "peso_unitario": "0.5",
        },
        follow_redirects=False,
    )
    assert r3.status_code == 303
    item = _item(db, item.id)
    assert item.categoria == "Periféricos"
    assert _specs(item) == {}


def test_ingreso_unidad_optica_guarda_ficha_y_otro(client, db):
    generador_id = make_entidad("Generador opticas")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "10",
        "item_count": "1",
        "item_categoria_0": "Unidades ópticas",
        "item_marca_0": "LG",
        "item_modelo_0": "BH16NS40",
        "item_cantidad_0": "1",
        "item_peso_0": "0.7",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Otro",
        "item_ficha_otro_0_0": "BDXL",
        "item_ficha_0_1": '5.25"',
        "item_ficha_0_2": "SATA",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Tipo de unidad"] == "BDXL"
    assert specs["Pulgada / Factor de forma"] == '5.25"'
    assert specs["Interfaz"] == "SATA"

    detalle = client.get(f"/inventario/{item.id}").text
    assert "Ficha de Unidades ópticas" in detalle
    assert "BDXL" in detalle


def test_agregar_y_editar_unidad_optica_con_otro_y_cambio_categoria(client, db):
    ingreso_id = make_ingreso()
    r = client.post(
        f"/ingresos/{ingreso_id}/items/nuevo",
        data={
            "item_count": "1",
            "item_categoria_0": "Unidades ópticas",
            "item_marca_0": "Samsung",
            "item_modelo_0": "SH-224",
            "item_cantidad_0": "1",
            "item_peso_0": "0.6",
            "item_attr_count_0": "0",
            "item_ficha_0_0": "DVD-RW",
            "item_ficha_0_1": "Slim / Notebook",
            "item_ficha_0_2": "USB",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Tipo de unidad"] == "DVD-RW"
    assert specs["Pulgada / Factor de forma"] == "Slim / Notebook"
    assert specs["Interfaz"] == "USB"

    form = client.get(f"/inventario/{item.id}/editar").text
    assert "Ficha específica de Unidades ópticas" in form
    assert 'name="ficha_7_0"' in form

    r2 = client.post(
        f"/inventario/{item.id}/editar",
        data={
            "categoria": "Unidades ópticas",
            "marca": "Samsung",
            "modelo": "SE-208",
            "peso_unitario": "0.3",
            "ficha_7_0": "DVD-RW",
            "ficha_7_1": "Otro",
            "ficha_otro_7_1": "USB slim externa",
            "ficha_7_2": "Otro",
            "ficha_otro_7_2": "USB-C",
        },
        follow_redirects=False,
    )
    assert r2.status_code == 303
    specs = _specs(_item(db, item.id))
    assert specs["Pulgada / Factor de forma"] == "USB slim externa"
    assert specs["Interfaz"] == "USB-C"
    assert item.ingreso_id == _item(db, item.id).ingreso_id
    assert db.get(Ingreso, ingreso_id).peso_declarado == 100.0

    recargado = client.get(f"/inventario/{item.id}/editar").text
    assert "USB slim externa" in recargado
    assert "USB-C" in recargado

    # Cambio de categoría limpia ficha
    r3 = client.post(
        f"/inventario/{item.id}/editar",
        data={
            "categoria": "Cables",
            "subcategoria": "USB",
            "marca": "",
            "modelo": "",
            "peso_unitario": "0.1",
        },
        follow_redirects=False,
    )
    assert r3.status_code == 303
    item = _item(db, item.id)
    assert item.categoria == "Cables"
    assert _specs(item) == {}
