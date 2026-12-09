from __future__ import annotations

import re
from datetime import datetime

from app.constants import CATEGORIAS, CATEGORIAS_LEGADO, FICHAS_DINAMICAS
from app.database import SessionLocal
from app.models import Ingreso, Item, ItemEspecificacion
from app.services.impacto import calcular_impacto
from app.services.inventario import crear_items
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


def test_categorias_nuevas_y_renombradas():
    for nombre in (
        "Luminarias",
        "Fuentes y cargadores",
        "Celulares",
        "Redes / CCTV / Comunicaciones",
        "Pequeños electrodomésticos / Climatización / Hogar",
    ):
        assert nombre in CATEGORIAS

    for viejo in ("Fuentes de Alimentación", "Redes y Telecomunicaciones", "Electrodomésticos menores"):
        assert viejo not in CATEGORIAS
        assert viejo in CATEGORIAS_LEGADO

    assert set(FICHAS_DINAMICAS) == {
        "Luminarias",
        "Fuentes y cargadores",
        "Redes / CCTV / Comunicaciones",
        "Pequeños electrodomésticos / Climatización / Hogar",
        "Monitores",
        "Memorias RAM",
        "Disqueteras",
        "Unidades ópticas",
        "Procesadores (CPU)",
        "Placa madre",
        "Impresoras y Escáneres",
    }
    assert "Celulares" not in FICHAS_DINAMICAS


def test_formularios_muestran_fichas_por_categoria(client):
    nuevo = client.get("/ingresos/nuevo").text
    assert "fichas:" in nuevo
    assert "Ficha específica de" in nuevo
    assert "Protecci\\u00f3n IP" in nuevo
    assert "Fuentes y cargadores" in nuevo
    assert "celular" in nuevo.lower()

    ingreso_id = make_ingreso()
    agregar = client.get(f"/ingresos/{ingreso_id}/items/nuevo").text
    assert "fichas:" in agregar
    assert "Ficha específica de" in agregar
    assert "Polaridad" in agregar


def test_ingreso_luminarias_guarda_ficha_y_valor_otro(client, db):
    generador_id = make_entidad("Generador luminarias")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "50",
        "item_count": "1",
        "item_categoria_0": "Luminarias",
        "item_marca_0": "Philips",
        "item_modelo_0": "TLED 18W",
        "item_cantidad_0": "2",
        "item_peso_0": "0.35",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Tubo LED",
        "item_ficha_0_1": "LED",
        "item_ficha_0_2": "18",
        "item_ficha_0_3": "Otro",
        "item_ficha_otro_0_3": "48 V DC",
        "item_ficha_0_4": "IP65",
        "item_ficha_0_5": "Mixto",
    }
    respuesta = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert respuesta.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", respuesta.headers["location"]).group(1))

    ingreso = db.get(Ingreso, ingreso_id)
    assert ingreso.peso_declarado == 50.0

    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.codigo).all()
    assert len(items) == 2
    for item in items:
        assert item.categoria == "Luminarias"
        assert item.marca == "Philips"
        assert item.peso_unitario == 0.35
        specs = _specs(item)
        assert specs["Tipo"] == "Tubo LED"
        assert specs["Tecnología"] == "LED"
        assert specs["Potencia (W)"] == "18"
        assert specs["Tensión / Conexión"] == "48 V DC"
        assert specs["Protección IP"] == "IP65"
        assert specs["Materiales principales"] == "Mixto"

    detalle = client.get(f"/inventario/{items[0].id}").text
    assert "Ficha de Luminarias" in detalle
    assert "48 V DC" in detalle
    assert "IP65" in detalle


def test_agregar_items_fuentes_y_cargadores_con_otro(client, db):
    ingreso_id = make_ingreso()
    datos = {
        "item_count": "1",
        "item_categoria_0": "Fuentes y cargadores",
        "item_marca_0": "Genérica",
        "item_modelo_0": "Industrial",
        "item_cantidad_0": "1",
        "item_peso_0": "0.8",
        "item_attr_count_0": "0",
        "item_ficha_0_0": "Otro",
        "item_ficha_otro_0_0": "Fuente industrial 48 V",
        "item_ficha_0_1": "48",
        "item_ficha_0_2": "5",
        "item_ficha_0_3": "Otro",
        "item_ficha_otro_0_3": "Bornera",
        "item_ficha_0_4": "No aplica",
    }
    respuesta = client.post(f"/ingresos/{ingreso_id}/items/nuevo", data=datos, follow_redirects=False)
    assert respuesta.status_code == 303

    db.expire_all()
    item = db.query(Item).filter(Item.ingreso_id == ingreso_id).one()
    specs = _specs(item)
    assert specs["Tipo"] == "Fuente industrial 48 V"
    assert specs["Voltaje (V)"] == "48"
    assert specs["Amperaje (A)"] == "5"
    assert specs["Ficha / Conector"] == "Bornera"
    assert specs["Polaridad"] == "No aplica"
    assert db.get(Ingreso, ingreso_id).peso_declarado == 100.0

    edit = client.get(f"/inventario/{item.id}/editar").text
    assert "Ficha específica de Fuentes y cargadores" in edit
    assert 'value="Fuente industrial 48 V"' in edit
    assert 'value="Bornera"' in edit


def test_celulares_usa_campos_base_y_no_ficha(client, db):
    generador_id = make_entidad("Generador celulares")
    datos = {
        "generador_id": str(generador_id),
        "fecha_retiro": "2026-10-14T09:30",
        "peso_declarado": "10",
        "item_count": "1",
        "item_categoria_0": "Celulares",
        "item_marca_0": "Samsung",
        "item_modelo_0": "Galaxy A14",
        "item_cantidad_0": "3",
        "item_peso_0": "0.2",
        "item_attr_count_0": "0",
    }
    respuesta = client.post("/ingresos/nuevo", data=datos, follow_redirects=False)
    assert respuesta.status_code == 303
    ingreso_id = int(re.search(r"/ingresos/(\d+)", respuesta.headers["location"]).group(1))

    items = db.query(Item).filter(Item.ingreso_id == ingreso_id).all()
    assert len(items) == 3
    assert all(i.categoria == "Celulares" for i in items)
    assert all(i.marca == "Samsung" and i.modelo == "Galaxy A14" for i in items)
    assert all(i.especificaciones == [] for i in items)


def test_editar_ficha_precarga_actualiza_y_persiste_otro(client, db):
    item_id = make_item(categoria="Luminarias", peso=0.5, estado="Recuperado")
    _agregar_specs(
        item_id,
        {
            "Tipo": "Tubo LED",
            "Tecnología": "LED",
            "Potencia (W)": "18",
            "Tensión / Conexión": "48 V DC",
            "Protección IP": "IP65",
            "Materiales principales": "Mixto",
        },
    )

    formulario = client.get(f"/inventario/{item_id}/editar").text
    assert "Ficha específica de Luminarias" in formulario
    assert 'value="18"' in formulario
    assert 'value="48 V DC"' in formulario
    assert '<option value="Otro" selected>Otro</option>' in formulario
    assert 'name="ficha_0_3"' in formulario
    assert 'name="ficha_otro_0_3"' in formulario

    respuesta = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Luminarias",
            "marca": "Osram",
            "modelo": "LED 20W",
            "peso_unitario": "0.6",
            "ficha_0_0": "Lámpara LED",
            "ficha_0_1": "LED",
            "ficha_0_2": "20",
            "ficha_0_3": "Otro",
            "ficha_otro_0_3": "36 V DC",
            "ficha_0_4": "IP44",
            "ficha_0_5": "Metal",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    item = _item(db, item_id)
    assert item.categoria == "Luminarias"
    assert item.marca == "Osram"
    assert item.peso_unitario == 0.6
    assert item.estado == "Recuperado"
    assert item.ingreso.peso_declarado == 100.0
    specs = _specs(item)
    assert specs["Tipo"] == "Lámpara LED"
    assert specs["Potencia (W)"] == "20"
    assert specs["Tensión / Conexión"] == "36 V DC"
    assert specs["Protección IP"] == "IP44"
    assert list(specs.keys()).count("Tensión / Conexión") == 1

    recargado = client.get(f"/inventario/{item_id}/editar").text
    assert 'value="36 V DC"' in recargado
    assert '<option value="Otro" selected>Otro</option>' in recargado

    detalle = client.get(f"/inventario/{item_id}").text
    assert "Ficha de Luminarias" in detalle
    assert "36 V DC" in detalle
    assert "Ficha de almacenamiento" not in detalle


def test_editar_ficha_permite_limpiar_campos_sin_borrar_especificaciones_libres(client, db):
    item_id = make_item(categoria="Redes / CCTV / Comunicaciones", peso=1.2)
    _agregar_specs(
        item_id,
        {
            "Tipo de equipo": "Switch",
            "Conectividad": "Ethernet",
            "Alimentación": "PoE",
            "Puertos / Canales": "8",
            "Observación": "Conservar fuente",
        },
    )

    respuesta = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Redes / CCTV / Comunicaciones",
            "marca": "TP-Link",
            "modelo": "TL-SG108",
            "peso_unitario": "1.2",
            "ficha_2_0": "Switch",
            "ficha_2_1": "Ethernet",
            "ficha_2_2": "PoE",
            "ficha_2_3": "",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    item = _item(db, item_id)
    specs = _specs(item)
    assert "Puertos / Canales" not in specs
    assert specs["Observación"] == "Conservar fuente"
    assert specs["Tipo de equipo"] == "Switch"


def test_editar_cambia_categoria_y_limpia_ficha_anterior(client, db):
    item_id = make_item(categoria="Pequeños electrodomésticos / Climatización / Hogar", peso=3.0)
    _agregar_specs(
        item_id,
        {
            "Tipo de artefacto": "Microondas",
            "Potencia (W)": "1200",
            "Tensión": "220 V",
            "Material principal": "Metal",
        },
    )

    respuesta = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Monitores",
            "marca": "Samsung",
            "modelo": "SyncMaster",
            "peso_unitario": "3.0",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    item = _item(db, item_id)
    assert item.categoria == "Monitores"
    assert _specs(item) == {}


def test_categorias_legado_se_normalizan_en_filtros_edicion_e_impacto(client, db):
    item_id = make_item(categoria="Fuentes de Alimentación", estado="Recuperado", peso=0.9)

    listado = client.get("/inventario?categoria=Fuentes+y+cargadores").text
    assert "RAEE-2026-000001" in listado

    listado_alias = client.get("/inventario?categoria=Fuentes+de+Alimentaci%C3%B3n").text
    assert "RAEE-2026-000001" in listado_alias

    formulario = client.get(f"/inventario/{item_id}/editar").text
    assert '<option value="Fuentes y cargadores" selected>Fuentes y cargadores</option>' in formulario
    assert "Ficha específica de Fuentes y cargadores" in formulario

    respuesta = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Fuentes y cargadores",
            "marca": "Mars Gaming",
            "modelo": "MPB550",
            "peso_unitario": "0.9",
            "ficha_1_0": "ATX",
            "ficha_1_1": "12",
            "ficha_1_2": "45",
            "ficha_1_3": "24 pines ATX",
            "ficha_1_4": "No aplica",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    item = _item(db, item_id)
    assert item.categoria == "Fuentes y cargadores"
    assert _specs(item)["Tipo"] == "ATX"

    impacto = calcular_impacto(db)
    assert impacto["reutilizacion"] == 5.0
    assert impacto["detalle_reutilizacion"][0]["categoria"] == "Fuentes y cargadores"


def test_factores_impacto_de_las_categorias_nuevas(client, db):
    make_item(categoria="Luminarias", estado="Recuperado", peso=0.3)
    make_item(categoria="Fuentes y cargadores", estado="Recuperado", peso=0.5)
    make_item(categoria="Redes / CCTV / Comunicaciones", estado="Recuperado", peso=1.0)
    make_item(categoria="Celulares", estado="Recuperado", peso=0.2)
    make_item(categoria="Pequeños electrodomésticos / Climatización / Hogar", estado="Recuperado", peso=3.0)
    make_item(categoria="Monitores", estado="Recuperado", peso=4.0)
    make_item(categoria="Memorias RAM", estado="Recuperado", peso=0.02)
    make_item(categoria="Disqueteras", estado="Recuperado", peso=0.5)
    make_item(categoria="Unidades ópticas", estado="Recuperado", peso=0.7)
    make_item(categoria="Procesadores (CPU)", estado="Recuperado", peso=0.05)
    make_item(categoria="Placa madre", estado="Recuperado", peso=0.4)
    make_item(categoria="Placas verde", estado="Recuperado", peso=0.2)
    make_item(categoria="Placas marrones", estado="Recuperado", peso=0.2)
    make_item(categoria="Impresoras y Escáneres", estado="Recuperado", peso=6.0)

    impacto = calcular_impacto(db)
    assert impacto["reutilizacion"] == 15.0 + 5.0 + 8.0 + 60.0 + 40.0 + 80.0 + 3.0 + 5.0 + 5.0 + 10.0 + 8.0 + 6.0 + 4.0 + 50.0
    assert impacto["total"] == 299.0
    categorias = {d["categoria"] for d in impacto["detalle_reutilizacion"]}
    assert categorias == set(FICHAS_DINAMICAS) | {"Celulares", "Placas verde", "Placas marrones"}


def test_editar_item_legado_con_ficha_preserva_origen_y_donacion(client, db):
    parent_id = make_item(categoria="Electrodomésticos menores", estado="Recuperado", peso=2.0)
    with SessionLocal() as session:
        parent = session.get(Item, parent_id)
        ingreso = session.get(Ingreso, parent.ingreso_id)
        child = crear_items(
            session,
            ingreso=ingreso,
            categoria="Cables",
            marca="",
            modelo="",
            cantidad=1,
            peso_unitario=0.1,
            estado="Recuperado",
            origen_id=parent.id,
            fecha=datetime(2026, 1, 2, 3, 4),
        )[0]
        session.commit()
        child_id = child.id

    respuesta = client.post(
        f"/inventario/{parent_id}/editar",
        data={
            "categoria": "Pequeños electrodomésticos / Climatización / Hogar",
            "marca": "Philips",
            "modelo": "Airfryer",
            "peso_unitario": "2.5",
            "ficha_3_0": "Otro",
            "ficha_otro_3_0": "Freidora de aire",
            "ficha_3_1": "1500",
            "ficha_3_2": "220 V",
            "ficha_3_3": "Plástico",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    item = _item(db, parent_id)
    assert item.categoria == "Pequeños electrodomésticos / Climatización / Hogar"
    assert item.peso_unitario == 2.5
    assert item.estado == "Recuperado"
    assert db.get(Item, child_id).origen_id == parent_id
    assert _specs(item)["Tipo de artefacto"] == "Freidora de aire"
