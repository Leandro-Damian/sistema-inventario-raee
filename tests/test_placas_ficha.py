from __future__ import annotations

import re

from app.database import SessionLocal
from app.models import Item, ItemEspecificacion
from app.services.fichas import normalizar_categoria, categorias_equivalentes, ficha_de
from app.services.impacto import calcular_impacto
from tests.conftest import make_entidad, make_ingreso, make_item


def _specs(item: Item) -> dict[str, str]:
    return {esp.clave: esp.valor for esp in item.especificaciones}


def _item(db, item_id: int) -> Item:
    db.expire_all()
    return db.get(Item, item_id)


def test_compatibilidad_placas_madre_legacy():
    assert normalizar_categoria("Placas Madre") == "Placa madre"
    assert "Placas Madre" in categorias_equivalentes("Placa madre")
    assert "Placa madre" in categorias_equivalentes("Placas Madre")


def test_placa_madre_tiene_ficha_dinamica_y_notebook_sin_restriccion(client, db):
    generador_id = make_entidad("Generador placas")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-15T09:30",
        "peso_declarado": "5",
        "item_count": "1",
        "item_categoria_0": "Placa madre",
        "item_marca_0": "Lenovo",
        "item_modelo_0": "NM-B321",
        "item_cantidad_0": "1",
        "item_peso_0": "0.35",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Notebook / Laptop",
        "item_ficha_0_1": "Notebook / OEM",
        "item_ficha_0_2": "Soldada (BGA / Notebook)",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))

    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    assert item.categoria == "Placa madre"
    specs = _specs(item)
    assert specs["Tipo de equipo / origen"] == "Notebook / Laptop"
    assert specs["Factor de forma"] == "Notebook / OEM"
    assert specs["Socket de CPU"] == "Soldada (BGA / Notebook)"

    detalle = client.get(f"/inventario/{item.id}").text
    assert "Ficha de Placa madre" in detalle
    assert "Notebook / Laptop" in detalle
    assert "Soldada (BGA / Notebook)" in detalle


def test_placa_madre_edicion_otro_y_precarga(client, db):
    item_id = make_item(categoria="Placa madre", peso=0.4)
    with SessionLocal() as session:
        session.add(ItemEspecificacion(item_id=item_id, clave="Tipo de equipo / origen", valor="Servidor / Workstation"))
        session.add(ItemEspecificacion(item_id=item_id, clave="Factor de forma", valor="SSI CEB"))
        session.add(ItemEspecificacion(item_id=item_id, clave="Socket de CPU", valor="SP3"))
        session.commit()

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "Ficha específica de Placa madre" in form
    assert "SSI CEB" in form
    assert "SP3" in form
    assert 'name="ficha_9_0"' in form

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Placa madre",
            "marca": "ASUS",
            "modelo": "Prime",
            "peso_unitario": "0.5",
            "ficha_9_0": "Escritorio (Desktop)",
            "ficha_9_1": "ATX",
            "ficha_9_2": "AM4",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    specs = _specs(_item(db, item_id))
    assert specs["Tipo de equipo / origen"] == "Escritorio (Desktop)"
    assert specs["Factor de forma"] == "ATX"
    assert specs["Socket de CPU"] == "AM4"


def test_placas_verde_y_marrones_sin_ficha_dinamica_y_con_factores(client, db):
    assert ficha_de("Placas verde") == []
    assert ficha_de("Placas marrones") == []

    generador_id = make_entidad("Generador placas verdes")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-15T10:00",
        "peso_declarado": "2",
        "item_count": "2",
        "item_categoria_0": "Placas verde",
        "item_marca_0": "",
        "item_modelo_0": "",
        "item_cantidad_0": "1",
        "item_peso_0": "0.2",
        "item_attr_count_0": "0",
        "item_categoria_1": "Placas marrones",
        "item_marca_1": "",
        "item_modelo_1": "",
        "item_cantidad_1": "1",
        "item_peso_1": "0.3",
        "item_attr_count_1": "0",
    }
    r = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", r.headers["location"]).group(1))
    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.id).all()
    assert [it.categoria for it in items] == ["Placas verde", "Placas marrones"]
    assert all(len(it.especificaciones) == 0 for it in items)

    # No deben mostrar ficha específica en detalle
    d0 = client.get(f"/inventario/{items[0].id}").text
    d1 = client.get(f"/inventario/{items[1].id}").text
    assert "Ficha de Placas verde" not in d0
    assert "Ficha de Placas marrones" not in d1

    # Marcar como recuperados para medir impacto
    for it in items:
        it.estado = "Recuperado"
    db.commit()
    impacto = calcular_impacto(db)
    cats = {d["categoria"]: d for d in impacto["detalle_reutilizacion"]}
    assert cats["Placas verde"]["factor"] == 6.0
    assert cats["Placas verde"]["co2e"] == 6.0
    assert cats["Placas marrones"]["factor"] == 4.0
    assert cats["Placas marrones"]["co2e"] == 4.0


def test_compatibilidad_placas_madre_legacy_en_impacto_y_edicion(client, db):
    item_id = make_item(categoria="Placas Madre", estado="Recuperado", peso=0.5)
    item = _item(db, item_id)
    assert item.categoria == "Placas Madre"  # dato histórico tal cual

    impacto = calcular_impacto(db)
    cats = {d["categoria"]: d for d in impacto["detalle_reutilizacion"]}
    # Se normaliza a la categoría actual
    assert "Placa madre" in cats
    assert cats["Placa madre"]["factor"] == 8.0
    assert cats["Placa madre"]["co2e"] == 8.0

    # La edición carga el formulario usando la categoría normalizada/ficha de Placa madre
    form = client.get(f"/inventario/{item_id}/editar").text
    assert "Ficha específica de Placa madre" in form
    assert 'value="Placa madre"' in form
