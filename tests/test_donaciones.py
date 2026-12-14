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
    assert "Peso total:" in traz
    assert ">Código<" in traz
    assert ">Peso<" in traz
    assert "Total de equipos:" in traz
    assert ">Imprimir acta<" in traz
    assert ">Volver<" in traz
    assert "Acta de trazabilidad" not in traz

    # Variante entrega (institución/escuela): sin código ni peso
    entrega = client.get(f"/donaciones/{donacion.id}/acta?variante=entrega").text
    assert "RAEE-2026-000001" not in entrega
    assert "Peso total:" not in entrega
    assert ">Código<" not in entrega
    assert ">Peso<" not in entrega
    assert "Total de equipos:" in entrega
    assert "Fundación Test" in entrega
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
