from __future__ import annotations

import re
from datetime import datetime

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


def test_ingreso_monitor_guarda_ficha_y_otro(client, db):
    generador_id = make_entidad("Generador monitores")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "30",
        "item_count": "1",
        "item_categoria_0": "Monitores",
        "item_marca_0": "Samsung",
        "item_modelo_0": "SyncMaster",
        "item_cantidad_0": "2",
        "item_peso_0": "4.5",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "LED",
        "item_ficha_0_1": "Otro",
        "item_ficha_otro_0_1": '29" ultrawide',
        "item_ficha_0_2": "HDMI",
        "item_ficha_0_3": "Cable directo (220V interna)",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    ingreso = db.get(Ingreso, ingreso_id)
    assert ingreso.peso_declarado == 30.0

    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.codigo).all()
    assert len(items) == 2
    for item in items:
        assert item.categoria == "Monitores"
        assert item.peso_unitario == 4.5
        specs = _specs(item)
        assert specs["Tecnología de panel"] == "LED"
        assert specs["Pulgadas / Tamaño"] == '29" ultrawide'
        assert specs["Conectividad / Entradas"] == "HDMI"
        assert specs["Tipo de alimentación"] == "Cable directo (220V interna)"

    detalle = client.get(f"/inventario/{items[0].id}").text
    assert "Ficha de Monitores" in detalle
    assert "29" in detalle
    assert "ultrawide" in detalle
    assert "Cable directo (220V interna)" in detalle


def test_agregar_items_monitor_guarda_ficha(client, db):
    ingreso_id = make_ingreso()
    datos = {
        "item_count": "1",
        "item_categoria_0": "Monitores",
        "item_marca_0": "LG",
        "item_modelo_0": "Flatron",
        "item_cantidad_0": "1",
        "item_peso_0": "3.2",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "LCD",
        "item_ficha_0_1": '19"',
        "item_ficha_0_2": "VGA + DVI",
        "item_ficha_0_3": "Fuente externa (12V / 19V)",
    }
    r = client.post(f"/ingresos/{ingreso_id}/items/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303

    db.expire_all()
    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Tecnología de panel"] == "LCD"
    assert specs["Pulgadas / Tamaño"] == '19"'
    assert specs["Conectividad / Entradas"] == "VGA + DVI"
    assert specs["Tipo de alimentación"] == "Fuente externa (12V / 19V)"
    assert db.get(Ingreso, ingreso_id).peso_declarado == 100.0


def test_editar_monitor_precarga_actualiza_y_persiste_otro(client, db):
    item_id = make_item(categoria="Monitores", peso=5.0, estado="Recuperado")
    _agregar_specs(
        item_id,
        {
            "Tecnología de panel": "LED",
            "Pulgadas / Tamaño": '29" ultrawide',
            "Conectividad / Entradas": "HDMI",
            "Tipo de alimentación": "Cable directo (220V interna)",
        },
    )

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "Ficha específica de Monitores" in form
    assert '29&quot; ultrawide' in form or '29\\" ultrawide' in form or "29" in form
    assert 'name="ficha_4_0"' in form
    assert 'name="ficha_otro_4_1"' in form
    assert "Tecnolog" in form

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Monitores",
            "marca": "Dell",
            "modelo": "U2913WM",
            "peso_unitario": "5.5",
            "ficha_4_0": "Otro",
            "ficha_otro_4_0": "IPS LED",
            "ficha_4_1": "Otro",
            "ficha_otro_4_1": '30" curvo',
            "ficha_4_2": "DisplayPort",
            "ficha_4_3": "Fuente externa (12V / 19V)",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303

    item = _item(db, item_id)
    assert item.categoria == "Monitores"
    assert item.marca == "Dell"
    assert item.peso_unitario == 5.5
    assert item.estado == "Recuperado"
    assert item.ingreso.peso_declarado == 100.0
    specs = _specs(item)
    assert specs["Tecnología de panel"] == "IPS LED"
    assert specs["Pulgadas / Tamaño"] == '30" curvo'
    assert specs["Conectividad / Entradas"] == "DisplayPort"
    assert specs["Tipo de alimentación"] == "Fuente externa (12V / 19V)"

    recargado = client.get(f"/inventario/{item_id}/editar").text
    assert "IPS LED" in recargado
    assert "30" in recargado
    assert "curvo" in recargado

    detalle = client.get(f"/inventario/{item_id}").text
    assert "Ficha de Monitores" in detalle
    assert "IPS LED" in detalle
    assert "30" in detalle


def test_editar_monitor_a_otra_categoria_limpia_ficha(client, db):
    item_id = make_item(categoria="Monitores", peso=4.0)
    _agregar_specs(
        item_id,
        {
            "Tecnología de panel": "CRT",
            "Pulgadas / Tamaño": '17"',
            "Conectividad / Entradas": "VGA",
            "Tipo de alimentación": "Cable directo (220V interna)",
        },
    )

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Celulares",
            "marca": "N/A",
            "modelo": "N/A",
            "peso_unitario": "0.2",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303

    item = _item(db, item_id)
    assert item.categoria == "Celulares"
    assert _specs(item) == {}


def test_editar_otra_categoria_a_monitor_crea_ficha(client, db):
    item_id = make_item(categoria="Periféricos", peso=1.0)
    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Monitores",
            "marca": "AOC",
            "modelo": "E2270",
            "peso_unitario": "3.8",
            "ficha_4_0": "LED",
            "ficha_4_1": '22"',
            "ficha_4_2": "VGA + HDMI",
            "ficha_4_3": "Cable directo (220V interna)",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303

    item = _item(db, item_id)
    assert item.categoria == "Monitores"
    specs = _specs(item)
    assert specs["Tecnología de panel"] == "LED"
    assert specs["Pulgadas / Tamaño"] == '22"'
    assert specs["Conectividad / Entradas"] == "VGA + HDMI"
    assert specs["Tipo de alimentación"] == "Cable directo (220V interna)"
