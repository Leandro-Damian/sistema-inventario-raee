from pathlib import Path

from app.config import APP_NAME
from app.models import BorradoSeguro
from tests.conftest import make_item


def test_borrado_seguro_con_adjunto_y_certificado(client, db):

    item_id = make_item(
        categoria="Unidades de Almacenamiento",
        numero_serie="SN-SEGURO-001",
        tipo_unidad="HDD",
        interfaz="SATA",
        capacidad="1 TB",
        salud_smart="Saludable",
        estado="Recuperado",
    )
    response = client.post(
        f"/inventario/{item_id}/borrado",
        data={
            "entidad_origen_id": "",
            "tipo": "HDD",
            "capacidad": "1 TB",
            "interfaz": "SATA",
            "salud_smart": "Saludable",
            "numero_serie_verificado": "SN-SEGURO-001",
            "modalidad": "Borrado por software",
            "herramienta": "Blancco",
            "metodo": "Sobrescritura de 3 pasos",
            "fecha_hora": "2026-11-01T10:00",
            "estandar": "NIST SP 800-88",
        },
        files={"comprobante": ("comprobante.txt", b"contenido de prueba", "text/plain")},
        follow_redirects=False,
    )
    assert response.status_code == 303

    borrado = db.query(BorradoSeguro).filter(BorradoSeguro.item_id == item_id).one()
    assert borrado.numero_serie_verificado == "SN-SEGURO-001"
    assert borrado.estandar == "NIST SP 800-88"
    assert borrado.comprobante_path
    archivo = Path(borrado.comprobante_path)
    assert archivo.exists()
    archivo.unlink(missing_ok=True)

    html = client.get(f"/borrado/{borrado.id}/certificado").text
    assert "Constancia de borrado seguro" in html
    assert "SN-SEGURO-001" in html
    assert "NIST SP 800-88" in html
    assert "Electrogreem S.R.L." in html
    assert "Gestión integral de RAEE · Tucumán, Argentina" in html
    assert "Técnico / Operador responsable" in html
    assert "Gerencia — Electrogreem S.R.L." in html
    assert "Electrogreem S.R.L. · Ingeniería Electrónica RAEES" in html


def test_borrado_rechaza_modalidad_invalida(client):
    item_id = make_item(categoria="Unidades de Almacenamiento", numero_serie="SN-X")
    response = client.post(
        f"/inventario/{item_id}/borrado",
        data={"modalidad": "Inventada", "estandar": "Físico", "numero_serie_verificado": "SN-X"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "error=" in response.headers["location"]


def test_borrado_acepta_nuevos_estandares_y_selectores(client, db):
    item_id = make_item(
        categoria="Unidades de Almacenamiento",
        numero_serie="SN-NUEVO-001",
        tipo_unidad="SSD NVMe",
        interfaz="NVMe / PCIe",
        capacidad="512 GB",
        salud_smart="Saludable",
    )
    response = client.post(
        f"/inventario/{item_id}/borrado",
        data={
            "tipo": "SSD NVMe",
            "capacidad": "512 GB",
            "interfaz": "NVMe / PCIe",
            "salud_smart": "Saludable",
            "numero_serie_verificado": "SN-NUEVO-001",
            "modalidad": "Borrado por software",
            "herramienta": "nwipe / ShredOS",
            "metodo": "Purge — NVMe Sanitize",
            "fecha_hora": "2026-11-02T11:00",
            "estandar": "NIST SP 800-88 Rev. 2",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    borrado = db.query(BorradoSeguro).filter(BorradoSeguro.item_id == item_id).one()
    assert borrado.estandar == "NIST SP 800-88 Rev. 2"
    assert borrado.herramienta == "nwipe / ShredOS"
    assert borrado.metodo == "Purge — NVMe Sanitize"

    html = client.get(f"/borrado/{borrado.id}/certificado").text
    assert "NIST SP 800-88 Rev. 2" in html
    assert "nwipe / ShredOS" in html
    assert "Purge — NVMe Sanitize" in html


def test_borrado_acepta_otro_con_texto_libre_y_precarga(client, db):
    item_id = make_item(
        categoria="Unidades de Almacenamiento",
        numero_serie="SN-OTRO-001",
        tipo_unidad="SSD",
        interfaz="SATA",
        capacidad="256 GB",
    )
    response = client.post(
        f"/inventario/{item_id}/borrado",
        data={
            "tipo": "SSD",
            "capacidad": "256 GB",
            "interfaz": "SATA",
            "salud_smart": "Saludable",
            "numero_serie_verificado": "SN-OTRO-001",
            "modalidad": "Destrucción física",
            "herramienta": "Otro",
            "herramienta_otro": "Trituradora industrial ACME",
            "metodo": "Otro",
            "metodo_otro": "Trituración cruzada nivel E-5",
            "fecha_hora": "2026-11-03T09:00",
            "estandar": "Otro",
            "estandar_otro": "Política interna de seguridad 2026",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303

    borrado = db.query(BorradoSeguro).filter(BorradoSeguro.item_id == item_id).one()
    assert borrado.herramienta == "Trituradora industrial ACME"
    assert borrado.metodo == "Trituración cruzada nivel E-5"
    assert borrado.estandar == "Política interna de seguridad 2026"

    # Precarga: valores custom deben aparecer como Otro + texto libre
    form = client.get(f"/inventario/{item_id}/borrado").text
    assert "Trituradora industrial ACME" in form
    # Los valores custom se precargan en x-data (JSON); verificamos presencia parcial.
    assert "Trituraci" in form
    assert "seguridad 2026" in form
    assert 'name="estandar_otro"' in form
    assert 'name="herramienta_otro"' in form
    assert 'name="metodo_otro"' in form

    cert = client.get(f"/borrado/{borrado.id}/certificado").text
    assert "Trituradora industrial ACME" in cert
    assert "Trituración cruzada nivel E-5" in cert
    assert "Política interna de seguridad 2026" in cert

