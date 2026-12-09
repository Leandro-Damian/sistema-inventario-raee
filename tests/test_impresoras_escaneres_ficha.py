from __future__ import annotations

import re

from app.database import SessionLocal
from app.models import Item, ItemEspecificacion
from tests.conftest import make_entidad, make_ingreso, make_item


def _specs(item: Item) -> dict[str, str]:
    return {esp.clave: esp.valor for esp in item.especificaciones}


def _item(db, item_id: int) -> Item:
    db.expire_all()
    return db.get(Item, item_id)


def test_ingreso_impresora_guarda_ficha_y_otro(client, db):
    generador_id = make_entidad("Generador impresoras")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-20T09:30",
        "peso_declarado": "10",
        "item_count": "1",
        "item_categoria_0": "Impresoras y Escáneres",
        "item_marca_0": "Epson",
        "item_modelo_0": "L3250",
        "item_cantidad_0": "1",
        "item_peso_0": "4.2",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Multifunción (Impresora / Escáner / Copiadora)",
        "item_ficha_0_1": "Otro",
        "item_ficha_otro_0_1": "Inyección continua personalizada",
        "item_ficha_0_2": "Color",
        "item_ficha_0_3": "USB + Wi-Fi",
        "item_ficha_0_4": "Con consumibles (tinta / tóner con carga)",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    assert item.categoria == "Impresoras y Escáneres"
    specs = _specs(item)
    assert specs["Tipo de equipo"] == "Multifunción (Impresora / Escáner / Copiadora)"
    assert specs["Tecnología de impresión / escaneo"] == "Inyección continua personalizada"
    assert specs["Modo de color"] == "Color"
    assert specs["Conectividad principal"] == "USB + Wi-Fi"
    assert specs["Estado de consumibles / cabezal"] == "Con consumibles (tinta / tóner con carga)"

    detalle = client.get(f"/inventario/{item.id}").text
    assert "Ficha de Impresoras y Escáneres" in detalle
    assert "Inyección continua personalizada" in detalle
    assert "USB + Wi-Fi" in detalle


def test_agregar_y_editar_impresora_con_precarga_y_otro(client, db):
    ingreso_id = make_ingreso()
    r = client.post(
        f"/ingresos/{ingreso_id}/items/nuevo",
        data={
            "item_count": "1",
            "item_categoria_0": "Impresoras y Escáneres",
            "item_marca_0": "HP",
            "item_modelo_0": "ScanJet",
            "item_cantidad_0": "1",
            "item_peso_0": "2.0",
            "item_attr_count_0": "0",
            "item_ficha_0_0": "Escáner dedicado",
            "item_ficha_0_1": "Solo escaneo óptico (CIS / CCD)",
            "item_ficha_0_2": "No aplica (Solo escáner)",
            "item_ficha_0_3": "Solo USB",
            "item_ficha_0_4": "No aplica / Sin verificar",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    assert _specs(item)["Tipo de equipo"] == "Escáner dedicado"

    form = client.get(f"/inventario/{item.id}/editar").text
    assert "Ficha específica de Impresoras y Escáneres" in form
    assert 'name="ficha_10_0"' in form

    r2 = client.post(
        f"/inventario/{item.id}/editar",
        data={
            "categoria": "Impresoras y Escáneres",
            "marca": "HP",
            "modelo": "LaserJet Pro",
            "peso_unitario": "8.5",
            "ficha_10_0": "Solo impresora",
            "ficha_10_1": "Láser / LED (Tóner)",
            "ficha_10_2": "Monocromática (Blanco y negro)",
            "ficha_10_3": "Otro",
            "ficha_otro_10_3": "Wi-Fi Direct",
            "ficha_10_4": "Sin cartuchos / sin tóner",
        },
        follow_redirects=False,
    )
    assert r2.status_code == 303
    specs = _specs(_item(db, item.id))
    assert specs["Tipo de equipo"] == "Solo impresora"
    assert specs["Tecnología de impresión / escaneo"] == "Láser / LED (Tóner)"
    assert specs["Modo de color"] == "Monocromática (Blanco y negro)"
    assert specs["Conectividad principal"] == "Wi-Fi Direct"
    assert specs["Estado de consumibles / cabezal"] == "Sin cartuchos / sin tóner"

    recargado = client.get(f"/inventario/{item.id}/editar").text
    assert "Wi-Fi Direct" in recargado

    # Cambio de categoría limpia ficha
    r3 = client.post(
        f"/inventario/{item.id}/editar",
        data={
            "categoria": "Periféricos",
            "marca": "HP",
            "modelo": "LaserJet Pro",
            "peso_unitario": "8.5",
        },
        follow_redirects=False,
    )
    assert r3.status_code == 303
    item = _item(db, item.id)
    assert item.categoria == "Periféricos"
    assert _specs(item) == {}
