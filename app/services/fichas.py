from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.constants import CATEGORIAS_LEGADO, FICHAS_DINAMICAS
from app.models import Item, ItemEspecificacion


def normalizar_categoria(valor: str | None) -> str:
    """Convierte nombres históricos de categoría a su nombre actual."""
    categoria = (valor or "").strip()
    return CATEGORIAS_LEGADO.get(categoria, categoria)


def categorias_equivalentes(categoria: str | None) -> list[str]:
    """Incluye el nombre actual y todos los alias históricos que le corresponden."""
    actual = normalizar_categoria(categoria)
    if not actual:
        return []
    equivalentes = {actual}
    for legado, nuevo in CATEGORIAS_LEGADO.items():
        if nuevo == actual or legado == actual:
            equivalentes.add(legado)
            equivalentes.add(nuevo)
    return sorted(equivalentes)


def ficha_de(categoria: str | None) -> list[dict]:
    """Definición de la ficha dinámica de una categoría (vacía si no tiene)."""
    return FICHAS_DINAMICAS.get(normalizar_categoria(categoria), [])


def tiene_ficha(categoria: str | None) -> bool:
    return bool(ficha_de(categoria))


def indice_ficha(categoria: str | None) -> int | None:
    actual = normalizar_categoria(categoria)
    for indice, nombre in enumerate(FICHAS_DINAMICAS):
        if nombre == actual:
            return indice
    return None


def campo_es_select(campo: Mapping[str, Any]) -> bool:
    return bool(campo.get("opciones"))


def separar_valor(campo: Mapping[str, Any], valor: str | None) -> tuple[str, str]:
    """Separa un valor guardado en (opción de lista, texto personalizado).

    Si el valor no pertenece a las opciones se asume que fue escrito con "Otro".
    """
    guardado = (valor or "").strip()
    if not campo_es_select(campo):
        return "", guardado
    opciones = campo.get("opciones") or []
    if not guardado:
        return "", ""
    if guardado in opciones:
        return guardado, ""
    return "Otro", guardado


def _campos_con_valores(categoria: str | None, valores: Mapping[str, str]) -> list[dict]:
    campos: list[dict] = []
    for campo in ficha_de(categoria):
        valor = valores.get(campo["clave"], "")
        if campo_es_select(campo):
            seleccion, otro = separar_valor(campo, valor)
        else:
            seleccion, otro = valor, ""
        campos.append(
            {
                "clave": campo["clave"],
                "opciones": list(campo.get("opciones") or []),
                "tipo": campo.get("tipo", "text"),
                "placeholder": campo.get("placeholder", ""),
                "permite_otro": bool(campo.get("permite_otro", False)),
                "seleccion": seleccion,
                "otro": otro,
            }
        )
    return campos


def fichas_para_edicion(item: Item) -> list[dict]:
    """Todas las fichas definidas, precargando solo la categoría actual.

    La plantilla de edición las muestra/oculta según la categoría elegida,
    de modo que al cambiar de categoría aparezcan los campos correspondientes.
    """
    categoria_actual = normalizar_categoria(item.categoria)
    fichas: list[dict] = []
    for indice, nombre in enumerate(FICHAS_DINAMICAS):
        valores: dict[str, str] = {}
        if nombre == categoria_actual:
            for esp in item.especificaciones:
                valores.setdefault(esp.clave, esp.valor)
        fichas.append(
            {
                "indice": indice,
                "categoria": nombre,
                "activa": nombre == categoria_actual,
                "campos": _campos_con_valores(nombre, valores),
            }
        )
    return fichas


def valores_ficha(item: Item) -> list[dict]:
    """Etiquetas y valores de la ficha para mostrar en el detalle."""
    valores: dict[str, str] = {}
    for esp in item.especificaciones:
        valores.setdefault(esp.clave, esp.valor)
    return [
        {"clave": campo["clave"], "valor": valores.get(campo["clave"], "")}
        for campo in ficha_de(item.categoria)
    ]


def claves_ficha(categoria: str | None) -> set[str]:
    return {campo["clave"] for campo in ficha_de(categoria)}


def _texto(form: Mapping[str, Any], nombre: str) -> str:
    return str(form.get(nombre) or "").strip()


def _leer_campo(
    form: Mapping[str, Any],
    campo: Mapping[str, Any],
    nombre: str,
    nombre_otro: str,
) -> str:
    if campo_es_select(campo):
        seleccion = _texto(form, nombre)
        if seleccion == "Otro":
            return _texto(form, nombre_otro)
        return seleccion
    return _texto(form, nombre)


def normalizar_valores_ficha(categoria: str | None, valores: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Aplica reglas de consistencia propias de una ficha."""
    actual = normalizar_categoria(categoria)
    if actual == "Memorias RAM":
        por_clave = {clave: valor for clave, valor in valores}
        if por_clave.get("Formato del módulo") == "Soldada":
            valores = [(clave, "No" if clave == "Extraíble" else valor) for clave, valor in valores]
            if "Extraíble" not in por_clave:
                valores.append(("Extraíble", "No"))
    return valores


def especificaciones_desde_ficha(
    form: Mapping[str, Any], categoria: str | None, indice: int | None = None
) -> list[tuple[str, str]]:
    """Lee los campos de una ficha desde el formulario.

    Con ``indice`` lee los nombres de carga rápida (``item_ficha_{i}_{j}``).
    Sin ``indice`` lee los nombres de edición (``ficha_{ficha}_{j}``).
    """
    filas: list[tuple[str, str]] = []
    if indice is None:
        base = indice_ficha(categoria)
        if base is None:
            return filas
        prefijo = f"ficha_{base}_"
        prefijo_otro = f"ficha_otro_{base}_"
    else:
        prefijo = f"item_ficha_{indice}_"
        prefijo_otro = f"item_ficha_otro_{indice}_"

    for j, campo in enumerate(ficha_de(categoria)):
        valor = _leer_campo(form, campo, f"{prefijo}{j}", f"{prefijo_otro}{j}")
        if valor:
            filas.append((campo["clave"], valor))
    return normalizar_valores_ficha(categoria, filas)


def atributos_desde_formulario(
    form: Mapping[str, Any], categoria: str | None, indice: int
) -> list[tuple[str, str]]:
    """Devuelve la ficha dinámica o los atributos libres según la categoría."""
    if tiene_ficha(categoria):
        return especificaciones_desde_ficha(form, categoria, indice)

    try:
        n_attrs = int(_texto(form, f"item_attr_count_{indice}") or 0)
    except ValueError:
        n_attrs = 0

    atributos: list[tuple[str, str]] = []
    for j in range(n_attrs):
        clave = _texto(form, f"item_attr_clave_{indice}_{j}")
        if clave:
            atributos.append((clave, _texto(form, f"item_attr_valor_{indice}_{j}")))
    return atributos


def sincronizar_especificaciones(
    db: Session,
    item: Item,
    categoria: str | None,
    valores: list[tuple[str, str]],
    categoria_anterior: str | None = None,
) -> None:
    """Actualiza solo las claves de la ficha de la categoría.

    - Crea o actualiza las claves de la ficha nueva.
    - Elimina las claves que pertenecían a la ficha anterior y ya no aplican.
    - No toca especificaciones libres cargadas manualmente.
    """
    claves_nuevas = claves_ficha(categoria)
    claves_anteriores = claves_ficha(categoria_anterior)

    if categoria_anterior and normalizar_categoria(categoria_anterior) != normalizar_categoria(categoria):
        obsoletas = claves_anteriores - claves_nuevas
        for esp in list(item.especificaciones):
            if esp.clave in obsoletas:
                db.delete(esp)
        db.flush()

    if not claves_nuevas:
        return

    nuevos = {clave: valor for clave, valor in valores if clave in claves_nuevas and valor}
    existentes: dict[str, list[ItemEspecificacion]] = {}
    for esp in list(item.especificaciones):
        if esp.clave in claves_nuevas:
            existentes.setdefault(esp.clave, []).append(esp)

    for clave in claves_nuevas:
        filas = existentes.get(clave, [])
        valor = nuevos.get(clave, "")
        if not valor:
            for esp in filas:
                db.delete(esp)
            continue
        if filas:
            filas[0].valor = valor
            for extra in filas[1:]:
                db.delete(extra)
        else:
            db.add(ItemEspecificacion(item_id=item.id, clave=clave, valor=valor))
