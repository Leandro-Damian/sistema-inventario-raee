from app.models import Donacion, Item
from tests.conftest import make_entidad, make_item


def test_donacion_cambia_estado_y_genera_acta(client, db):
    receptor_id = make_entidad("Fundación Test", tipo="Receptor de donaciones")
    item1 = make_item(categoria="Monitores", estado="Para donar", marca="Samsung", modelo="SyncMaster")
    item2 = make_item(categoria="Computadoras de escritorio (Gabinete)", estado="Recuperado", marca="HP", modelo="6000")

    response = client.post(
        "/donaciones/nueva",
        data={
            "entidad_id": str(receptor_id),
            "fecha": "2026-11-05",
            "observaciones": "Entrega a escuela técnica",
            "item_ids": [str(item1), str(item2)],
        },
        follow_redirects=False,
    )
    assert response.status_code == 303

    donacion = db.query(Donacion).one()
    assert donacion.codigo == "DON-2026-00001"
    assert len(donacion.items) == 2
    assert db.get(Item, item1).estado == "Donado"
    assert db.get(Item, item2).estado == "Donado"
    assert db.get(Item, item1).donacion_id == donacion.id

    acta = client.get(f"/donaciones/{donacion.id}/acta").text
    assert "Acta de entrega y donación" in acta
    assert "RAEE-2026-000001" in acta
    assert "RAEE-2026-000002" in acta
    assert "Fundación Test" in acta
    # variante por defecto = trazabilidad
    assert "Peso total:" in acta
    assert ">Código<" in acta
    assert ">Peso<" in acta
    # Identidad institucional
    assert "Electrogreem S.R.L." in acta
    assert "Gestión integral de RAEE · Tucumán, Argentina" in acta
    assert "Gerencia - Electrogreem S.R.L." in acta
    assert "Electrogreem S.R.L. · Ingeniería Electrónica RAEES" in acta
    # Firma dinámica del receptor
    assert "Fundación Test — Receptor" in acta
    assert "Firma y aclaración" in acta
    # El cuerpo del acta no debe usar el nombre viejo
    inicio = acta.find('<article')
    assert "Electrogreem - Inventario" not in acta[inicio:]
    # En la vista de acta solo deben estar los botones Imprimir acta y Volver
    assert ">Imprimir acta<" in acta
    assert f'href="/donaciones/{donacion.id}"' in acta
    assert ">Volver<" in acta
    assert "Acta de trazabilidad" not in acta

    # Variante explícita trazabilidad
    traz = client.get(f"/donaciones/{donacion.id}/acta?variante=trazabilidad").text
    assert "RAEE-2026-000001" in traz
    assert "RAEE-2026-000002" in traz
    assert "Peso total:" in traz
    assert ">Código<" in traz
    assert ">Peso<" in traz
    assert "Total de equipos:" in traz
    assert ">Imprimir acta<" in traz
    assert ">Volver<" in traz
    assert "Acta de trazabilidad" not in traz
    assert "Fundación Test — Receptor" in traz

    # Variante entrega (institución/escuela): sin código ni peso
    entrega = client.get(f"/donaciones/{donacion.id}/acta?variante=entrega").text
    assert "RAEE-2026-000001" not in entrega
    assert "Peso total:" not in entrega
    assert ">Código<" not in entrega
    assert ">Peso<" not in entrega
    assert "Total de equipos:" in entrega
    assert ">Cant.<" in entrega
    assert "Fundación Test" in entrega
    assert "Fundación Test — Receptor" in entrega
    assert "Acta de entrega y donación" in entrega
    # Identidad institucional también en entrega
    assert "Electrogreem S.R.L." in entrega
    assert "Gestión integral de RAEE · Tucumán, Argentina" in entrega
    assert "Gerencia - Electrogreem S.R.L." in entrega
    assert "Electrogreem S.R.L. · Ingeniería Electrónica RAEES" in entrega
    inicio_entrega = entrega.find('<article')
    assert "Electrogreem - Inventario" not in entrega[inicio_entrega:]
    assert ">Imprimir acta<" in entrega
    assert ">Volver<" in entrega
    assert "Acta de trazabilidad" not in entrega

    # Detalle ofrece ambas variantes con textos exactos en los botones
    detalle = client.get(f"/donaciones/{donacion.id}").text
    assert f"/donaciones/{donacion.id}/acta?variante=trazabilidad" in detalle
    assert f"/donaciones/{donacion.id}/acta?variante=entrega" in detalle
    assert ">Acta de trazabilidad<" in detalle
    assert ">Acta de entrega<" in detalle
    # No deben quedar textos largos/anteriores
    assert "Acta de trazabilidad (Electrogreem)" not in detalle
    assert "Acta de entrega (institución / escuela)" not in detalle


def test_donacion_sin_items_es_rechazada(client):
    receptor_id = make_entidad("Fundación Test", tipo="Receptor de donaciones")
    response = client.post(
        "/donaciones/nueva",
        data={"entidad_id": str(receptor_id), "fecha": "2026-11-05"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "error=" in response.headers["location"]


def test_acta_entrega_agrupa_repetidos_y_trazabilidad_mantiene_unidades(client, db):
    receptor_id = make_entidad("Escuela Técnica N1", tipo="Receptor de donaciones")
    # 6 monitores idénticos (mismo equipo/marca/modelo/peso) + 1 distinto
    ids = []
    for _ in range(6):
        ids.append(make_item(categoria="Monitores", estado="Para donar", marca="Dell", modelo="P2214H", peso=3.5))
    otro = make_item(categoria="Notebooks", estado="Recuperado", marca="Lenovo", modelo="T14", peso=1.8)
    ids.append(otro)

    r = client.post(
        "/donaciones/nueva",
        data={
            "entidad_id": str(receptor_id),
            "fecha": "2026-12-01",
            "item_ids": [str(i) for i in ids],
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    donacion = db.query(Donacion).one()

    # ENTREGA: agrupa los 6 monitores idénticos en una fila con CANT. 6
    entrega = client.get(f"/donaciones/{donacion.id}/acta?variante=entrega").text
    assert ">Equipo<" in entrega
    assert ">Marca / Modelo<" in entrega
    assert ">Cant.<" in entrega
    assert ">Código<" not in entrega
    assert ">Peso<" not in entrega
    assert "Peso total:" not in entrega
    # Fila agrupada Dell (cantidad 6)
    assert "Dell P2214H" in entrega
    assert ">6<" in entrega
    # El notebook queda separado
    assert "Lenovo T14" in entrega
    assert ">1<" in entrega
    # Total real de unidades donadas
    assert "<strong>Total de equipos:</strong> 7" in entrega
    # No muestra códigos individuales
    assert "RAEE-" not in entrega
    # Firma receptor dinámica
    assert "Escuela Técnica N1 — Receptor" in entrega

    # TRAZABILIDAD: mantiene filas separadas por unidad/código, totales reales
    traz = client.get(f"/donaciones/{donacion.id}/acta?variante=trazabilidad").text
    assert ">Código<" in traz
    assert ">Peso<" in traz
    assert "Peso total:" in traz
    # 7 códigos RAEE presentes (uno por unidad)
    for i in range(1, 8):
        assert f"RAEE-2026-{i:06d}" in traz
    assert "<strong>Total de equipos:</strong> 7" in traz
    # 6*3.5 + 1.8 = 22.8
    assert "<strong>Peso total:</strong> 22.80 kg" in traz
    assert "Escuela Técnica N1 — Receptor" in traz


def test_acta_lista_larga_a4_y_paginacion(client, db):
    receptor_id = make_entidad("Comuna Rural", tipo="Receptor de donaciones")
    ids = []
    for n in range(18):
        ids.append(make_item(categoria="Monitores", estado="Para donar", marca="HP", modelo=f"E{n}", peso=2.0))
    r = client.post(
        "/donaciones/nueva",
        data={"entidad_id": str(receptor_id), "fecha": "2026-12-02", "item_ids": [str(i) for i in ids]},
        follow_redirects=False,
    )
    assert r.status_code == 303
    donacion = db.query(Donacion).one()

    for variante in ("trazabilidad", "entrega"):
        html = client.get(f"/donaciones/{donacion.id}/acta?variante={variante}").text
        # estilos A4 / paginación
        assert "size: A4" in html
        assert "table-header-group" in html
        assert "break-inside: avoid" in html or "page-break-inside: avoid" in html
        assert "acta-signatures" in html
        assert "Total de equipos:" in html
        assert "Comuna Rural — Receptor" in html

    traz = client.get(f"/donaciones/{donacion.id}/acta?variante=trazabilidad").text
    assert "<strong>Total de equipos:</strong> 18" in traz
    assert "<strong>Peso total:</strong> 36.00 kg" in traz
    entrega = client.get(f"/donaciones/{donacion.id}/acta?variante=entrega").text
    assert "<strong>Total de equipos:</strong> 18" in entrega
    assert "Peso total:" not in entrega


def test_acta_26_items_repetidos_trazabilidad_y_entrega(client, db):
    receptor_id = make_entidad("Escuela San Martin", tipo="Receptor de donaciones")
    ids = []
    # 26 items: 20 monitores iguales + 6 notebooks iguales (total 26)
    for _ in range(20):
        ids.append(make_item(categoria="Monitores", estado="Para donar", marca="Dell", modelo="P2214H", peso=3.0))
    for _ in range(6):
        ids.append(make_item(categoria="Notebooks", estado="Recuperado", marca="Lenovo", modelo="T14", peso=1.5))

    r = client.post(
        "/donaciones/nueva",
        data={"entidad_id": str(receptor_id), "fecha": "2026-12-05", "item_ids": [str(i) for i in ids]},
        follow_redirects=False,
    )
    assert r.status_code == 303
    donacion = db.query(Donacion).one()

    # Trazabilidad
    traz = client.get(f"/donaciones/{donacion.id}/acta?variante=trazabilidad")
    assert traz.status_code == 200
    html = traz.text
    assert ">Código<" in html
    assert ">Equipo<" in html
    assert ">Marca / Modelo<" in html
    assert ">Peso<" in html
    assert html.count("<td") >= 26 * 4  # 4 columnas por fila, 26 filas
    assert "RAEE-" in html
    assert "<strong>Total de equipos:</strong> 26" in html
    # 20*3.0 + 6*1.5 = 69.0
    assert "<strong>Peso total:</strong> 69.00 kg" in html

    # Entrega
    entrega = client.get(f"/donaciones/{donacion.id}/acta?variante=entrega")
    assert entrega.status_code == 200
    html_e = entrega.text
    assert ">Equipo<" in html_e
    assert ">Marca / Modelo<" in html_e
    assert ">Cant.<" in html_e
    assert ">Código<" not in html_e
    assert ">Peso<" not in html_e
    assert "Peso total:" not in html_e
    # Agrupado: 2 filas (monitores y notebooks)
    assert "Dell P2214H" in html_e
    assert "Lenovo T14" in html_e
    assert ">20<" in html_e
    assert ">6<" in html_e
    assert "<strong>Total de equipos:</strong> 26" in html_e
    # debe haber filas reales en tbody
    assert html_e.count("<tr>") >= 3  # header + 2 filas
