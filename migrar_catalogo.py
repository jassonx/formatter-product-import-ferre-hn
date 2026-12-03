#!/usr/bin/env python3
"""Arma el CSV de migración a partir de una lista de precios ya formateada.

No importa al inventario. Deja un renglón por presentación.

`colapsar_stock` dice si esas presentaciones son un solo producto:
`si` cuando todas convierten a cantidades distintas de la misma dimensión
(barniz, esmalte, pegamento en mililitros; cubeta, galón y litro; kilo y saco;
tubo en barra y en metro). `no` cuando la referencia solo junta la familia y
cada clave sigue siendo su producto (cubeta por número, calibre, pieza,
metro contra kilo).

La familia se arma con el nombre del producto sin la presentación, no con las
letras de la clave: el proveedor mete una letra de presentación en la clave
(`TUBGA013` metro, `TUBGAB013` barra) y el prefijo ya no es el mismo.
"""

from __future__ import annotations

import argparse
import csv
import os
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

# Reglas del negocio. El sistema guarda el stock en ml, cm y g.
GALON_EN_LITROS = 4  # galón de producto (pintura, impermeabilizante, pegamento)
CUBETA_EN_LITROS = 19  # cubeta de producto
BARRA_EN_METROS = 6  # barra de tubo cuando el texto no trae el largo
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
MEDIDA_GR = re.compile(r"(\d+(?:\.\d+)?)\s*(?:GRS|GR)\b", re.IGNORECASE)
MEDIDA_M = re.compile(r"(\d+(?:\.\d+)?)\s*(?:MT|MTS|M)\b", re.IGNORECASE)
MEDIDA_CM = re.compile(r"(\d+(?:\.\d+)?)\s*CM\b", re.IGNORECASE)
LARGO_MT = re.compile(r"(\d+(?:\.\d+)?)\s*MTS?\b", re.IGNORECASE)

# --- Envase: el reporte corta el texto a ancho fijo y deja (CUBET, (CUB, (CU, (GA ...
GALON = re.compile(r"GAL[OÓ]N|\(\s*GAL\s*\)|\(\s*GA(?:L)?\s*$", re.IGNORECASE)
GALON_QUITAR = re.compile(
    r"\(\s*GAL(?:[OÓ]N)?(?![A-ZÑ])\s*\)?|GAL[OÓ]N|\(\s*GA\s*$", re.IGNORECASE
)
# Cubeta al final: es el envase. «(CUBETA», «(CUBET», «(CUBE», «(CUB)», «(CUB», «(CU».
ENVASE_CUBETA = re.compile(
    r"(?:\(\s*CUB(?:E(?:T(?:A)?)?)?\s*\)?|\(\s*CU|\bCUBETA)\s*$", re.IGNORECASE
)
# «P/CUBETA» y «TAPA» nombran otra cosa.
NO_ES_ENVASE_CUBETA = re.compile(r"P/\s*CUBETA|PARA\s+CUBETA|\bTAPA\b", re.IGNORECASE)
# Cubeta en cualquier parte del texto (solo para comparar nombres).
PALABRA_CUBETA = re.compile(r"\(\s*CUBETA\s*\)|\bCUBETA\b|\(\s*CUB\s*\)", re.IGNORECASE)
FRASCO_ML = re.compile(r"Frasco (\d+(?:\.\d+)?) ML$")
ETIQUETA_MASA = re.compile(r"(\d+(?:\.\d+)?) (GR|KG)$")
ETIQUETA_ROLLO = re.compile(r"Rollo (\d+(?:\.\d+)?) M$")

# --- Gramos y kilos escritos en el texto: solo en productos que se consumen.
# Un «45 GR» de un codo son grados y «PESA 1 KG» es la medida de la pesa.
CONSUMIBLE = re.compile(
    r"\b(ADHESIVO|SILICON|SILICONA|PASTA|COSMETICO|RESANA\w*|CEMENTO|GRASA|YESO|"
    r"PEGAMENTO|SELLADOR|MASTIQUE|PEGAZULEJO|PEGAJUNTA|ESTUCO|MORTERO|LUBRICANTE|"
    r"CLAVO|IMPERMEAB\w*|PINTURA|ACEITE|BARNIZ|ESMALTE|THINNER|AGUARRAS|SOLDADURA)\b",
    re.IGNORECASE,
)

# --- Tubo en barra y rollo con largo escrito.
ES_TUBO = re.compile(r"\s*TUBO")
BARRA_TEXTO = re.compile(r"\(\s*BARRA\s*\)?|\bBARRA\b", re.IGNORECASE)
ROLLO_PAREN = re.compile(r"\(\s*ROLLO[^)]*\)?", re.IGNORECASE)
LARGO_PAREN = re.compile(r"\(\s*\d+(?:\.\d+)?\s*MTS?\.?\s*\)?", re.IGNORECASE)
LARGO_FINAL = re.compile(r"\d+(?:\.\d+)?\s*MTS?\.?\s*$", re.IGNORECASE)
PRODUCTO_ROLLO_LARGO = re.compile(
    r"\b(CORDEL|POLIDUCTO|POLIFLEX|TUPSSA|MULTIMALLA)\b", re.IGNORECASE
)
PRODUCTO_ROLLO_FINAL = re.compile(r"\b(CORDEL|POLIDUCTO)\b", re.IGNORECASE)
ROLLO_LARGO = re.compile(
    r"ROLLO\s*(?:DE\s*)?(\d+(?:\.\d+)?)\s*M(?:TS?)?\b", re.IGNORECASE
)
LARGO_ABIERTO = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*MTS?\b", re.IGNORECASE)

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
    "BR": "PZ",
    "BO": "BO",
}

# Nombre que ve el punto de venta. La clave de almacén no existe en el sistema nuevo.
# BR solo es Barra cuando el producto es tubo (ver medida_de). Una batería con
# unidad BR se vende por pieza.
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
    "BR": "Pieza",
    "BO": "Bote",
}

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
    if float(valor).is_integer():
        return int(valor)
    return valor


def formatear_cantidad(valor: float) -> str:
    if float(valor).is_integer():
        return str(int(valor))
    # Tres decimales: 3.785 L del galón de WD-40 no se puede redondear a 3.79.
    return f"{valor:.3f}".rstrip("0").rstrip(".")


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


# ---------------------------------------------------------------------------
# Envase y presentación escritos en la descripción
# ---------------------------------------------------------------------------


def es_cubeta_producto(texto: str) -> bool:
    """Cubeta como envase de un producto (pintura, impermeabilizante)."""
    return bool(ENVASE_CUBETA.search(texto)) and not NO_ES_ENVASE_CUBETA.search(texto)


def es_tubo(texto: str) -> bool:
    return bool(ES_TUBO.match(texto.upper()))


def es_consumible(texto: str) -> bool:
    return bool(CONSUMIBLE.search(texto))


def quitar_envase(texto: str) -> str:
    """Quita galón y cubeta, completos o cortados por el ancho del reporte."""
    salida = GALON_QUITAR.sub(" ", texto)
    if not NO_ES_ENVASE_CUBETA.search(salida):
        salida = ENVASE_CUBETA.sub(" ", salida)
    return salida


def resto_de(descripcion: str) -> str:
    """Nombre sin la presentación (envase, mililitros, gramos, barra, rollo).

    Dos filas con el mismo resto son el mismo producto en otra presentación.
    """
    texto = descripcion.upper()
    texto = quitar_envase(texto)
    texto = PALABRA_CUBETA.sub(" ", texto)
    texto = GALON.sub(" ", texto)
    texto = MEDIDA_ML.sub(" ", texto)
    # El material del envase no es otro producto: «90 ML PLASTICO».
    texto = re.sub(r"\bPLASTIC[OA]\b", " ", texto)
    if es_consumible(texto):
        texto = MEDIDA_KG.sub(" ", texto)
        texto = MEDIDA_GR.sub(" ", texto)
    if es_tubo(texto):
        texto = BARRA_TEXTO.sub(" ", texto)
        texto = LARGO_PAREN.sub(" ", texto)
    texto = ROLLO_PAREN.sub(" ", texto)
    if PRODUCTO_ROLLO_LARGO.search(texto):
        texto = LARGO_PAREN.sub(" ", texto)
        if PRODUCTO_ROLLO_FINAL.search(texto):
            texto = LARGO_FINAL.sub(" ", texto)
    # «5 X 10 X 1.00» y «5X10X1.00» son el mismo texto.
    texto = re.sub(r"(?<=\d)\s*X\s*(?=\d)", "X", texto)
    return limpiar_resto(texto)


def clave_nombre(texto: str) -> str:
    """Texto para comparar nombres: sin puntuación y con «5 X 10» igual a «5X10»."""
    return limpiar_resto(re.sub(r"(?<=\d)\s*X\s*(?=\d)", "X", texto.upper()))


def resto_sin_numero(descripcion: str) -> str:
    return limpiar_resto(TOKEN_NUMERO.sub(" ", descripcion.upper()))


def largo_barra(texto: str) -> float:
    """Largo de la barra de tubo: el del texto («3.05 MT», «(6 MT)») o 6 m."""
    coincidencia = LARGO_MT.search(texto)
    if coincidencia:
        return numero_texto(coincidencia.group(1))
    return float(BARRA_EN_METROS)


def medida_barra(texto: str) -> Medida:
    largo = largo_barra(texto)
    return Medida("length", int(round(largo * 100)), "m", largo, "Barra")


def es_barra_de_tubo(texto: str, unidad: str) -> bool:
    if not es_tubo(texto):
        return False
    if unidad == "BR" or BARRA_TEXTO.search(texto):
        return True
    return unidad in {"PZ", ""} and bool(LARGO_PAREN.search(texto))


def largo_rollo(texto: str) -> float | None:
    """Largo del rollo si el texto lo dice. None si no."""
    texto = texto.upper()
    coincidencia = ROLLO_LARGO.search(texto)
    if coincidencia:
        return numero_texto(coincidencia.group(1))
    if not PRODUCTO_ROLLO_LARGO.search(texto):
        return None
    coincidencia = LARGO_ABIERTO.search(texto)
    if coincidencia:
        return numero_texto(coincidencia.group(1))
    if PRODUCTO_ROLLO_FINAL.search(texto):
        coincidencia = LARGO_FINAL.search(texto)
        if coincidencia:
            return numero_texto(LARGO_MT.search(coincidencia.group(0)).group(1))
    return None


def medida_de(descripcion: str, unidad: str) -> Medida | None:
    """Contenido de la presentación. None si no hay una medida usable."""
    texto = descripcion.upper()
    unidad = unidad.strip().upper()

    # ML en la columna de almacén es metro lineal (tubo, malla, soga, cable).
    if unidad == "ML":
        return Medida("length", 100, "m", 1, "Metro")

    # Barra de tubo: 6 m, o el largo que diga el texto. La batería con
    # unidad BR no es tubo y no pasa por aquí.
    if es_barra_de_tubo(texto, unidad):
        return medida_barra(texto)

    # Galón de producto: 4 litros, o los litros que el texto ya traiga
    # (WD-40 dice 3.785 LTS).
    if GALON.search(texto):
        coincidencia = MEDIDA_LITROS.search(texto)
        cantidad = (
            numero_texto(coincidencia.group(1))
            if coincidencia
            else float(GALON_EN_LITROS)
        )
        return Medida("volume", int(round(cantidad * 1000)), "l", cantidad, "Galón")

    # Cubeta de producto: 19 litros.
    if es_cubeta_producto(texto):
        return Medida(
            "volume", CUBETA_EN_LITROS * 1000, "l", float(CUBETA_EN_LITROS), "Cubeta"
        )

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

    # Kilos y gramos escritos en un producto que se consume (saco, bote, tubo).
    if unidad in {"PZ", ""} and es_consumible(texto):
        coincidencia = MEDIDA_KG.search(texto)
        if coincidencia:
            cantidad = numero_texto(coincidencia.group(1))
            return Medida(
                "mass",
                int(round(cantidad * 1000)),
                "kg",
                cantidad,
                f"{entero_si_se_puede(cantidad)} KG",
            )
        coincidencia = MEDIDA_GR.search(texto)
        if coincidencia:
            cantidad = numero_texto(coincidencia.group(1))
            return Medida(
                "mass",
                int(round(cantidad)),
                "g",
                cantidad,
                f"{entero_si_se_puede(cantidad)} GR",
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


def nombre_del_grupo(miembros: list[Registro]) -> str:
    """Nombre común de las presentaciones, ya sin el envase de cada una.

    Se limpia cada descripción antes de comparar. Si no, «VERDE NILO(CUBETA»
    contra «VERDE NILO (GALON» deja de coincidir en la palabra NILO.
    """
    limpias = [
        limpiar_nombre(reg.fila.get("Descripcion", ""), presentacion_de(reg))
        for reg in miembros
    ]
    if len({clave_nombre(texto) for texto in limpias}) == 1:
        return min(limpias, key=len)
    return nombre_comun(limpias)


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


def base_referencia(claves: list[str]) -> str:
    """Letras que comparten las claves de la familia (TUBGA013 y TUBGAB013 → TUBGA)."""
    letras = []
    for clave in claves:
        coincidencia = RAIZ.match(clave)
        letras.append(coincidencia.group(1) if coincidencia else clave)
    comun = os.path.commonprefix(letras)
    # Las claves de una familia solo se distinguen por una letra de presentación
    # (TUBGA / TUBGAB). Si difieren en más, el prefijo común es demasiado genérico.
    if len(comun) >= max(3, min(len(texto) for texto in letras) - 1):
        return comun
    return ""


def asignar_referencia(
    candidata: str,
    claves: set[str],
    primera: str,
    reservados: set[str],
    usados: set[str],
) -> str:
    """Una referencia que no choque con otro producto, de este archivo o de otro."""
    if candidata not in usados and (candidata not in reservados or candidata in claves):
        usados.add(candidata)
        return candidata
    referencia = primera
    n = 2
    while referencia in usados:
        referencia = f"{primera}-{n}"
        n += 1
    usados.add(referencia)
    return referencia


# ---------------------------------------------------------------------------
# Nombre y presentación visibles
# ---------------------------------------------------------------------------


def presentacion_de(reg: Registro) -> str:
    """Nombre de la unidad de venta. No es la unidad con la que se cuenta el stock."""
    if reg.medida is not None:
        return reg.medida.etiqueta
    if ROLLO_PAREN.search(reg.fila.get("Descripcion") or ""):
        return "Rollo"
    return NOMBRE_UNIDAD.get(reg.unidad_cruda, "Pieza")


def limpiar_nombre(nombre: str, presentacion: str) -> str:
    """Quita del nombre el envase que la presentación ya dice."""
    texto = nombre.strip()
    if presentacion == "Galón":
        texto = GALON_QUITAR.sub("", texto)
    elif presentacion == "Cubeta":
        texto = ENVASE_CUBETA.sub("", texto)
        texto = re.sub(r"([A-ZÑ0-9\.])\(", r"\1 (", texto)
    elif presentacion == "Barra":
        texto = BARRA_TEXTO.sub(" ", texto)
        texto = LARGO_PAREN.sub(" ", texto)
    elif ETIQUETA_ROLLO.fullmatch(presentacion):
        texto = ROLLO_PAREN.sub(" ", texto)
        texto = LARGO_PAREN.sub(" ", texto)
        if PRODUCTO_ROLLO_FINAL.search(texto):
            texto = LARGO_FINAL.sub(" ", texto)
    else:
        frasco = FRASCO_ML.fullmatch(presentacion)
        masa = ETIQUETA_MASA.fullmatch(presentacion)
        if frasco:
            cantidad = re.escape(frasco.group(1))
            texto = re.sub(
                rf"(?:,\s*{cantidad}\s*ML\b|(?<![\d.]){cantidad}\s*ML\b)",
                " ",
                texto,
                flags=re.IGNORECASE,
            )
        elif masa and es_consumible(texto):
            cantidad = re.escape(masa.group(1))
            texto = re.sub(
                rf"\(?\s*(?<![\d.]){cantidad}\s*(?:GRS|GR|KG)\b\.?\s*\)?",
                " ",
                texto,
                flags=re.IGNORECASE,
            )
    texto = re.sub(r"\(\s*\)", " ", texto)
    return re.sub(r"\s+", " ", texto).strip(" -,")


def nombre_visible(
    nombre: str, descripcion: str, presentacion: str, colapsar: str
) -> str:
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
        return re.sub(
            rf"{re.escape(simbolo)}\s*$", f"{simbolo} {numero}", texto
        ).strip()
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
    return presentacion_de(reg)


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


# ---------------------------------------------------------------------------
# Planes de agrupación
# ---------------------------------------------------------------------------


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


def _completar_con_hermanos(
    miembros: list[Registro],
) -> list[tuple[Registro, Medida | None]]:
    """Da cantidad a las filas sin medida usando lo que dicen sus hermanas.

    - Una fila en piezas que comparte nombre con un litro, un frasco o un galón es
      la cubeta de 19 litros, aunque el reporte no diga la palabra.
    - Un rollo con el largo escrito se mide en metros si el mismo producto se
      vende por metro.

    Devuelve lo que cambió, para deshacerlo si al final no se pueden juntar.
    """
    cambios: list[tuple[Registro, Medida | None]] = []
    hay_volumen = any(
        reg.medida is not None and reg.medida.dimension == "volume" for reg in miembros
    )
    hay_metro = any(reg.unidad_cruda == "ML" for reg in miembros)
    for reg in miembros:
        if reg.medida is not None:
            continue
        descripcion = reg.fila.get("Descripcion") or ""
        if hay_volumen and reg.unidad_cruda in {"PZ", ""}:
            coincidencia = MEDIDA_LITROS.search(descripcion.upper())
            if coincidencia:
                cantidad = numero_texto(coincidencia.group(1))
                medida = Medida(
                    "volume",
                    int(round(cantidad * 1000)),
                    "l",
                    cantidad,
                    f"{entero_si_se_puede(cantidad)} L",
                )
            else:
                medida = Medida(
                    "volume",
                    CUBETA_EN_LITROS * 1000,
                    "l",
                    float(CUBETA_EN_LITROS),
                    "Cubeta",
                )
            cambios.append((reg, reg.medida))
            reg.medida = medida
        elif hay_metro and reg.unidad_cruda in {"RO", "PZ"}:
            largo = largo_rollo(descripcion)
            if largo:
                visible = entero_si_se_puede(largo)
                cambios.append((reg, reg.medida))
                reg.medida = Medida(
                    "length", int(round(largo * 100)), "m", largo, f"Rollo {visible} M"
                )
    return cambios


def _plan_restos(
    registros: list[Registro],
    asignado: list[bool],
    usados: set[str],
    reservados: set[str],
) -> list[tuple[int, list[dict[str, str]]]]:
    por_resto: dict[str, list[int]] = {}
    for indice, reg in enumerate(registros):
        if asignado[indice] or len(reg.resto) < MIN_RESTO:
            continue
        por_resto.setdefault(reg.resto, []).append(indice)

    # Un nombre cortado comparte al menos los primeros caracteres con el completo.
    cubos: dict[str, dict[str, list[int]]] = {}
    for resto, indices in por_resto.items():
        cubos.setdefault(resto[:MIN_RECORTE], {})[resto] = indices
    componentes: list[list[int]] = []
    for cubo in cubos.values():
        componentes.extend(_componentes(cubo, registros))

    grupos: list[tuple[list[int], list[Registro], bool]] = []
    for componente in componentes:
        if len(componente) < 2:
            continue
        indices = sorted(componente)
        miembros = [registros[indice] for indice in indices]
        cambios = _completar_con_hermanos(miembros)
        # Dos claves con el mismo texto y la misma cantidad son una captura repetida.
        # La segunda se queda como producto suelto y no estorba a la familia.
        medidas = [reg.medida for reg in miembros]
        if all(medida is not None for medida in medidas) and (
            len({medida.dimension for medida in medidas if medida is not None}) == 1
        ):
            vistas: set[int] = set()
            repetidas: list[Registro] = []
            for reg in miembros:
                assert reg.medida is not None
                if reg.medida.base in vistas:
                    repetidas.append(reg)
                vistas.add(reg.medida.base)
            if repetidas:
                anteriores = {id(reg): anterior for reg, anterior in cambios}
                for reg in repetidas:
                    if id(reg) in anteriores:
                        reg.medida = anteriores[id(reg)]
                conservar = [
                    posicion
                    for posicion, reg in enumerate(miembros)
                    if not any(reg is repetida for repetida in repetidas)
                ]
                indices = [indices[posicion] for posicion in conservar]
                miembros = [miembros[posicion] for posicion in conservar]
                cambios = [
                    (reg, anterior)
                    for reg, anterior in cambios
                    if not any(reg is repetida for repetida in repetidas)
                ]
                if len(miembros) < 2:
                    continue
        medidas = [reg.medida for reg in miembros]
        colapsa = _se_puede_agrupar(medidas) and (
            min(len(reg.resto) for reg in miembros) >= MIN_RESTO_COLAPSO
        )
        if not colapsa:
            for reg, anterior in cambios:
                reg.medida = anterior
            # Mismo texto y ninguna presentación distinta: son códigos repetidos,
            # no una familia. Cada clave se queda como producto suelto.
            textos = {
                (reg.fila.get("Descripcion") or "").strip().upper() for reg in miembros
            }
            unidades = {reg.unidad_cruda for reg in miembros}
            if len(textos) == 1 and len(unidades) == 1:
                continue
        grupos.append((indices, miembros, colapsa))

    por_base: dict[str, list[int]] = {}
    for posicion, (_indices, miembros, _colapsa) in enumerate(grupos):
        base = base_referencia([reg.clave for reg in miembros]) or f"#{posicion}"
        por_base.setdefault(base, []).append(posicion)
    referencias: dict[int, str] = {}
    for base, posiciones in por_base.items():
        for posicion in posiciones:
            indices, miembros, _colapsa = grupos[posicion]
            claves = {reg.clave for reg in miembros}
            primera = registros[indices[0]].clave
            candidata = base if len(posiciones) == 1 and base[0] != "#" else primera
            referencias[posicion] = asignar_referencia(
                candidata, claves, primera, reservados, usados
            )

    planes: list[tuple[int, list[dict[str, str]]]] = []
    for posicion, (indices, miembros, colapsa) in enumerate(grupos):
        referencia = referencias[posicion]
        if colapsa:
            medidas = [reg.medida for reg in miembros]
            compra = max(
                (medida for medida in medidas if medida is not None),
                key=lambda medida: medida.base,
            )
            ordenados = sorted(
                miembros,
                key=lambda reg: 0 if reg.medida is None else reg.medida.base,
            )
            nombre = nombre_del_grupo(ordenados)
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
            nombre = nombre_del_grupo(miembros)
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
        planes.append((min(indices), filas))
        for indice in indices:
            asignado[indice] = True
    return planes


def migrar(
    filas: list[dict[str, str]], usados: set[str] | None = None
) -> list[dict[str, str]]:
    """`usados` lleva los códigos de otros archivos, para que no se repitan."""
    usados = set() if usados is None else usados
    registros = [preparar(fila) for fila in filas]
    reservados = {reg.clave for reg in registros}
    asignado = [False] * len(registros)
    planes: list[tuple[int, list[dict[str, str]]]] = []
    planes.extend(_plan_cubetas(registros, asignado))
    planes.extend(_plan_numeros(registros, asignado))
    for _indice, filas_plan in planes:
        usados.update(fila["referencia"] for fila in filas_plan)
    planes.extend(_plan_restos(registros, asignado, usados, reservados))
    for indice, reg in enumerate(registros):
        if not asignado[indice]:
            planes.append((indice, [fila_suelta(reg)]))
    planes.sort(key=lambda plan: plan[0])
    salida: list[dict[str, str]] = []
    for _indice, filas_plan in planes:
        salida.extend(filas_plan)
    usados.update(reg.clave for reg in registros)
    usados.update(fila["referencia"] for fila in salida)
    return salida


def escribir(filas: list[dict[str, str]], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)


def migrar_archivo(origen: Path, destino: Path, usados: set[str] | None = None) -> Path:
    filas = migrar(leer_filas(origen), usados)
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
        nargs="*",
        type=Path,
        default=[Path("formateado/FERRE-formateado.csv")],
        help="CSV ya formateado por formatear_lista.py. Pasa todos los catálogos "
        "juntos para que las referencias no se repitan entre archivos.",
    )
    parser.add_argument(
        "-o",
        "--salida",
        type=Path,
        default=Path("migracion"),
        help="Carpeta del CSV de migración",
    )
    args = parser.parse_args(argv)
    for origen in args.origen:
        if not origen.is_file():
            print(f"No existe el archivo {origen}", file=sys.stderr)
            return 1
    usados: set[str] = set()
    for origen in args.origen:
        ruta = migrar_archivo(origen, args.salida, usados)
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            filas = list(csv.DictReader(archivo))
        referencias = {fila["referencia"] for fila in filas}
        colapsan = {
            fila["referencia"] for fila in filas if fila["colapsar_stock"] == "si"
        }
        print(f"{len(filas)} presentaciones en {len(referencias)} productos")
        print(f"{len(colapsan)} productos con stock junto")
        print(ruta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
