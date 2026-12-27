from app.models import MovimientoMaterial, TipoMaterial


def _crear_tipo(client, nombre="Plata", factor="45.5"):
    r = client.post("/materiales/tipos", data={"nombre": nombre, "factor_co2e": factor}, follow_redirects=False)
    assert r.status_code == 303
    return r


def _mov(client, tipo_material_id, tipo="alta", kg="10", fecha="2026-10-20T10:00", referencia="", observacion="", reciclador_id=""):
    return client.post(
        "/materiales/movimientos",
        data={
            "tipo": tipo,
            "tipo_material_id": str(tipo_material_id),
            "kg": str(kg),
            "fecha": fecha,
            "referencia": referencia,
            "observacion": observacion,
            "reciclador_id": reciclador_id,
        },
        follow_redirects=False,
    )


def test_crear_tipo_material_y_movimientos(client, db):
    response = client.post(
        "/materiales/tipos",
        data={"nombre": "Plata", "factor_co2e": "45.5"},
        follow_redirects=False,
    )
    assert response.status_code == 303

    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Plata").one()
    assert tipo.factor_co2e == 45.5

    client.post(
        "/materiales/movimientos",
        data={
            "tipo": "alta",
            "tipo_material_id": str(tipo.id),
            "kg": "10",
            "fecha": "2026-10-20T10:00",
            "referencia": "Desarme lote 1",
            "observacion": "Contactos recuperados",
        },
        follow_redirects=False,
    )
    client.post(
        "/materiales/movimientos",
        data={
            "tipo": "salida",
            "tipo_material_id": str(tipo.id),
            "kg": "3",
            "fecha": "2026-10-22T10:00",
            "referencia": "Remito 123",
            "observacion": "",
        },
        follow_redirects=False,
    )

    html = client.get("/materiales").text
    assert "Plata" in html
    assert "10.00 kg" in html
    assert "3.00 kg" in html
    assert "7.00 kg" in html


def test_editar_tipo_material_valida_nombre_y_factor(client, db):
    _crear_tipo(client, "Cobre", "10")
    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Cobre").one()

    # nombre vacío
    r = client.post(f"/materiales/tipos/{tipo.id}/editar", data={"nombre": "  ", "factor_co2e": "5"}, follow_redirects=False)
    assert r.status_code == 303
    assert "error=" in r.headers["location"]
    db.refresh(tipo)
    assert tipo.nombre == "Cobre"

    # factor negativo
    r = client.post(f"/materiales/tipos/{tipo.id}/editar", data={"nombre": "Cobre", "factor_co2e": "-1"}, follow_redirects=False)
    assert "error=" in r.headers["location"]
    db.refresh(tipo)
    assert tipo.factor_co2e == 10.0

    # nombre duplicado
    _crear_tipo(client, "Aluminio", "2")
    r = client.post(f"/materiales/tipos/{tipo.id}/editar", data={"nombre": "Aluminio", "factor_co2e": "5"}, follow_redirects=False)
    assert "error=" in r.headers["location"]
    db.refresh(tipo)
    assert tipo.nombre == "Cobre"

    # edición válida
    r = client.post(f"/materiales/tipos/{tipo.id}/editar", data={"nombre": "Cobre limpio", "factor_co2e": "12.5"}, follow_redirects=False)
    assert "ok=" in r.headers["location"]
    db.refresh(tipo)
    assert tipo.nombre == "Cobre limpio"
    assert tipo.factor_co2e == 12.5


def test_toggle_tipo_oculta_de_selector_nuevos_movimientos(client, db):
    _crear_tipo(client, "Plástico ABS", "3")
    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Plástico ABS").one()
    # crear movimiento para conservar historial
    r = _mov(client, tipo.id, tipo="alta", kg="5", referencia="Lote 1")
    assert r.status_code == 303

    html = client.get("/materiales").text
    assert "Plástico ABS" in html
    # aparece en selector de nuevo movimiento (activo)
    assert f'<option value="{tipo.id}">Plástico ABS</option>' in html

    r = client.post(f"/materiales/tipos/{tipo.id}/toggle", follow_redirects=False)
    assert "ok=" in r.headers["location"]
    db.refresh(tipo)
    assert tipo.activo is False

    html = client.get("/materiales").text
    # sigue visible en stock/historial
    assert "Plástico ABS" in html
    assert "Inactivo" in html
    # no aparece como opción activa en selector de nuevo movimiento
    assert f'<option value="{tipo.id}">Plástico ABS</option>' not in html
    # pero el movimiento histórico sigue existiendo
    mov = db.query(MovimientoMaterial).filter(MovimientoMaterial.tipo_material_id == tipo.id).one()
    assert mov.referencia == "Lote 1"


def test_eliminar_tipo_sin_movimientos_y_bloquear_con_historial(client, db):
    _crear_tipo(client, "Vidrio", "1")
    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Vidrio").one()

    # sin movimientos: se elimina
    r = client.post(f"/materiales/tipos/{tipo.id}/eliminar", follow_redirects=False)
    assert "ok=" in r.headers["location"]
    assert db.query(TipoMaterial).filter(TipoMaterial.nombre == "Vidrio").first() is None

    # con movimientos: bloquear
    _crear_tipo(client, "Hierro", "2")
    tipo2 = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Hierro").one()
    _mov(client, tipo2.id, tipo="alta", kg="4")
    r = client.post(f"/materiales/tipos/{tipo2.id}/eliminar", follow_redirects=False)
    assert "error=" in r.headers["location"]
    location = r.headers["location"]
    from urllib.parse import unquote
    msg = unquote(location)
    assert "no se puede eliminar" in msg.lower()
    assert "desactivalo" in msg.lower() or "desactiv" in msg.lower()
    assert db.query(TipoMaterial).filter(TipoMaterial.nombre == "Hierro").one() is not None


def test_editar_movimiento_recalcula_stock(client, db):
    _crear_tipo(client, "Cobre", "10")
    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Cobre").one()
    _mov(client, tipo.id, tipo="alta", kg="10", referencia="R1")
    _mov(client, tipo.id, tipo="salida", kg="3", referencia="R2")
    mov_salida = db.query(MovimientoMaterial).filter(MovimientoMaterial.referencia == "R2").one()

    # editar salida: cambiar a 4 kg y referencia
    r = client.post(
        f"/materiales/movimientos/{mov_salida.id}/editar",
        data={
            "tipo": "salida",
            "tipo_material_id": str(tipo.id),
            "kg": "4",
            "fecha": "2026-10-22T10:00",
            "referencia": "R2-edit",
            "observacion": "ajuste",
            "reciclador_id": "",
        },
        follow_redirects=False,
    )
    assert "ok=" in r.headers["location"]
    db.refresh(mov_salida)
    assert mov_salida.kg == 4.0
    assert mov_salida.referencia == "R2-edit"
    assert mov_salida.observacion == "ajuste"

    html = client.get("/materiales").text
    assert "10.00 kg" in html  # entradas
    assert "4.00 kg" in html   # salidas
    assert "6.00 kg" in html   # stock


def test_eliminar_movimiento_recalcula_stock(client, db):
    _crear_tipo(client, "Aluminio", "8")
    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Aluminio").one()
    _mov(client, tipo.id, tipo="alta", kg="10")
    _mov(client, tipo.id, tipo="salida", kg="2")
    mov_salida = db.query(MovimientoMaterial).filter(MovimientoMaterial.tipo == "salida").one()
    mov_salida_id = mov_salida.id

    r = client.post(f"/materiales/movimientos/{mov_salida_id}/eliminar", follow_redirects=False)
    assert "ok=" in r.headers["location"]
    db.expire_all()
    assert db.query(MovimientoMaterial).filter_by(id=mov_salida_id).first() is None

    html = client.get("/materiales").text
    assert "10.00 kg" in html
    assert "0.00 kg" in html
    # stock vuelve a 10
    assert html.count("10.00 kg") >= 2


def test_rechaza_stock_negativo_al_crear_editar_eliminar(client, db):
    _crear_tipo(client, "Plástico", "1")
    tipo = db.query(TipoMaterial).filter(TipoMaterial.nombre == "Plástico").one()
    _mov(client, tipo.id, tipo="alta", kg="5")

    # crear salida mayor al stock -> rechazado
    r = _mov(client, tipo.id, tipo="salida", kg="6")
    assert "error=" in r.headers["location"]
    assert db.query(MovimientoMaterial).filter(MovimientoMaterial.tipo == "salida").count() == 0

    # crear salida válida
    _mov(client, tipo.id, tipo="salida", kg="3")
    mov_alta = db.query(MovimientoMaterial).filter(MovimientoMaterial.tipo == "alta").one()
    mov_salida = db.query(MovimientoMaterial).filter(MovimientoMaterial.tipo == "salida").one()

    # editar alta para dejar stock negativo (bajar de 5 a 2, con salida 3) -> rechazado
    r = client.post(
        f"/materiales/movimientos/{mov_alta.id}/editar",
        data={
            "tipo": "alta",
            "tipo_material_id": str(tipo.id),
            "kg": "2",
            "fecha": "2026-10-20T10:00",
            "referencia": "",
            "observacion": "",
            "reciclador_id": "",
        },
        follow_redirects=False,
    )
    assert "error=" in r.headers["location"]
    db.refresh(mov_alta)
    assert mov_alta.kg == 5.0

    # eliminar alta dejaría stock negativo (quedarían -3) -> rechazado
    r = client.post(f"/materiales/movimientos/{mov_alta.id}/eliminar", follow_redirects=False)
    assert "error=" in r.headers["location"]
    assert db.get(MovimientoMaterial, mov_alta.id) is not None

    # eliminar salida es válido
    r = client.post(f"/materiales/movimientos/{mov_salida.id}/eliminar", follow_redirects=False)
    assert "ok=" in r.headers["location"]
