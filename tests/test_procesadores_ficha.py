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


def test_ingreso_cpu_guarda_ficha_y_otro(client, db):
    generador_id = make_entidad("Generador CPU")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "5",
        "item_count": "1",
        "item_categoria_0": "Procesadores (CPU)",
        "item_marca_0": "Intel",
        "item_modelo_0": "i7-4790",
        "item_cantidad_0": "2",
        "item_peso_0": "0.05",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Core i7",
        "item_ficha_0_1": "Haswell",
        "item_ficha_0_2": "4",
        "item_ficha_0_3": "8",
        "item_ficha_0_4": "3.6",
        "item_ficha_0_5": "8",
        "item_ficha_0_6": "LGA 1150",
        "item_ficha_0_7": "84",
        "item_ficha_0_8": "Sí",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.codigo).all()
    assert len(items) == 2
    for item in items:
        assert item.categoria == "Procesadores (CPU)"
        specs = _specs(item)
        assert specs["Familia / serie"] == "Core i7"
        assert specs["Microarquitectura / generación"] == "Haswell"
        assert specs["Núcleos"] == "4"
        assert specs["Hilos"] == "8"
        assert specs["Frecuencia base (GHz)"] == "3.6"
        assert specs["Caché (MB)"] == "8"
        assert specs["Socket"] == "LGA 1150"
        assert specs["TDP (W)"] == "84"
        assert specs["GPU integrada"] == "Sí"

    detalle = client.get(f"/inventario/{items[0].id}").text
    assert "Ficha de Procesadores (CPU)" in detalle
    assert "Haswell" in detalle
    assert "LGA 1150" in detalle


def test_agregar_cpu_guarda_ficha_con_otro(client, db):
    ingreso_id = make_ingreso()
    r = client.post(
        f"/ingresos/{ingreso_id}/items/nuevo",
        data={
            "item_count": "1",
            "item_categoria_0": "Procesadores (CPU)",
            "item_marca_0": "Zhaoxin",
            "item_modelo_0": "KX-6000",
            "item_cantidad_0": "1",
            "item_peso_0": "0.04",
            "item_attr_count_0": "0",
            "item_ficha_0_0": "Otro",
            "item_ficha_otro_0_0": "KaiXian",
            "item_ficha_0_1": "LuJiaZui",
            "item_ficha_0_2": "8",
            "item_ficha_0_3": "8",
            "item_ficha_0_4": "3.0",
            "item_ficha_0_5": "32",
            "item_ficha_0_6": "Otro",
            "item_ficha_otro_0_6": "LGA 4509",
            "item_ficha_0_7": "95",
            "item_ficha_0_8": "No",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303

    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Familia / serie"] == "KaiXian"
    assert specs["Socket"] == "LGA 4509"
    assert specs["Núcleos"] == "8"
    assert specs["TDP (W)"] == "95"
    assert db.get(Ingreso, ingreso_id).peso_declarado == 100.0


def test_editar_cpu_precarga_otro_numericos_y_cambio_categoria(client, db):
    item_id = make_item(categoria="Procesadores (CPU)", peso=0.05, estado="Recuperado")
    _agregar_specs(
        item_id,
        {
            "Familia / serie": "KaiXian",
            "Microarquitectura / generación": "LuJiaZui",
            "Núcleos": "8",
            "Hilos": "8",
            "Frecuencia base (GHz)": "3.0",
            "Caché (MB)": "32",
            "Socket": "LGA 4509",
            "TDP (W)": "95",
            "GPU integrada": "No",
        },
    )

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "Ficha específica de Procesadores (CPU)" in form
    assert "KaiXian" in form
    assert "LGA 4509" in form
    assert 'name="ficha_8_0"' in form
    assert 'name="ficha_otro_8_0"' in form
    assert 'name="ficha_otro_8_6"' in form

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Procesadores (CPU)",
            "marca": "Intel",
            "modelo": "Core i5-12400",
            "peso_unitario": "0.06",
            "ficha_8_0": "Core i5",
            "ficha_8_1": "Alder Lake",
            "ficha_8_2": "6",
            "ficha_8_3": "12",
            "ficha_8_4": "2.5",
            "ficha_8_5": "18",
            "ficha_8_6": "LGA 1700",
            "ficha_8_7": "65",
            "ficha_8_8": "Sí",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    item = _item(db, item_id)
    assert item.estado == "Recuperado"
    assert item.ingreso.peso_declarado == 100.0
    specs = _specs(item)
    assert specs["Familia / serie"] == "Core i5"
    assert specs["Microarquitectura / generación"] == "Alder Lake"
    assert specs["Núcleos"] == "6"
    assert specs["Hilos"] == "12"
    assert specs["Frecuencia base (GHz)"] == "2.5"
    assert specs["Caché (MB)"] == "18"
    assert specs["Socket"] == "LGA 1700"
    assert specs["TDP (W)"] == "65"
    assert specs["GPU integrada"] == "Sí"

    # Cambio de categoría limpia ficha
    r2 = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Memorias RAM",
            "marca": "Intel",
            "modelo": "N/A",
            "peso_unitario": "0.06",
        },
        follow_redirects=False,
    )
    assert r2.status_code == 303
    item = _item(db, item_id)
    assert item.categoria == "Memorias RAM"
    assert _specs(item) == {}


def test_editar_cpu_persiste_otro_socket(client, db):
    item_id = make_item(categoria="Procesadores (CPU)", peso=0.05)
    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Procesadores (CPU)",
            "marca": "AMD",
            "modelo": "Ryzen 7 7800X3D",
            "peso_unitario": "0.08",
            "ficha_8_0": "Ryzen 7",
            "ficha_8_1": "Zen 4",
            "ficha_8_2": "8",
            "ficha_8_3": "16",
            "ficha_8_4": "4.2",
            "ficha_8_5": "96",
            "ficha_8_6": "Otro",
            "ficha_otro_8_6": "AM5+ custom",
            "ficha_8_7": "120",
            "ficha_8_8": "Sí",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    specs = _specs(_item(db, item_id))
    assert specs["Socket"] == "AM5+ custom"
    assert specs["Familia / serie"] == "Ryzen 7"

    recargado = client.get(f"/inventario/{item_id}/editar").text
    assert "AM5+ custom" in recargado
