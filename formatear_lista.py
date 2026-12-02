#!/usr/bin/env python3
"""Convierte una lista de precios de ancho fijo a una tabla.

La categoría y el nombre de los archivos de salida salen del nombre del archivo
de entrada. `FERRE.csv` llena la columna categoria con FERRE y escribe
`FERRE.csv` y `FERRE.xlsx`.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# El reporte salió de una página de códigos CP850 leída como Latin-1.
# Esos cuatro signos son los únicos no ASCII del archivo y corresponden a:
#   ¥ (0xA5) → Ñ,  § (0xA7) → º,  ¦ (0xA6) → ª,  ø (0xF8) → °
MOJIBAKE = str.maketrans({"¥": "Ñ", "§": "º", "¦": "ª", "ø": "°"})

COLUMNAS = [
    "Producto",
    "Codigo proveedor",
    "Descripcion",
    "Un Ctrl. alm.",
    "Ult.comp.",
    "Existencias",
    "Precio publico",
    "Precio minimo",
    "categoria",
]

# Código de proveedor: un entero al inicio de la descripción, por ejemplo
# "100173 GANCHO...". "1/2 TAMBOR" no cuenta: no es un entero solo.
CODIGO_PROVEEDOR_RE = re.compile(r"^(\d+)\s+(.*)$")

# La parte derecha del reporte mide 72 caracteres: unidad, fecha, existencia y dos precios.
ANCHO_DERECHA = 72
ANCHO_LINEA = 130

UNIDAD_RE = re.compile(r"[A-Za-z]{1,4}")
FECHA_RE = re.compile(r"\d{1,2}/[A-Za-z]{3}/\d{2}")
ENTERO_RE = re.compile(r"-?[\d,]+")
PRECIO_RE = re.compile(r"-?[\d,]+\.\d{2}")
TOTAL_RE = re.compile(r"Total de registros impresos\s*:\s*([\d,]+)")

RUIDO_PREFIJOS = (
    "EMPRESA INVALIDA",
    "21/Oct/26",
    "Lista de precios",
    "Ordenado por",
    "P r o d u c t o",
    "NOTA:",
    "Total de registros",
)


def es_ruido(linea: str) -> bool:
    texto = linea.strip()
    if not texto or texto.strip(",") == "":
        return True
    cuerpo = texto.replace(",", "")
    if cuerpo and set(cuerpo) <= {"-"}:
        return True
    return texto.startswith(RUIDO_PREFIJOS)


def reconstruir(linea: str) -> str:
    """Une de nuevo los campos que el CSV partió por comas o comillas."""
    campos = next(csv.reader(io.StringIO(linea)))
    while campos and campos[-1] == "":
        campos.pop()
    return ",".join(campos).translate(MOJIBAKE)


def separar_codigo_proveedor(descripcion: str) -> tuple[str, str]:
    coincidencia = CODIGO_PROVEEDOR_RE.match(descripcion)
    if not coincidencia:
        return "", descripcion
    return coincidencia.group(1), coincidencia.group(2).strip()


def _limpio(texto: str, patron: re.Pattern[str]) -> str | None:
    valor = texto.strip()
    if not valor:
        return ""
    if patron.fullmatch(valor):
        return valor
    return None


def evaluar_linea(texto: str) -> tuple[dict[str, object], int]:
    """Corta una línea ya alineada. El segundo valor es cuántos campos no se pudieron leer."""
    if len(texto) < 17 + ANCHO_DERECHA:
        texto = texto.ljust(17 + ANCHO_DERECHA)
    derecha = texto[-ANCHO_DERECHA:]
    unidad = _limpio(derecha[0:14], UNIDAD_RE)
    fecha = _limpio(derecha[14:24], FECHA_RE)
    existencia = _limpio(derecha[24:40], ENTERO_RE)
    publico = _limpio(derecha[40:56], PRECIO_RE)
    minimo = _limpio(derecha[56:72], PRECIO_RE)
    lecturas = (unidad, fecha, existencia, publico, minimo)
    invalidos = sum(valor is None for valor in lecturas)
    return (
        {
            "Producto": texto[:17].strip(),
            "Descripcion": texto[17:-ANCHO_DERECHA].strip().rstrip(","),
            "Un Ctrl. alm.": (unidad or "").upper(),
            "Ult.comp.": fecha or "",
            "Existencias": ""
            if existencia is None or existencia == ""
            else int(existencia.replace(",", "")),
            "Precio publico": ""
            if publico is None or publico == ""
            else float(publico.replace(",", "")),
            "Precio minimo": ""
            if minimo is None or minimo == ""
            else float(minimo.replace(",", "")),
        },
        invalidos,
    )


def interpretar_linea(texto: str) -> dict[str, object] | None:
    """Devuelve el renglón, o None si no hay descripción."""
    candidatos = [texto]
    if len(texto) < ANCHO_LINEA:
        candidatos.append(texto.ljust(ANCHO_LINEA))
    mejor, invalidos = evaluar_linea(candidatos[0])
    for candidato in candidatos[1:]:
        campos, fallos = evaluar_linea(candidato)
        if fallos < invalidos:
            mejor, invalidos = campos, fallos
    codigo, descripcion = separar_codigo_proveedor(str(mejor["Descripcion"]))
    if not descripcion:
        return None
    mejor["Codigo proveedor"] = codigo
    mejor["Descripcion"] = descripcion
    return mejor


# El reporte de limpieza se exporta como LIMP.csv; en ferre-hn la categoría es LIMPI.
CATEGORIA_ARCHIVO = {
    "LIMP": "LIMPI",
}


def categoria_desde_archivo(ruta: Path) -> str:
    """Usa el nombre del archivo, sin extensión, como categoría.

    Un export de Excel como `FERRE.XLS_-_FERRE.XLS_3d0a.csv` también queda en FERRE.
    """
    nombre = ruta.name
    if nombre.lower().endswith(".csv"):
        nombre = nombre[:-4]
    else:
        nombre = ruta.stem
    nombre = re.split(r"(?i)\.xls", nombre, maxsplit=1)[0]
    nombre = nombre.strip(" ._-")
    if not nombre:
        raise ValueError(f"No se pudo obtener la categoría del archivo {ruta.name}")
    codigo = nombre.upper()
    return CATEGORIA_ARCHIVO.get(codigo, codigo)


def nombre_hoja(categoria: str) -> str:
    limpio = re.sub(r"[\[\]:*?/\\]", " ", categoria).strip()
    return (limpio or "LISTA")[:31]


def leer_registros(ruta: Path, categoria: str) -> list[dict[str, object]]:
    lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    registros: list[dict[str, object]] = []
    total_esperado: int | None = None
    sin_descripcion = 0

    for linea in lineas:
        if es_ruido(linea):
            coincidencia = TOTAL_RE.search(linea)
            if coincidencia:
                total_esperado = int(coincidencia.group(1).replace(",", ""))
            continue
        texto = reconstruir(linea)
        if es_ruido(texto):
            coincidencia = TOTAL_RE.search(texto)
            if coincidencia:
                total_esperado = int(coincidencia.group(1).replace(",", ""))
            continue
        fila = interpretar_linea(texto)
        if fila is None:
            sin_descripcion += 1
            continue
        fila["categoria"] = categoria
        registros.append(fila)

    if (
        total_esperado is not None
        and len(registros) != total_esperado - sin_descripcion
    ):
        raise ValueError(
            f"El reporte dice {total_esperado} registros, "
            f"{sin_descripcion} sin descripción, "
            f"y se leyeron {len(registros)}"
        )

    if not registros:
        raise ValueError(f"No hay productos con descripción en {ruta}")

    codigos = [str(fila["Producto"]) for fila in registros if fila["Producto"]]
    repetidos = {codigo for codigo in codigos if codigos.count(codigo) > 1}
    if repetidos:
        raise ValueError(
            f"Hay códigos de producto repetidos: {', '.join(sorted(repetidos))}"
        )

    return registros


def escribir_csv(registros: list[dict[str, object]], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS, lineterminator="\n")
        escritor.writeheader()
        for fila in registros:
            salida = dict(fila)
            if salida["Precio publico"] != "":
                salida["Precio publico"] = f"{fila['Precio publico']:.2f}"
            if salida["Precio minimo"] != "":
                salida["Precio minimo"] = f"{fila['Precio minimo']:.2f}"
            escritor.writerow(salida)


def escribir_xlsx(
    registros: list[dict[str, object]], ruta: Path, categoria: str
) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro = Workbook()
    hoja = libro.active
    hoja.title = nombre_hoja(categoria)

    relleno = PatternFill("solid", fgColor="1F4E79")
    fuente = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    fuente_dato = Font(name="Calibri", size=11)
    centro = Alignment(horizontal="center", vertical="center")
    izquierda = Alignment(horizontal="left", vertical="center")
    derecha = Alignment(horizontal="right", vertical="center")
    borde = Border(
        left=Side(style="thin", color="D9E2F3"),
        right=Side(style="thin", color="D9E2F3"),
        top=Side(style="thin", color="D9E2F3"),
        bottom=Side(style="thin", color="D9E2F3"),
    )
    relleno_alt = PatternFill("solid", fgColor="F2F7FB")

    for columna, nombre in enumerate(COLUMNAS, start=1):
        celda = hoja.cell(1, columna, nombre)
        celda.fill = relleno
        celda.font = fuente
        celda.alignment = centro
        celda.border = borde

    for indice, fila in enumerate(registros, start=2):
        valores = [fila[nombre] for nombre in COLUMNAS]
        for columna, valor in enumerate(valores, start=1):
            nombre = COLUMNAS[columna - 1]
            if (
                nombre in ("Existencias", "Precio publico", "Precio minimo")
                and valor == ""
            ):
                valor = None
            celda = hoja.cell(indice, columna, valor)
            celda.font = fuente_dato
            celda.border = borde
            if indice % 2 == 0:
                celda.fill = relleno_alt
            if nombre in ("Producto", "Descripcion"):
                celda.alignment = izquierda
            elif nombre in ("Existencias", "Precio publico", "Precio minimo"):
                celda.alignment = derecha
            else:
                celda.alignment = centro
            if nombre == "Existencias":
                celda.number_format = "#,##0"
            elif nombre in ("Precio publico", "Precio minimo"):
                celda.number_format = "#,##0.00"

    anchos = {
        "A": 14,
        "B": 20,
        "C": 46,
        "D": 16,
        "E": 14,
        "F": 14,
        "G": 16,
        "H": 16,
        "I": 18,
    }
    for letra, ancho in anchos.items():
        hoja.column_dimensions[letra].width = ancho

    hoja.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNAS))}{len(registros) + 1}"
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.auto_filter.ref
    hoja.page_setup.orientation = "landscape"
    hoja.page_setup.fitToPage = True
    hoja.page_setup.fitToWidth = 1
    hoja.page_setup.fitToHeight = 0
    hoja.page_setup.paperSize = hoja.PAPERSIZE_TABLOID
    hoja.sheet_properties.pageSetUpPr.fitToPage = True
    hoja.oddHeader.left.text = f"Lista de precios {categoria}"
    hoja.oddFooter.right.text = "Página &P de &N"
    hoja.page_setup.horizontalCentered = True
    hoja.sheet_view.showGridLines = False
    hoja.sheet_view.zoomScale = 120

    libro.properties.title = f"Lista de precios {categoria}"
    libro.properties.subject = f"Linea de producto {categoria}"
    libro.save(ruta)


def formatear(
    origen: Path, destino: Path
) -> tuple[list[dict[str, object]], Path, Path]:
    categoria = categoria_desde_archivo(origen)
    registros = leer_registros(origen, categoria)
    destino.mkdir(parents=True, exist_ok=True)
    csv_path = destino / f"{categoria}-formateado.csv"
    xlsx_path = destino / f"{categoria}-formateado.xlsx"
    origen_real = origen.resolve()
    if csv_path.resolve() == origen_real or xlsx_path.resolve() == origen_real:
        raise ValueError(
            "La salida coincidiría con el archivo de entrada. Usa otra carpeta con -o."
        )
    escribir_csv(registros, csv_path)
    # escribir_xlsx(registros, xlsx_path, categoria)
    return registros, csv_path, xlsx_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Formatea una lista de precios. La categoría sale del nombre del archivo."
    )
    parser.add_argument(
        "origen",
        nargs="?",
        type=Path,
        default=Path("datos/FERRE.csv"),
        help="CSV exportado del reporte. Su nombre define la categoría y la salida.",
    )
    parser.add_argument(
        "-o",
        "--salida",
        type=Path,
        default=Path("formateado"),
        help="Carpeta donde se escriben el CSV y el Excel",
    )
    args = parser.parse_args(argv)

    if not args.origen.is_file():
        print(f"No existe el archivo {args.origen}", file=sys.stderr)
        return 1

    registros, csv_path, xlsx_path = formatear(args.origen, args.salida)
    print(f"{len(registros)} productos")
    print(f"categoria: {registros[0]['categoria']}")
    print(csv_path)
    print(xlsx_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
