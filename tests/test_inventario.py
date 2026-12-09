from datetime import datetime

from app.database import SessionLocal
from app.models import BorradoSeguro, Donacion, Ingreso, Item, ItemEspecificacion
from app.constants import ESTADOS
from app.services.codigos import next_code
from app.services.impacto import calcular_impacto
from app.services.inventario import crear_items
from tests.conftest import make_item


def test_estados_exactos_en_filtro(client):
    html = client.get("/inventario").text
    for estado in ESTADOS:
        assert estado in html
    assert len(ESTADOS) == 7


def test_listado_filtros_y_exportar_csv(client):
    make_item(categoria="Monitores", estado="Para donar", marca="Samsung", modelo="SyncMaster")
    make_item(categoria="Cables", estado="En recepción", marca="Genérico", modelo="VGA")

    html = client.get("/inventario?estado=Para+donar").text
    assert "Para donar" in html
    assert "SyncMaster" in html

    csv_response = client.get("/inventario?estado=Para+donar&export=csv")
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "RAEE-2026-000001" in csv_response.text
    assert "Samsung" in csv_response.text


def test_cable_nuevas_opciones_y_manual_otro_en_edicion(client, db):
    item_id = make_item(categoria="Cables", subcategoria="VGA", peso=0.2)

    # Nueva opción de la lista ampliada
    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Cables",
            "subcategoria": "USB-C",
            "marca": "Genérico",
            "modelo": "1m",
            "peso_unitario": "0.1",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    db.expire_all()
    item = db.get(Item, item_id)
    assert item.subcategoria == "USB-C"

    # Valor fuera de lista existente (compatibilidad) se acepta y se muestra
    r2 = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Cables",
            "subcategoria": "Cable raro legado",
            "marca": "Genérico",
            "modelo": "1m",
            "peso_unitario": "0.1",
        },
        follow_redirects=False,
    )
    assert r2.status_code == 303
    db.expire_all()
    assert db.get(Item, item_id).subcategoria == "Cable raro legado"

    # Entrada manual con "Otros"
    r3 = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Cables",
            "subcategoria": "Otros",
            "subcategoria_otro": "Cable serial custom DB9",
            "marca": "Genérico",
            "modelo": "",
            "peso_unitario": "0.1",
        },
        follow_redirects=False,
    )
    assert r3.status_code == 303
    db.expire_all()
    item = db.get(Item, item_id)
    assert item.subcategoria == "Cable serial custom DB9"

    detalle = client.get(f"/inventario/{item_id}").text
    assert "Cable serial custom DB9" in detalle

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "Cable serial custom DB9" in form
    # debe precargar "Otros" y mostrar el texto manual
    assert 'name="subcategoria_otro"' in form


def test_cambiar_estado_y_especificaciones(client, db):
    item_id = make_item()
    response = client.post(
        f"/inventario/{item_id}/estado", data={"estado": "Recuperado"}, follow_redirects=False
    )
    assert response.status_code == 303
    assert db.get(Item, item_id).estado == "Recuperado"

    client.post(
        f"/inventario/{item_id}/especificaciones",
        data={"clave": "Tipo (DDR1/DDR2/DDR3/DDR4/DDR5)", "valor": "DDR4"},
        follow_redirects=False,
    )
    item = db.get(Item, item_id)
    assert any(e.clave.startswith("Tipo") and e.valor == "DDR4" for e in item.especificaciones)

    esp = item.especificaciones[0]
    client.post(f"/inventario/{item_id}/especificaciones/{esp.id}/eliminar", follow_redirects=False)
    assert db.query(ItemEspecificacion).filter(ItemEspecificacion.item_id == item_id).count() == 0


def test_ficha_almacenamiento_y_borrado(client, db):
    item_id = make_item(
        categoria="Unidades de Almacenamiento",
        estado="Recuperado",
        numero_serie="SN-ABC",
        tipo_unidad="SSD",
        factor_forma="2.5\"",
        interfaz="SATA",
        capacidad="240 GB",
        salud_smart="Saludable",
        disposicion="Pendiente de borrado/destrucción",
    )
    html = client.get(f"/inventario/{item_id}").text
    assert "SN-ABC" in html
    assert "240 GB" in html
    assert "Borrado seguro / Destrucción" in html


def test_ficha_ofrece_editar_y_formulario_precargado(client):
    item_id = make_item(peso=0.0, categoria="Monitores", marca="Samsung", modelo="SyncMaster")

    ficha = client.get(f"/inventario/{item_id}").text
    assert f"/inventario/{item_id}/editar" in ficha
    assert "Editar datos del ítem" in ficha

    formulario = client.get(f"/inventario/{item_id}/editar").text
    assert f'action="/inventario/{item_id}/editar"' in formulario
    assert 'name="peso_unitario"' in formulario
    assert 'value="0.000"' in formulario
    assert 'value="Samsung"' in formulario
    assert 'value="SyncMaster"' in formulario
    assert "Ficha de almacenamiento" in formulario
    assert "no se modifica" in formulario


def test_editar_peso_actualiza_totales_y_respeta_peso_declarado(client, db):
    item_id = make_item(peso=0.0, categoria="Monitores", estado="Recuperado")

    respuesta = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Monitores",
            "marca": "LG",
            "modelo": "Flatron",
            "peso_unitario": "4.750",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303
    assert respuesta.headers["location"].startswith(f"/inventario/{item_id}?ok=")

    db.expire_all()
    item = db.get(Item, item_id)
    assert item.peso_unitario == 4.75
    assert item.marca == "LG"
    assert item.modelo == "Flatron"
    assert item.categoria == "Monitores"
    assert item.ingreso.peso_declarado == 100.0

    detalle = client.get(f"/ingresos/{item.ingreso_id}").text
    assert "4.75 kg registrados" in detalle
    assert "4.750 kg" in detalle
    assert "100.00 kg" in detalle

    listado = client.get("/inventario").text
    assert "4.750 kg" in listado
    assert "LG" in listado

    panel = client.get("/").text
    assert "4.8" in panel

    exportado = client.get("/inventario?export=csv").text
    assert "4.750" in exportado
    assert "LG" in exportado


def test_editar_categoria_recalcula_impacto_sin_tocar_peso_declarado(client, db):
    item_id = make_item(categoria="Monitores", estado="Recuperado", peso=2.0)
    assert calcular_impacto(db)["reutilizacion"] == 80.0

    respuesta = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Notebooks",
            "subcategoria": "VGA",
            "marca": "Lenovo",
            "modelo": "ThinkPad",
            "peso_unitario": "2",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    db.expire_all()
    item = db.get(Item, item_id)
    assert item.categoria == "Notebooks"
    assert item.subcategoria == ""
    assert item.ingreso.peso_declarado == 100.0

    impacto = calcular_impacto(db)
    assert impacto["reutilizacion"] == 120.0
    assert impacto["total"] == 120.0


def test_editar_subcategoria_y_ficha_de_almacenamiento(client, db):
    item_id = make_item(categoria="Cables", peso=0.5, estado="En revisión")

    client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Cables",
            "subcategoria": "HDMI",
            "marca": "Genérico",
            "modelo": "2 m",
            "peso_unitario": "0.75",
        },
        follow_redirects=False,
    )
    db.expire_all()
    item = db.get(Item, item_id)
    assert item.subcategoria == "HDMI"
    assert item.peso_unitario == 0.75

    client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Unidades de Almacenamiento",
            "subcategoria": "HDMI",
            "marca": "Seagate",
            "modelo": "Barracuda",
            "peso_unitario": "0.6",
            "numero_serie": "SN-EDIT-01",
            "tipo_unidad": "HDD",
            "factor_forma": '3.5"',
            "interfaz": "SATA",
            "capacidad": "500 GB",
            "salud_smart": "Saludable",
            "disposicion": "Para donar",
        },
        follow_redirects=False,
    )
    db.expire_all()
    item = db.get(Item, item_id)
    assert item.categoria == "Unidades de Almacenamiento"
    assert item.subcategoria == ""
    assert item.tipo_unidad == "HDD"
    assert item.numero_serie == "SN-EDIT-01"
    assert item.capacidad == "500 GB"

    ficha = client.get(f"/inventario/{item_id}").text
    assert "SN-EDIT-01" in ficha
    assert "500 GB" in ficha

    formulario = client.get(f"/inventario/{item_id}/editar").text
    assert 'value="SN-EDIT-01"' in formulario
    assert 'value="500 GB"' in formulario
    assert '<option value="HDD" selected>HDD</option>' in formulario


def test_editar_rechaza_peso_y_categoria_invalidos(client, db):
    item_id = make_item(peso=2.0, categoria="Monitores", marca="Original")

    for datos in (
        {"categoria": "Monitores", "marca": "Cambio", "peso_unitario": "-1"},
        {"categoria": "Monitores", "marca": "Cambio", "peso_unitario": "abc"},
        {"categoria": "No existe", "marca": "Cambio", "peso_unitario": "2"},
        # "No existe" ya no se rechaza: cables admite escritura manual/fuera de lista para compatibilidad.

    ):
        respuesta = client.post(
            f"/inventario/{item_id}/editar", data=datos, follow_redirects=False
        )
        assert respuesta.status_code == 303
        assert f"/inventario/{item_id}/editar?error=" in respuesta.headers["location"]

    db.expire_all()
    item = db.get(Item, item_id)
    assert item.categoria == "Monitores"
    assert item.subcategoria == ""
    assert item.marca == "Original"
    assert item.peso_unitario == 2.0


def test_editar_especificaciones_desde_la_ficha(client, db):
    item_id = make_item(categoria="Memorias RAM")
    client.post(
        f"/inventario/{item_id}/especificaciones",
        data={"clave": "Tipo", "valor": "DDR3"},
        follow_redirects=False,
    )
    db.expire_all()
    esp = db.query(ItemEspecificacion).filter(ItemEspecificacion.item_id == item_id).one()
    esp_id = esp.id

    ficha = client.get(f"/inventario/{item_id}").text
    assert f'action="/inventario/{item_id}/especificaciones/{esp_id}"' in ficha
    assert 'value="DDR3"' in ficha

    respuesta = client.post(
        f"/inventario/{item_id}/especificaciones/{esp_id}",
        data={"clave": "Tipo", "valor": "DDR4"},
        follow_redirects=False,
    )
    assert respuesta.status_code == 303
    assert respuesta.headers["location"].startswith(f"/inventario/{item_id}?ok=")

    db.expire_all()
    assert db.get(ItemEspecificacion, esp_id).valor == "DDR4"

    # Una especificación no se puede editar desde la ficha de otro ítem.
    otro_item = make_item(categoria="Memorias RAM")
    cruzada = client.post(
        f"/inventario/{otro_item}/especificaciones/{esp_id}",
        data={"clave": "Tipo", "valor": "DDR5"},
        follow_redirects=False,
    )
    assert cruzada.status_code == 303
    assert f"/inventario/{otro_item}?error=" in cruzada.headers["location"]
    db.expire_all()
    assert db.get(ItemEspecificacion, esp_id).valor == "DDR4"

    # La clave vacía se rechaza sin tocar la especificación.
    vacia = client.post(
        f"/inventario/{item_id}/especificaciones/{esp_id}",
        data={"clave": "", "valor": "X"},
        follow_redirects=False,
    )
    assert vacia.status_code == 303
    assert f"/inventario/{item_id}?error=" in vacia.headers["location"]
    db.expire_all()
    assert db.get(ItemEspecificacion, esp_id).clave == "Tipo"


def test_editar_preserva_estado_fecha_donacion_origen_y_borrado(client, db):
    parent_id = make_item(categoria="Monitores", estado="Recuperado", fecha=datetime(2026, 1, 2, 3, 4))

    with SessionLocal() as session:
        parent = session.get(Item, parent_id)
        ingreso = session.get(Ingreso, parent.ingreso_id)
        child = crear_items(
            session,
            ingreso=ingreso,
            categoria="Memorias RAM",
            marca="",
            modelo="",
            cantidad=1,
            peso_unitario=0.1,
            estado="Recuperado",
            origen_id=parent.id,
            fecha=parent.fecha,
        )[0]
        donacion = Donacion(
            codigo=next_code(session, "DON", 5, 2026),
            entidad_id=ingreso.generador_id,
            fecha=datetime(2026, 2, 3, 4, 5),
            observaciones="",
        )
        session.add(donacion)
        session.flush()
        parent.estado = "Donado"
        parent.donacion_id = donacion.id
        parent.fecha_donacion = datetime(2026, 2, 3, 4, 5)
        borrado = BorradoSeguro(
            item_id=parent.id,
            entidad_origen_id=ingreso.generador_id,
            tipo="HDD",
            capacidad="500 GB",
            interfaz="SATA",
            salud_smart="Saludable",
            numero_serie_verificado="SN-ORIGINAL",
            modalidad="Destrucción física",
            herramienta="Martillo",
            metodo="Destrucción",
            fecha_hora=datetime(2026, 2, 4, 5, 6),
            estandar="Físico",
            comprobante_path="comprobante.pdf",
        )
        session.add(borrado)
        session.commit()
        child_id = child.id
        donacion_id = donacion.id
        borrado_id = borrado.id

    respuesta = client.post(
        f"/inventario/{parent_id}/editar",
        data={
            "categoria": "Notebooks",
            "marca": "Lenovo",
            "modelo": "ThinkPad",
            "peso_unitario": "3.5",
        },
        follow_redirects=False,
    )
    assert respuesta.status_code == 303

    db.expire_all()
    parent = db.get(Item, parent_id)
    assert parent.categoria == "Notebooks"
    assert parent.peso_unitario == 3.5
    assert parent.estado == "Donado"
    assert parent.fecha == datetime(2026, 1, 2, 3, 4)
    assert parent.donacion_id == donacion_id
    assert parent.fecha_donacion == datetime(2026, 2, 3, 4, 5)
    assert parent.origen_id is None
    assert db.get(Item, child_id).origen_id == parent_id
    assert db.get(BorradoSeguro, borrado_id).item_id == parent_id
    assert db.get(BorradoSeguro, borrado_id).numero_serie_verificado == "SN-ORIGINAL"


def test_storage_interfaz_otro_texto_libre_en_edicion(client, db):
    item_id = make_item(categoria="Unidades de Almacenamiento", numero_serie="SN-IFACE-1", interfaz="SATA")

    r = client.post(
        f"/inventario/{item_id}/editar",
        data={
            "categoria": "Unidades de Almacenamiento",
            "marca": "WD",
            "modelo": "Blue",
            "peso_unitario": "0.5",
            "tipo_unidad": "SSD SATA",
            "factor_forma": '2.5"',
            "interfaz": "Otro",
            "interfaz_otro": "PCIe Gen3 x4",
            "capacidad": "480 GB",
            "numero_serie": "SN-IFACE-1",
            "salud_smart": "Saludable",
            "disposicion": "Uso propio",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    db.expire_all()
    item = db.get(Item, item_id)
    assert item.interfaz == "PCIe Gen3 x4"
    assert item.tipo_unidad == "SSD SATA"

    form = client.get(f"/inventario/{item_id}/editar").text
    assert "PCIe Gen3 x4" in form
