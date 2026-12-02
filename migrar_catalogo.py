#!/usr/bin/env python3
"""Arma el CSV de migración a partir de una lista de precios ya formateada.

No importa al inventario. Deja un renglón por presentación.

`colapsar_stock` dice si esas presentaciones son un solo producto:
`si` cuando todas convierten a cantidades distintas de la misma dimensión
(barniz, esmalte, pegamento en mililitros). `no` cuando la referencia solo
junta la familia y cada clave sigue siendo su producto (cubeta, calibre,
pieza, metro contra kilo).
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

COLUMNAS = [
    "referencia",
    "clave",
    "nombre",
    "descripcion",
    "presentacion",
    "unidad_venta",
    "contenido_venta",
    "precio",
    "precio_minimo",
    "presentacion_compra",
    "unidad_contenido",
    "contenido_compra",
    "existencia_origen",
    "categoria",
    "colapsar_stock",
    "revisar_precio",
]

# Código de categoría en ferre-hn. El archivo fuente de limpieza se llama LIMP.csv.
CATEGORIAS = {
    "PINTU": "PINTU",
    "FERRE": "FERRE",
    "PLOME": "PLOME",
    "ELECT": "ELECT",
    "CERRA": "CERRA",
    "HERRA": "HERRA",
    "LIMP": "LIMPI",
    "LIMPI": "LIMPI",
    "TORNI": "TORNI",
    "BOMBA": "BOMBA",
    "ALAMB": "ALAMB",
    "AGUAP": "AGUAP",
}

# Un galón de este catálogo son 19 litros. El sistema guarda el stock en ml.
GALON_EN_LITROS = 19
MIN_RESTO = 8
MIN_RESTO_COLAPSO = 12
MIN_RECORTE = 15

RAIZ = re.compile(r"^([A-Z]{3,})(\d+)$")
TOKEN_NUMERO = re.compile(r"(#|N[ºª°])\s*(\d+)")
# La coma de «3 EN 1,30 ML» separa la frase del tamaño. El decimal va con punto: «82.8 ML».
MEDIDA_ML = re.compile(r"(\d+(?:\.\d+)?)\s*ML\b", re.IGNORECASE)
MEDIDA_LITROS = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:LITROS|LITRO|LTS|LT)\b", re.IGNORECASE
)
MEDIDA_KG = re.compile(r"(\d+(?:\.\d+)?)\s*KG\b", re.IGNORECASE)
MEDIDA_M = re.compile(r"(\d+(?:\.\d+)?)\s*(?:MT|MTS|M)\b", re.IGNORECASE)
MEDIDA_CM = re.compile(r"(\d+(?:\.\d+)?)\s*CM\b", re.IGNORECASE)
GALON = re.compile(r"GAL[OÓ]N|\(\s*GAL\s*\)", re.IGNORECASE)
PALABRA_CUBETA = re.compile(r"\(\s*CUBETA\s*\)|\bCUBETA\b|\(\s*CUB\s*\)", re.IGNORECASE)

# La unidad ML del almacén, en estos catálogos, es metro lineal.
# El mililitro del envase viene escrito en la descripción (250 ML) con unidad PZ o LT.
ETIQUETA_PIEZA = {
    "PZ": "PZ",
    "PR": "PR",
    "JG": "JG",
    "ST": "ST",
    "PQ": "PQ",
    "CJ": "CJ",
    "KT": "KT",
    "CA": "CA",
    "RO": "RO",
    "BR": "BR",
    "BO": "BO",
}

# Nombre que ve el punto de venta. La clave de almacén no existe en el sistema nuevo.
NOMBRE_UNIDAD = {
    "PZ": "Pieza",
    "PR": "Par",
    "JG": "Juego",
    "ST": "Set",
    "PQ": "Paquete",
    "CJ": "Caja",
    "KT": "Kit",
    "CA": "Caja",
    "RO": "Rollo",
    "BR": "Barra",
    "BO": "Bote",
}

# Cubeta al final: es el envase. «P/CUBETA» y «TAPA» nombran otra cosa.
ENVASE_CUBETA = re.compile(r"(?:\(\s*CUBETA\s*\)?|\bCUBETA)\s*$", re.IGNORECASE)
NO_ES_ENVASE_CUBETA = re.compile(r"P/\s*CUBETA|PARA\s+CUBETA|\bTAPA\b", re.IGNORECASE)
# El reporte a veces corta «(GALON)» y deja «(GAL».
GALON_CORTADO = re.compile(r"\(\s*GAL(?:ON)?\s*$", re.IGNORECASE)
FRASCO_ML = re.compile(r"Frasco (\d+(?:\.\d+)?) ML$")

NOMBRE_CUBETA = {
    "CUB-CUBASA": "CUBETA DE LAMINA CUBASA",
    "CUB-CUBASA-LN": "CUBETA DE LAMINA CUBASA LINEA NUEVA",
    "CUB-IDEAL": "CUBETA DE LAMINA IDEAL",
    "CUB-OMEGA": "CUBETA DE LAMINA OMEGA",
    "CUB-CUPLASA": "CUBETA DE PLASTICO CUPLASA",
    "CUB-ECONOMICA": "CUBETA DE PLASTICO ECONOMICA",
    "CUB-ONDULADO": "CUBETA DE PLASTICO ONDULADO",
    "CUB-PYMSA": "CUBETA DE PLASTICO PYMSA",
    "CUB-SILKA": "CUBETA DE PLASTICO SILKA",
    "CUB-UVAS": "CUBETA DE PLASTICO UVAS",
}

MARCA_PLASTICO = (
    ("CUPLASA", "CUB-CUPLASA"),
    ("ECONOMICA", "CUB-ECONOMICA"),
    ("ONDULADO", "CUB-ONDULADO"),
    ("PYMSA", "CUB-PYMSA"),
    ("SILKA", "CUB-SILKA"),
    ("UVAS", "CUB-UVAS"),
)


@dataclass
class Medida:
    dimension: str
    base: int
    unidad: str
    contenido: float
    etiqueta: str


@dataclass
class Registro:
    fila: dict[str, str]
    clave: str
    prefijo: str | None
    medida: Medida | None
    resto: str
    resto_numero: str
    numero: str | None
    simbolo: str
    cubeta: str | None
    unidad_cruda: str
    revisar: str


def categoria_visible(codigo: str) -> str:
    limpio = codigo.strip().upper()
    return CATEGORIAS.get(limpio, codigo.strip())


def numero_texto(texto: str) -> float:
    return float(texto.replace(",", "."))


def entero_si_se_puede(valor: float) -> int | float:
    if valor.is_integer():
        return int(valor)
    return valor


def formatear_cantidad(valor: float) -> str:
    if float(valor).is_integer():
        return str(int(valor))
    return f"{valor:.2f}".rstrip("0").rstrip(".")


def formatear_precio(valor: str) -> str:
    texto = (valor or "").strip()
    if not texto:
        return ""
    return f"{float(texto):.2f}"


def revisar_precio(fila: dict[str, str]) -> str:
    publico = (fila.get("Precio publico") or "").strip()
    minimo = (fila.get("Precio minimo") or "").strip()
    if not publico or not minimo:
        return "no"
    return "si" if float(minimo) > float(publico) else "no"


def limpiar_resto(texto: str) -> str:
    limpio = re.sub(r"[^A-Z0-9Ñ]+", " ", texto.upper())
    return re.sub(r"\s+", " ", limpio).strip()


def resto_de(descripcion: str) -> str:
    """Nombre sin la presentación de envase (galón, cubeta, mililitros)."""
    texto = descripcion.upper()
    texto = PALABRA_CUBETA.sub(" ", texto)
    texto = GALON.sub(" ", texto)
    texto = MEDIDA_ML.sub(" ", texto)
    # El material del envase no es otro producto: «90 ML PLASTICO».
    texto = re.sub(r"\bPLASTIC[OA]\b", " ", texto)
    return limpiar_resto(texto)


def resto_sin_numero(descripcion: str) -> str:
    return limpiar_resto(TOKEN_NUMERO.sub(" ", descripcion.upper()))


def medida_de(descripcion: str, unidad: str) -> Medida | None:
    """Contenido de la presentación. None si no hay una medida usable."""
    texto = descripcion.upper()
    unidad = unidad.strip().upper()

    # ML en la columna de almacén es metro lineal (tubo, malla, soga, cable).
    if unidad == "ML":
        return Medida("length", 100, "m", 1, "Metro")

    if GALON.search(texto):
        return Medida("volume", GALON_EN_LITROS * 1000, "l", GALON_EN_LITROS, "Galón")

    coincidencia = MEDIDA_ML.search(texto)
    if coincidencia:
        cantidad = numero_texto(coincidencia.group(1))
        visible = entero_si_se_puede(cantidad)
        return Medida(
            "volume", int(round(cantidad)), "ml", cantidad, f"Frasco {visible} ML"
        )

    if unidad == "LT":
        coincidencia = MEDIDA_LITROS.search(texto)
        cantidad = numero_texto(coincidencia.group(1)) if coincidencia else 1.0
        base = int(round(cantidad * 1000))
        etiqueta = "Litro" if cantidad == 1 else f"{entero_si_se_puede(cantidad)} L"
        return Medida("volume", base, "l", cantidad, etiqueta)

    if unidad == "KG":
        coincidencia = MEDIDA_KG.search(texto)
        cantidad = numero_texto(coincidencia.group(1)) if coincidencia else 1.0
        return Medida(
            "mass",
            int(round(cantidad * 1000)),
            "kg",
            cantidad,
            f"{entero_si_se_puede(cantidad)} KG",
        )

    if unidad == "CM":
        coincidencia = MEDIDA_CM.search(texto)
        cantidad = numero_texto(coincidencia.group(1)) if coincidencia else 1.0
        return Medida(
            "length",
            int(round(cantidad)),
            "cm",
            cantidad,
            f"{entero_si_se_puede(cantidad)} CM",
        )

    if unidad in {"M", "MT"}:
        coincidencia = MEDIDA_M.search(texto)
        cantidad = numero_texto(coincidencia.group(1)) if coincidencia else 1.0
        return Medida(
            "length",
            int(round(cantidad * 100)),
            "m",
            cantidad,
            f"{entero_si_se_puede(cantidad)} M",
        )

    return None


def marca_cubeta(clave: str, descripcion: str) -> str | None:
    """Familia de cubeta vendida por número. None si es tapa, cubrebocas o usado."""
    texto = descripcion.upper()
    if "CUBREBOCAS" in texto or texto.startswith("TAPA"):
        return None
    if "USAD" in texto:
        return None
    if "CUBETA" not in texto or TOKEN_NUMERO.search(texto) is None:
        return None
    if "LINEA NUEVA" in texto or re.search(r"\bLN\b", texto):
        return "CUB-CUBASA-LN"
    if "CUBASA" in texto or clave.startswith("CUBLAC"):
        return "CUB-CUBASA"
    if "IDEAL" in texto or clave.startswith("CUBLAI"):
        return "CUB-IDEAL"
    if "OMEGA" in texto or clave.startswith("CUBLAO"):
        return "CUB-OMEGA"
    for palabra, referencia in MARCA_PLASTICO:
        if palabra in texto:
            return referencia
    return None


def preparar(fila: dict[str, str]) -> Registro:
    clave = fila["Producto"].strip().upper()
    descripcion = fila.get("Descripcion") or ""
    unidad = (fila.get("Un Ctrl. alm.") or "").strip().upper()
    coincidencia = RAIZ.match(clave)
    token = TOKEN_NUMERO.search(descripcion.upper())
    return Registro(
        fila=fila,
        clave=clave,
        prefijo=coincidencia.group(1) if coincidencia else None,
        medida=medida_de(descripcion, unidad),
        resto=resto_de(descripcion),
        resto_numero=resto_sin_numero(descripcion),
        numero=token.group(2) if token else None,
        simbolo=token.group(1) if token else "#",
        cubeta=marca_cubeta(clave, descripcion),
        unidad_cruda=unidad,
        revisar=revisar_precio(fila),
    )


def nombre_comun(descripciones: list[str]) -> str:
    partes = [
        descripcion.split() for descripcion in descripciones if descripcion.strip()
    ]
    if not partes:
        return ""
    comun: list[str] = []
    for columna in zip(*partes):
        if len(set(columna)) == 1:
            comun.append(columna[0])
        else:
            break
    nombre = " ".join(comun).strip(" -(")
    if len(nombre) >= MIN_RESTO:
        return nombre
    return max(descripciones, key=len).strip()


def _se_puede_agrupar(medidas: list[Medida | None]) -> bool:
    if len(medidas) < 2 or any(medida is None for medida in medidas):
        return False
    confirmadas = [medida for medida in medidas if medida is not None]
    dimensiones = {medida.dimension for medida in confirmadas}
    bases = [medida.base for medida in confirmadas]
    if len(dimensiones) != 1 or "count" in dimensiones:
        return False
    return len(bases) == len(set(bases)) and all(base > 0 for base in bases)


def se_recortan(corto_o_a: str, otro: str) -> bool:
    """True si uno es el otro cortado a mitad de la última palabra."""
    if len(corto_o_a) < MIN_RECORTE or len(otro) < MIN_RECORTE:
        return False
    corto, largo = (
        (corto_o_a, otro) if len(corto_o_a) <= len(otro) else (otro, corto_o_a)
    )
    if not largo.startswith(corto):
        return False
    if len(largo) == len(corto):
        return True
    return largo[len(corto)] != " "


def referencias_de(prefijo: str, restos: list[str]) -> list[str]:
    if len(restos) == 1:
        return [prefijo]
    palabras = [resto.split() for resto in restos]
    comunes: set[str] | None = None
    for lista in palabras:
        comunes = set(lista) if comunes is None else comunes & set(lista)
    tokens: list[str] = []
    for lista in palabras:
        propios = [
            palabra for palabra in lista if comunes is None or palabra not in comunes
        ]
        tokens.append(propios[0] if propios else prefijo)
    vistos: dict[str, int] = {}
    salida: list[str] = []
    for token in tokens:
        clave = re.sub(r"[^A-Z0-9]+", "", token.upper()) or "FAM"
        n = vistos.get(clave, 0) + 1
        vistos[clave] = n
        salida.append(f"{prefijo}-{clave}" if n == 1 else f"{prefijo}-{clave}-{n}")
    # Si dos grupos recibieron el mismo token, el segundo ya trae -2.
    # El primero también choca si el token se repite: se corrige abajo.
    conteo: dict[str, int] = {}
    for referencia in salida:
        conteo[referencia] = conteo.get(referencia, 0) + 1
    if all(valor == 1 for valor in conteo.values()):
        return salida
    usados: dict[str, int] = {}
    unicos: list[str] = []
    for referencia in salida:
        n = usados.get(referencia, 0) + 1
        usados[referencia] = n
        unicos.append(referencia if n == 1 else f"{referencia}-{n}")
    return unicos


def presentacion_de(reg: Registro) -> str:
    """Nombre de la unidad de venta. No es la unidad con la que se cuenta el stock."""
    descripcion = reg.fila.get("Descripcion") or ""
    if reg.medida is not None:
        return reg.medida.etiqueta
    if GALON_CORTADO.search(descripcion):
        return "Galón"
    if ENVASE_CUBETA.search(descripcion) and not NO_ES_ENVASE_CUBETA.search(descripcion):
        return "Cubeta"
    return NOMBRE_UNIDAD.get(reg.unidad_cruda, "Pieza")


def limpiar_nombre(nombre: str, presentacion: str) -> str:
    """Quita del nombre el envase que la presentación ya dice."""
    texto = nombre.strip()
    if presentacion == "Galón":
        texto = re.sub(r"\s*\(\s*GAL(?:ON)?\s*\)?", "", texto, flags=re.IGNORECASE)
    elif presentacion == "Cubeta":
        texto = re.sub(r"\s*\(?\s*CUBETA\s*\)?\s*$", "", texto, flags=re.IGNORECASE)
        texto = re.sub(r"([A-ZÑ0-9])\(", r"\1 (", texto)
    else:
        frasco = FRASCO_ML.fullmatch(presentacion)
        if frasco:
            cantidad = re.escape(frasco.group(1))
            texto = re.sub(
                rf"(?:,\s*{cantidad}\s*ML\b|(?<![\d.]){cantidad}\s*ML\b)",
                " ",
                texto,
                flags=re.IGNORECASE,
            )
    return re.sub(r"\s+", " ", texto).strip(" -,")


def nombre_visible(nombre: str, descripcion: str, presentacion: str, colapsar: str) -> str:
    """Deja el número de calibre o cubeta en el nombre cuando cada talla es su producto."""
    texto = limpiar_nombre(nombre, presentacion)
    if colapsar != "no":
        return texto
    coincidencia = re.fullmatch(r"(#|N[ºª°])\s*(\d+)", descripcion.strip())
    if not coincidencia:
        return texto
    simbolo, numero = coincidencia.group(1), coincidencia.group(2)
    if re.search(rf"{re.escape(simbolo)}\s*{numero}\b", texto):
        return texto
    if re.search(rf"{re.escape(simbolo)}\s*$", texto):
        return re.sub(rf"{re.escape(simbolo)}\s*$", f"{simbolo} {numero}", texto).strip()
    return f"{texto} {simbolo} {numero}".strip()


def salida_de(
    reg: Registro,
    referencia: str,
    nombre: str,
    descripcion: str,
    unidad: str,
    contenido: float,
    compra: str,
    compra_unidad: str,
    compra_contenido: float,
    colapsar: str,
) -> dict[str, str]:
    presentacion = presentacion_de(reg)
    return {
        "referencia": referencia,
        "clave": reg.clave,
        "nombre": nombre_visible(nombre, descripcion, presentacion, colapsar),
        "descripcion": descripcion,
        "presentacion": presentacion,
        "unidad_venta": unidad,
        "contenido_venta": formatear_cantidad(contenido),
        "precio": formatear_precio(reg.fila.get("Precio publico", "")),
        "precio_minimo": formatear_precio(reg.fila.get("Precio minimo", "")),
        "presentacion_compra": compra,
        "unidad_contenido": compra_unidad,
        "contenido_compra": formatear_cantidad(compra_contenido),
        "existencia_origen": (reg.fila.get("Existencias") or "").strip(),
        "categoria": categoria_visible(reg.fila.get("categoria", "")),
        "colapsar_stock": colapsar,
        "revisar_precio": reg.revisar,
    }


def venta_de(reg: Registro) -> tuple[str, str, float]:
    if reg.medida is not None:
        return reg.medida.etiqueta, reg.medida.unidad, reg.medida.contenido
    etiqueta = ETIQUETA_PIEZA.get(reg.unidad_cruda, "Pieza")
    return etiqueta, "piece", 1.0


def fila_suelta(reg: Registro) -> dict[str, str]:
    etiqueta, unidad, contenido = venta_de(reg)
    return salida_de(
        reg,
        reg.clave,
        reg.fila.get("Descripcion", "").strip(),
        reg.fila.get("Descripcion", "").strip(),
        unidad,
        contenido,
        etiqueta,
        unidad,
        contenido,
        "no",
    )


def etiqueta_visible(reg: Registro) -> str:
    if reg.medida is not None:
        return reg.medida.etiqueta
    if PALABRA_CUBETA.search(reg.fila.get("Descripcion") or ""):
        return "Cubeta"
    return ETIQUETA_PIEZA.get(reg.unidad_cruda, "Pieza")


def leer_filas(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    if not filas:
        raise ValueError(f"No hay productos en {ruta}")
    faltantes = {
        "Producto",
        "Descripcion",
        "Un Ctrl. alm.",
        "Precio publico",
        "Precio minimo",
    } - set(filas[0])
    if faltantes:
        raise ValueError(f"Faltan columnas en {ruta}: {', '.join(sorted(faltantes))}")
    return filas


def _plan_cubetas(
    registros: list[Registro], asignado: list[bool]
) -> list[tuple[int, list[dict[str, str]]]]:
    por_marca: dict[str, list[int]] = {}
    for indice, reg in enumerate(registros):
        if reg.cubeta:
            por_marca.setdefault(reg.cubeta, []).append(indice)
    planes: list[tuple[int, list[dict[str, str]]]] = []
    for referencia, indices in por_marca.items():
        if len(indices) < 2:
            continue
        miembros = [registros[indice] for indice in indices]
        mayor = max(miembros, key=lambda reg: int(reg.numero or 0))
        compra = f"{mayor.simbolo} {mayor.numero}"
        nombre = NOMBRE_CUBETA.get(referencia, referencia)
        filas = [
            salida_de(
                reg,
                referencia,
                nombre,
                f"{reg.simbolo} {reg.numero}",
                "piece",
                1,
                compra,
                "piece",
                1,
                "no",
            )
            for reg in sorted(miembros, key=lambda reg: int(reg.numero or 0))
        ]
        planes.append((indices[0], filas))
        for indice in indices:
            asignado[indice] = True
    return planes


def _plan_numeros(
    registros: list[Registro], asignado: list[bool]
) -> list[tuple[int, list[dict[str, str]]]]:
    acumulado: dict[tuple[str, str, str], list[int]] = {}
    for indice, reg in enumerate(registros):
        if asignado[indice] or reg.prefijo is None or reg.numero is None:
            continue
        if reg.medida is not None and reg.medida.dimension == "volume":
            continue
        if len(reg.resto_numero) < MIN_RESTO:
            continue
        acumulado.setdefault(
            (reg.prefijo, reg.resto_numero, reg.unidad_cruda), []
        ).append(indice)
    por_prefijo: dict[str, list[tuple[str, list[int]]]] = {}
    for (prefijo, resto, _unidad), indices in acumulado.items():
        if len(indices) < 2:
            continue
        por_prefijo.setdefault(prefijo, []).append((resto, indices))
    planes: list[tuple[int, list[dict[str, str]]]] = []
    for prefijo, grupos in por_prefijo.items():
        refs = referencias_de(prefijo, [resto for resto, _indices in grupos])
        for referencia, (resto, indices) in zip(refs, grupos):
            del resto
            miembros = [registros[indice] for indice in indices]
            nombre = nombre_comun([reg.fila.get("Descripcion", "") for reg in miembros])
            filas = []
            for reg in sorted(miembros, key=lambda item: int(item.numero or 0)):
                etiqueta, unidad, contenido = venta_de(reg)
                desc = f"{reg.simbolo} {reg.numero}"
                filas.append(
                    salida_de(
                        reg,
                        referencia,
                        nombre,
                        desc,
                        unidad,
                        contenido,
                        etiqueta,
                        unidad,
                        contenido,
                        "no",
                    )
                )
            planes.append((indices[0], filas))
            for indice in indices:
                asignado[indice] = True
    return planes


def _componentes(
    indices_por_resto: dict[str, list[int]], registros: list[Registro]
) -> list[list[int]]:
    restos = list(indices_por_resto)
    padre = {resto: resto for resto in restos}

    def encontrar(resto: str) -> str:
        while padre[resto] != resto:
            padre[resto] = padre[padre[resto]]
            resto = padre[resto]
        return resto

    def unir(uno: str, otro: str) -> None:
        padre[encontrar(uno)] = encontrar(otro)

    cambio = True
    while cambio:
        cambio = False
        raices = []
        vistos = set()
        for resto in restos:
            raiz = encontrar(resto)
            if raiz not in vistos:
                vistos.add(raiz)
                raices.append(raiz)
        for pos, raiz in enumerate(raices):
            for otra in raices[pos + 1 :]:
                relacionados = False
                for resto in restos:
                    if encontrar(resto) != raiz:
                        continue
                    for candidato in restos:
                        if encontrar(candidato) != otra:
                            continue
                        if se_recortan(resto, candidato):
                            relacionados = True
                            break
                    if relacionados:
                        break
                if not relacionados:
                    continue
                unidos = []
                for resto, indices in indices_por_resto.items():
                    if encontrar(resto) in {raiz, otra}:
                        unidos.extend(indices)
                medidas = [registros[indice].medida for indice in unidos]
                if _se_puede_agrupar(medidas) and all(
                    medida is not None and medida.dimension == "volume"
                    for medida in medidas
                ):
                    unir(raiz, otra)
                    cambio = True
                    break
            if cambio:
                break

    componentes: dict[str, list[int]] = {}
    for resto, indices in indices_por_resto.items():
        componentes.setdefault(encontrar(resto), []).extend(indices)
    return list(componentes.values())


def _plan_restos(
    registros: list[Registro], asignado: list[bool]
) -> list[tuple[int, list[dict[str, str]]]]:
    por_prefijo: dict[str, list[int]] = {}
    for indice, reg in enumerate(registros):
        if not asignado[indice] and reg.prefijo is not None:
            por_prefijo.setdefault(reg.prefijo, []).append(indice)
    planes: list[tuple[int, list[dict[str, str]]]] = []
    for prefijo, indices in por_prefijo.items():
        por_resto: dict[str, list[int]] = {}
        for indice in indices:
            resto = registros[indice].resto
            if len(resto) < MIN_RESTO:
                continue
            por_resto.setdefault(resto, []).append(indice)
        # También entran los restos de una sola fila: un nombre cortado
        # («TROP», «TROPI», «TROPILUX») se junta aquí si de verdad es recorte.
        utiles = dict(por_resto)
        if not utiles:
            continue
        componentes = _componentes(utiles, registros)
        grupos: list[tuple[str, list[int]]] = []
        for componente in componentes:
            if len(componente) < 2:
                continue
            resto = registros[componente[0]].resto
            grupos.append((resto, componente))
        refs = referencias_de(prefijo, [resto for resto, _componente in grupos])
        for referencia, (_resto, componente) in zip(refs, grupos):
            miembros = [registros[indice] for indice in componente]
            medidas = [reg.medida for reg in miembros]
            restos = [reg.resto for reg in miembros]
            colapsa = (
                _se_puede_agrupar(medidas)
                and min(len(resto) for resto in restos) >= MIN_RESTO_COLAPSO
            )
            if colapsa:
                compra = max(
                    (medida for medida in medidas if medida is not None),
                    key=lambda medida: medida.base,
                )
                ordenados = sorted(
                    miembros,
                    key=lambda reg: 0 if reg.medida is None else reg.medida.base,
                )
                nombre = nombre_comun(
                    [reg.fila.get("Descripcion", "") for reg in ordenados]
                )
                filas = []
                for reg in ordenados:
                    if reg.medida is None:
                        continue
                    filas.append(
                        salida_de(
                            reg,
                            referencia,
                            nombre,
                            reg.medida.etiqueta,
                            reg.medida.unidad,
                            reg.medida.contenido,
                            compra.etiqueta,
                            compra.unidad,
                            compra.contenido,
                            "si",
                        )
                    )
            else:
                nombre = nombre_comun(
                    [reg.fila.get("Descripcion", "") for reg in miembros]
                )
                etiquetas = [etiqueta_visible(reg) for reg in miembros]
                textos = [reg.fila.get("Descripcion", "").strip() for reg in miembros]
                usar_texto = len(set(etiquetas)) == 1 and len(set(textos)) > 1
                filas = []
                for reg, etiqueta, texto in zip(miembros, etiquetas, textos):
                    _compra, unidad, contenido = venta_de(reg)
                    desc = texto if usar_texto else etiqueta
                    filas.append(
                        salida_de(
                            reg,
                            referencia,
                            nombre,
                            desc,
                            unidad,
                            contenido,
                            desc,
                            unidad,
                            contenido,
                            "no",
                        )
                    )
            planes.append((min(componente), filas))
            for indice in componente:
                asignado[indice] = True
    return planes


def migrar(filas: list[dict[str, str]]) -> list[dict[str, str]]:
    registros = [preparar(fila) for fila in filas]
    asignado = [False] * len(registros)
    planes: list[tuple[int, list[dict[str, str]]]] = []
    planes.extend(_plan_cubetas(registros, asignado))
    planes.extend(_plan_numeros(registros, asignado))
    planes.extend(_plan_restos(registros, asignado))
    for indice, reg in enumerate(registros):
        if not asignado[indice]:
            planes.append((indice, [fila_suelta(reg)]))
    planes.sort(key=lambda plan: plan[0])
    salida: list[dict[str, str]] = []
    for _indice, filas_plan in planes:
        salida.extend(filas_plan)
    return salida


def escribir(filas: list[dict[str, str]], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def migrar_archivo(origen: Path, destino: Path) -> Path:
    filas = migrar(leer_filas(origen))
    ruta = destino / f"{origen.stem}.csv"
    if ruta.resolve() == origen.resolve():
        raise ValueError(
            "La salida coincidiría con el archivo de entrada. Usa otra carpeta con -o."
        )
    escribir(filas, ruta)
    return ruta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepara el CSV de migración con referencia y presentaciones."
    )
    parser.add_argument(
        "origen",
        nargs="?",
        type=Path,
        default=Path("formateado/FERRE-formateado.csv"),
        help="CSV ya formateado por formatear_lista.py",
    )
    parser.add_argument(
        "-o",
        "--salida",
        type=Path,
        default=Path("migracion"),
        help="Carpeta del CSV de migración",
    )
    args = parser.parse_args(argv)
    if not args.origen.is_file():
        print(f"No existe el archivo {args.origen}", file=sys.stderr)
        return 1
    ruta = migrar_archivo(args.origen, args.salida)
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    referencias = {fila["referencia"] for fila in filas}
    colapsan = {fila["referencia"] for fila in filas if fila["colapsar_stock"] == "si"}
    print(f"{len(filas)} presentaciones en {len(referencias)} productos")
    print(f"{len(colapsan)} productos con stock junto")
    print(ruta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
