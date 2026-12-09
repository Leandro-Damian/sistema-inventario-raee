from datetime import datetime

from app.models import Ingreso, Item
from app.services.impacto import calcular_impacto
from tests.conftest import make_ingreso


def _items_de(db, ingreso_id):
    db.expire_all()
    return db.query(Item).filter(Item.ingreso_id == ingreso_id).order_by(Item.codigo).all()


def test_detalle_ofrece_agregar_items_y_formulario_reusa_catalogos(client, db):
    ingreso_id = make_ingreso()

    detalle = client.get(f"/ingresos/{ingreso_id}").text
    assert f"/ingresos/{ingreso_id}/items/nuevo" in detalle
    assert "Agregar ítems faltantes" in detalle

    formulario = client.get(f"/ingresos/{ingreso_id}/items/nuevo").text
    assert f'action="/ingresos/{ingreso_id}/items/nuevo"' in formulario
    assert 'name="item_count"' in formulario
    assert "Ítems faltantes" in formulario
    assert "Tipo de cable" in formulario
    assert "Ficha de almacenamiento" in formulario
    assert "no se modifica" in formulario
    assert "Agregar ítems al ingreso" in formulario


def test_agregar_hdds_a_ingreso_existente_no_toca_peso_declarado(client, db):
    fecha = datetime(2026, 10, 14, 9, 30)
    ingreso_id = make_ingreso(fecha=fecha)
    assert _items_de(db, ingreso_id) == []

    datos = {
        "item_count": "1",
        "item_categoria_0": "Unidades de Almacenamiento",
        "item_marca_0": "Seagate",
        "item_modelo_0": "Barracuda",
        "item_cantidad_0": "3",
        "item_peso_0": "0.6",
        "item_attr_count_0": "0",
        "item_numero_serie_0": "SN-FALTANTE-001",
        "item_tipo_unidad_0": "HDD",
        "item_factor_forma_0": '3.5"',
        "item_interfaz_0": "SATA",
        "item_capacidad_0": "500 GB",
        "item_salud_smart_0": "Saludable",
        "item_disposicion_0": "Para donar",
    }
    respuesta = client.post(f"/ingresos/{ingreso_id}/items/nuevo", data=datos, follow_redirects=False)
    assert respuesta.status_code == 303
    assert respuesta.headers["location"].startswith(f"/ingresos/{ingreso_id}?ok=")

    items = _items_de(db, ingreso_id)
    assert [i.codigo for i in items] == [
        "RAEE-2026-000001", "RAEE-2026-000002", "RAEE-2026-000003"
    ]
    assert all(i.estado == "En recepción" for i in items)
    assert all(i.fecha == fecha for i in items)
    assert all(i.categoria == "Unidades de Almacenamiento" for i in items)
    assert all(i.subcategoria == "" for i in items)
    assert all(i.peso_unitario == 0.6 for i in items)
    assert all(i.numero_serie == "SN-FALTANTE-001" and i.capacidad == "500 GB" for i in items)

    db.expire_all()
    assert db.get(Ingreso, ingreso_id).peso_declarado == 100.0

    detalle = client.get(f"/ingresos/{ingreso_id}").text
    assert "RAEE-2026-000003" in detalle
    assert '<p class="mt-2 text-3xl font-bold text-slate-900">3</p>' in detalle
    assert "1.80 kg registrados" in detalle
    assert "100.00 kg" in detalle

    listado = client.get("/ingresos").text
    assert '<td class="px-4 py-3 text-slate-600">3</td>' in listado
    assert "100.0 kg" in listado

    panel = client.get("/").text
    assert '<p class="mt-2 text-3xl font-bold text-slate-900">3</p>' in panel
    assert "1.8" in panel

    assert calcular_impacto(db)["total"] == 0.0


def test_agregar_cables_y_monitores_guarda_subcategoria_y_ficha(client, db):
    ingreso_id = make_ingreso()
    datos = {
        "item_count": "2",
        "item_categoria_0": "Cables",
        "item_subcategoria_0": "VGA",
        "item_marca_0": "Genérico",
        "item_cantidad_0": "2",
        "item_peso_0": "0.2",
        "item_attr_count_0": "1",
        "item_attr_clave_0_0": "Largo",
        "item_attr_valor_0_0": "1.5 m",
        "item_categoria_1": "Monitores",
        "item_marca_1": "LG",
        "item_cantidad_1": "1",
        "item_peso_1": "3.5",
        "item_attr_count_1": "0",
        "item_ficha_1_0": "LED",
        "item_ficha_1_1": '24"',
        "item_ficha_1_2": "VGA + HDMI",
        "item_ficha_1_3": "Cable directo (220V interna)",
    }
    respuesta = client.post(f"/ingresos/{ingreso_id}/items/nuevo", data=datos, follow_redirects=False)
    assert respuesta.status_code == 303

    items = _items_de(db, ingreso_id)
    assert len(items) == 3
    assert [i.subcategoria for i in items] == ["VGA", "VGA", ""]
    assert [s.clave for s in items[0].especificaciones] == ["Largo"]
    assert items[0].especificaciones[0].valor == "1.5 m"
    specs_monitor = {s.clave: s.valor for s in items[2].especificaciones}
    assert specs_monitor["Tecnología de panel"] == "LED"
    assert specs_monitor["Pulgadas / Tamaño"] == '24"'
    assert specs_monitor["Conectividad / Entradas"] == "VGA + HDMI"
    assert specs_monitor["Tipo de alimentación"] == "Cable directo (220V interna)"

    detalle = client.get(f"/ingresos/{ingreso_id}").text
    assert "3.90 kg registrados" in detalle
    assert "VGA" in detalle


def test_agregar_cable_nueva_opcion_y_manual_otros(client, db):
    ingreso_id = make_ingreso()
    datos = {
        "item_count": "2",
        "item_categoria_0": "Cables",
        "item_subcategoria_0": "DisplayPort",
        "item_marca_0": "",
        "item_modelo_0": "",
        "item_cantidad_0": "1",
        "item_peso_0": "0.1",
        "item_attr_count_0": "0",
        "item_categoria_1": "Cables",
        "item_subcategoria_1": "Otros",
        "item_subcategoria_otro_1": "Cable de carga DC 5.5mm",
        "item_marca_1": "",
        "item_modelo_1": "",
        "item_cantidad_1": "1",
        "item_peso_1": "0.1",
        "item_attr_count_1": "0",
    }
    r = client.post(f"/ingresos/{ingreso_id}/items/nuevo", data=datos, follow_redirects=False)
    assert r.status_code == 303

    items = _items_de(db, ingreso_id)
    assert [i.subcategoria for i in items] == ["DisplayPort", "Cable de carga DC 5.5mm"]

    detalle = client.get(f"/ingresos/{ingreso_id}").text
    assert "DisplayPort" in detalle
    assert "Cable de carga DC 5.5mm" in detalle


def test_agregar_sin_filas_validas_no_crea_items(client, db):
    ingreso_id = make_ingreso()
    respuesta = client.post(
        f"/ingresos/{ingreso_id}/items/nuevo",
        data={"item_count": "1", "item_categoria_0": ""},
        follow_redirects=False,
    )
    assert respuesta.status_code == 303
    assert "/items/nuevo?error=" in respuesta.headers["location"]
    assert _items_de(db, ingreso_id) == []


def test_agregar_items_a_ingreso_inexistente_redirige(client):
    respuesta = client.get("/ingresos/999/items/nuevo", follow_redirects=False)
    assert respuesta.status_code == 303
    assert respuesta.headers["location"].startswith("/ingresos?error=")
