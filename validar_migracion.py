#!/usr/bin/env python3
"""Revisa los CSV de migración con las reglas que aplica el alta del inventario.

No importa nada. Dice qué filas rechazaría el alta:
- un producto con unidades de dimensiones distintas (pieza con litros)
- dos unidades del mismo producto con la misma cantidad en la unidad base
- una cantidad base menor a 1 después de quitar decimales
- códigos de producto repetidos (entre archivos también)
- categoría, nombre o presentación fuera de límite
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

CATEGORIAS = {
    "AGUAP",
    "ALAMB",
    "BOMBA",
    "CERRA",
    "ELECT",
    "FERRE",
    "HERRA",
    "LIMPI",
    "PINTU",
    "PLOME",
    "TORNI",
}
# unidad de venta → (familia, factor a la unidad base)
UNIDADES = {
    "piece": ("piece", 1),
    "ml": ("volume", 1),
    "l": ("volume", 1000),
    "g": ("mass", 1),
    "kg": ("mass", 1000),
    "cm": ("length", 1),
    "m": ("length", 100),
}


def base_de(unidad: str, contenido: str) -> int:
    familia, factor = UNIDADES[unidad]
    del familia
    # El alta quita los decimales, no redondea.
    return int(float(contenido) * factor + 1e-9)


def leer(rutas: list[Path]) -> list[dict[str, str]]:
    filas: list[dict[str, str]] = []
    for ruta in rutas:
        with ruta.open(encoding="utf-8-sig", newline="") as archivo:
            for fila in csv.DictReader(archivo):
                fila["_archivo"] = ruta.name
                filas.append(fila)
    return filas


def validar(filas: list[dict[str, str]]) -> list[str]:
    errores: list[str] = []
    productos: dict[str, list[dict[str, str]]] = {}
    claves: dict[str, str] = {}
    for fila in filas:
        clave = fila["clave"]
        if clave in claves:
            errores.append(
                f"clave repetida {clave} ({claves[clave]} y {fila['_archivo']})"
            )
        claves[clave] = fila["_archivo"]
        codigo = fila["referencia"] if fila["colapsar_stock"] == "si" else clave
        productos.setdefault(codigo, []).append(fila)
        if fila["categoria"] not in CATEGORIAS:
            errores.append(f"{clave}: categoría {fila['categoria']!r}")
        if len(fila["presentacion"]) > 100:
            errores.append(f"{clave}: presentación de más de 100 caracteres")
        if len(fila["nombre"]) > 255:
            errores.append(f"{clave}: nombre de más de 255 caracteres")
        if fila["unidad_venta"] not in UNIDADES:
            errores.append(f"{clave}: unidad_venta {fila['unidad_venta']!r}")

    for codigo, unidades in productos.items():
        if len(codigo) > 50:
            errores.append(f"{codigo}: código de más de 50 caracteres")
        archivos = {fila["_archivo"] for fila in unidades}
        if len(archivos) > 1:
            errores.append(f"{codigo}: producto repartido en {sorted(archivos)}")
        modos = {fila["colapsar_stock"] for fila in unidades}
        if len(modos) > 1:
            errores.append(f"{codigo}: mezcla colapsar_stock si y no")
        if unidades[0]["colapsar_stock"] == "no" and len(unidades) > 1:
            errores.append(f"{codigo}: colapsar_stock no con {len(unidades)} filas")
        familias = set()
        bases: dict[int, str] = {}
        for fila in unidades:
            if fila["unidad_venta"] not in UNIDADES:
                continue
            familias.add(UNIDADES[fila["unidad_venta"]][0])
            base = base_de(fila["unidad_venta"], fila["contenido_venta"])
            if base < 1:
                errores.append(
                    f"{fila['clave']}: contenido {fila['contenido_venta']} queda en 0"
                )
            if base in bases:
                errores.append(
                    f"{codigo}: {fila['clave']} y {bases[base]} valen lo mismo ({base})"
                )
            bases[base] = fila["clave"]
        if len(familias) > 1:
            errores.append(f"{codigo}: mezcla dimensiones {sorted(familias)}")
        compra = unidades[0]
        if compra["unidad_contenido"] in UNIDADES and familias:
            if UNIDADES[compra["unidad_contenido"]][0] not in familias:
                errores.append(f"{codigo}: la compra está en otra dimensión")
    return errores


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Revisa CSV de migración.")
    parser.add_argument(
        "origen", nargs="*", type=Path, default=sorted(Path("migracion").glob("*.csv"))
    )
    args = parser.parse_args(argv)
    if not args.origen:
        print("No hay CSV de migración", file=sys.stderr)
        return 1
    filas = leer(args.origen)
    errores = validar(filas)
    productos = {
        fila["referencia"] if fila["colapsar_stock"] == "si" else fila["clave"]
        for fila in filas
    }
    print(f"{len(filas)} filas, {len(productos)} productos")
    for error in errores[:200]:
        print("ERROR", error)
    print(f"{len(errores)} errores")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
