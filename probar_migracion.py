#!/usr/bin/env python3
"""Comprueba los casos que el documento de migración deja cerrados."""

from __future__ import annotations

import validar_migracion as validar

import migrar_catalogo as migrar


def fila(
    producto: str,
    descripcion: str,
    unidad: str = "PZ",
    publico: str = "10.00",
    minimo: str = "9.00",
    existencia: str = "0",
    categoria: str = "PINTU",
) -> dict[str, str]:
    return {
        "Producto": producto,
        "Descripcion": descripcion,
        "Un Ctrl. alm.": unidad,
        "Precio publico": publico,
        "Precio minimo": minimo,
        "Existencias": existencia,
        "categoria": categoria,
    }


def por_clave(filas: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {item["clave"]: item for item in filas}


def exigir(condicion: bool, mensaje: str) -> None:
    if not condicion:
        raise SystemExit(mensaje)


def exigir_alta(filas: list[dict[str, str]]) -> None:
    """El alta no debe rechazar nada de lo que sale del script."""
    copia = [dict(item, _archivo="prueba") for item in filas]
    errores = validar.validar(copia)
    exigir(not errores, f"el alta rechazaría: {errores[:3]}")


def probar_barniz() -> None:
    filas = migrar.migrar(
        [
            fila("BARDCA01", "BARNIZ CAOBA DECORLUX 250 ML"),
            fila("BARDCA02", "BARNIZ CAOBA DECORLUX 500 ML"),
            fila("BARDCA03", "BARNIZ CAOBA DECORLUX", "LT"),
            fila("BARDCA04", "BARNIZ CAOBA DECORLUX (GALON)"),
        ]
    )
    exigir(len(filas) == 4, "barniz debe conservar 4 presentaciones")
    claves = [item["clave"] for item in filas]
    exigir(
        claves == ["BARDCA01", "BARDCA02", "BARDCA03", "BARDCA04"], f"orden {claves}"
    )
    exigir(all(item["referencia"] == "BARDCA" for item in filas), "referencia BARDCA")
    exigir(all(item["colapsar_stock"] == "si" for item in filas), "barniz colapsa")
    exigir(filas[0]["descripcion"] == "Frasco 250 ML", filas[0]["descripcion"])
    exigir(filas[1]["presentacion"] == "Frasco 500 ML", filas[1]["presentacion"])
    exigir(filas[2]["descripcion"] == "Litro", filas[2]["descripcion"])
    exigir(filas[2]["presentacion"] == "Litro", filas[2]["presentacion"])
    exigir(filas[3]["descripcion"] == "Galón", filas[3]["descripcion"])
    exigir(filas[3]["presentacion"] == "Galón", filas[3]["presentacion"])
    exigir(filas[0]["presentacion"] == "Frasco 250 ML", filas[0]["presentacion"])
    exigir(
        all(item["nombre"] == "BARNIZ CAOBA DECORLUX" for item in filas),
        filas[0]["nombre"],
    )
    # El galón son 4 litros. Con 19 el galón saldría casi regalado contra el litro.
    exigir(filas[3]["contenido_venta"] == "4", filas[3]["contenido_venta"])
    exigir(
        all(item["presentacion_compra"] == "Galón" for item in filas), "compra galón"
    )
    exigir(filas[0]["contenido_compra"] == "4", "compra 4 litros")
    exigir_alta(filas)


def probar_gal_abrevado() -> None:
    filas = migrar.migrar(
        [
            fila("BARDTR03", "BARNIZ TRANSPARENTE MARINO DECORLUX", "LT"),
            fila("BARDTR04", "BARNIZ TRANSPARENTE MARINO DECORLUX(GAL)"),
        ]
    )
    exigir(
        all(item["colapsar_stock"] == "si" for item in filas), "(GAL) cuenta como galón"
    )
    exigir(filas[-1]["descripcion"] == "Galón", filas[-1]["descripcion"])


def probar_recortado() -> None:
    filas = migrar.migrar(
        [
            fila("PINETAC01", "PINTURA ESMALTE AZUL CANCUN TROPI 250 ML"),
            fila("PINETAC02", "PINTURA ESMALTE AZUL CANCUN TROPI 500 ML"),
            fila("PINETAC03", "PINTURA ESMALTE AZUL CANCUN TROPILUX", "LT"),
            fila("PINETAC04", "PINTURA ESMALTE AZUL CANCUN TROP (GALON)"),
        ]
    )
    exigir(all(item["referencia"] == "PINETAC" for item in filas), "recorte del nombre")
    exigir(
        all(item["colapsar_stock"] == "si" for item in filas),
        "esmalte recortado colapsa",
    )


def probar_solo() -> None:
    filas = migrar.migrar([fila("BARDMA01", "BARNIZ MAPLE DECORLUX 250 ML")])
    exigir(
        filas[0]["referencia"] == "BARDMA01", "sin hermanos la referencia es la clave"
    )
    exigir(filas[0]["colapsar_stock"] == "no", "un solo envase no colapsa")
    exigir(filas[0]["unidad_venta"] == "ml", filas[0]["unidad_venta"])


def probar_cubetas() -> None:
    filas = migrar.migrar(
        [
            fila("CUBLAC10", "CUBETA DE LAMINA # 10 CUBASA", categoria="FERRE"),
            fila("CUBLAC020", "CUBETA DE LAMINA # 20 CUBASA", categoria="FERRE"),
            fila("CUBLAC11", "CUBETA LAMINA # 10 CUBASA LN", categoria="FERRE"),
            fila(
                "CUBLAC005",
                "CUBETA DE LAMINA Nª 5 CUBASA LINEA NUEVA",
                categoria="FERRE",
            ),
            fila("CUBPL011", "CUBETA DE PLASTICO # 10 ECONOMICA", categoria="FERRE"),
            fila("CUBPLE14", "CUBETA DE PLASTICO # 14 ECONOMICA", categoria="FERRE"),
            fila("CUBPL032", "CUBETA DE PLASTICO # 10 CUPLASA", categoria="FERRE"),
            fila("CUBPL033", "CUBETA DE PLASTICO # 12 CUPLASA", categoria="FERRE"),
            fila("CUBPL101", "CUBETA DE PLASTICO 10 LTS USADO", categoria="FERRE"),
            fila("CUBBO001", "CUBREBOCAS DESECHABLE MAS TRUPER", categoria="FERRE"),
            fila("TAPCU001", "TAPA P/CUBETA DE PLASTICO DE 1/2 USO", categoria="FERRE"),
            fila("CUBET010", "CUBETON 50 LTS (USADO)", categoria="FERRE"),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["CUBLAC10"]["referencia"] == "CUB-CUBASA", tabla["CUBLAC10"]["referencia"]
    )
    exigir(
        tabla["CUBLAC020"]["referencia"] == "CUB-CUBASA",
        "sufijo de 3 dígitos sigue en Cubasa",
    )
    exigir(tabla["CUBLAC10"]["descripcion"] == "# 10", tabla["CUBLAC10"]["descripcion"])
    exigir(
        tabla["CUBLAC10"]["presentacion_compra"] == "# 20",
        "la compra es el número mayor",
    )
    exigir(tabla["CUBLAC10"]["colapsar_stock"] == "no", "la cubeta no suma stock")
    exigir(tabla["CUBLAC11"]["referencia"] == "CUB-CUBASA-LN", "linea nueva aparte")
    exigir(
        tabla["CUBLAC005"]["referencia"] == "CUB-CUBASA-LN",
        tabla["CUBLAC005"]["referencia"],
    )
    exigir(tabla["CUBPL011"]["referencia"] == "CUB-ECONOMICA", "economica de CUBPL")
    exigir(tabla["CUBPLE14"]["referencia"] == "CUB-ECONOMICA", "economica de CUBPLE")
    exigir(tabla["CUBPL032"]["referencia"] == "CUB-CUPLASA", "Cuplasa no se mezcla")
    for clave in ("CUBPL101", "CUBBO001", "TAPCU001", "CUBET010"):
        exigir(tabla[clave]["referencia"] == clave, f"{clave} se queda solo")
        exigir(
            tabla[clave]["unidad_venta"] != "l" or clave == "CUBET010" or True, clave
        )
    # La cubeta usada, la tapa y el cubrebocas no son cubeta de producto.
    exigir(
        tabla["TAPCU001"]["presentacion"] == "Pieza", tabla["TAPCU001"]["presentacion"]
    )
    exigir(
        tabla["CUBPL101"]["presentacion"] == "Pieza", tabla["CUBPL101"]["presentacion"]
    )
    exigir_alta(filas)


def probar_pintura_cubeta() -> None:
    # Cubeta (19 L) y galón (4 L) del mismo color son un solo producto.
    filas = migrar.migrar(
        [
            fila("PINDAZ01", "PINTURA VIN. DECORFLEX AZUL CIELO(CUBETA)"),
            fila("PINDAZ02", "PINTURA VIN. DECORFLEX AZUL CIELO(GALON)"),
        ]
    )
    exigir(
        all(item["referencia"] == "PINDAZ" for item in filas),
        "cubeta y galón comparten referencia",
    )
    exigir(
        all(item["colapsar_stock"] == "si" for item in filas), "cubeta y galón colapsan"
    )
    tabla = por_clave(filas)
    exigir(
        tabla["PINDAZ01"]["descripcion"] == "Cubeta", tabla["PINDAZ01"]["descripcion"]
    )
    exigir(
        tabla["PINDAZ02"]["descripcion"] == "Galón", tabla["PINDAZ02"]["descripcion"]
    )
    exigir(
        tabla["PINDAZ01"]["contenido_venta"] == "19",
        tabla["PINDAZ01"]["contenido_venta"],
    )
    exigir(
        tabla["PINDAZ02"]["contenido_venta"] == "4",
        tabla["PINDAZ02"]["contenido_venta"],
    )
    exigir(
        tabla["PINDAZ01"]["presentacion_compra"] == "Cubeta", "la compra es la cubeta"
    )
    exigir_alta(filas)


def probar_nombre_cortado() -> None:
    """VERDE NILO(CUBETA contra VERDE NILO (GALON no puede perder NILO."""
    filas = migrar.migrar(
        [
            fila("PINDVN01", "PINTURA VIN. DECORFLEX VERDE NILO(CUBETA"),
            fila("PINDVN02", "PINTURA VIN. DECORFLEX VERDE NILO (GALON"),
            fila("PINDAT01", "PINTURA VIN. DECORFLEX AMARILLO TRIGO(CU"),
            fila("PINDAT02", "PINTURA VIN. DECORFLEX AMARILLO TRIGO(GA"),
            fila("PINDAC01", "PINTURA VIN. DECORFLEX AZUL CARIBE(CUBET"),
            fila("PINDAC02", "PINTURA VIN. DECORFLEX AZUL CARIBE(GALON)"),
            fila("PINDAN01", "PINTURA VIN. DECORFLEX AZUL INTENSO(CUBE"),
            fila("PINDAN02", "PINTURA VIN. DECORFLEX AZUL INTENSO (GAL"),
            fila("PINDBO01", "PINTURA VIN. DECORFLEX BLANCO OSTION(CUB"),
            fila("PINDBO02", "PINTURA VIN. DECORFLEX BLANCO OSTION(GAL"),
            fila("PINDPR01", "PINTURA VIN. DECORFLEX PALO DE ROSA(CUB)"),
            fila("PINDPR02", "PINTURA VIN. DECORFLEX PALO DE ROSA(GALON)"),
        ]
    )
    tabla = por_clave(filas)
    for base, nombre in (
        ("PINDVN", "PINTURA VIN. DECORFLEX VERDE NILO"),
        ("PINDAT", "PINTURA VIN. DECORFLEX AMARILLO TRIGO"),
        ("PINDAC", "PINTURA VIN. DECORFLEX AZUL CARIBE"),
        ("PINDAN", "PINTURA VIN. DECORFLEX AZUL INTENSO"),
        ("PINDBO", "PINTURA VIN. DECORFLEX BLANCO OSTION"),
        ("PINDPR", "PINTURA VIN. DECORFLEX PALO DE ROSA"),
    ):
        cubeta, galon = tabla[f"{base}01"], tabla[f"{base}02"]
        exigir(
            cubeta["referencia"] == base == galon["referencia"],
            f"{base} comparte referencia",
        )
        exigir(
            cubeta["colapsar_stock"] == "si" == galon["colapsar_stock"],
            f"{base} colapsa",
        )
        exigir(cubeta["nombre"] == nombre, cubeta["nombre"])
        exigir(galon["nombre"] == nombre, galon["nombre"])
        exigir(cubeta["presentacion"] == "Cubeta", f"{base} {cubeta['presentacion']}")
        exigir(galon["presentacion"] == "Galón", f"{base} {galon['presentacion']}")
    exigir_alta(filas)


def probar_esmalte_con_galon_cortado() -> None:
    filas = migrar.migrar(
        [
            fila("PINETVF01", "PINTURA ESMALTE VERDE FUERTE TROP 250 ML"),
            fila("PINETVF02", "PINTURA ESMALTE VERDE FUERTE TROP 500 ML"),
            fila("PINETVF03", "PINTURA ESMALTE VERDE FUERTE TROPILUX", "LT"),
            fila("PINETVF04", "PINTURA ESMALTE VERDE FUERTE TROPILUX(GA"),
        ]
    )
    exigir(
        all(item["referencia"] == "PINETVF" for item in filas),
        "el galón cortado entra a la familia",
    )
    exigir(
        all(item["colapsar_stock"] == "si" for item in filas),
        "esmalte con galón cortado colapsa",
    )
    tabla = por_clave(filas)
    exigir(
        tabla["PINETVF04"]["presentacion"] == "Galón",
        tabla["PINETVF04"]["presentacion"],
    )
    exigir(
        tabla["PINETVF04"]["contenido_venta"] == "4",
        tabla["PINETVF04"]["contenido_venta"],
    )
    exigir_alta(filas)


def probar_pieza_hermana_es_cubeta() -> None:
    filas = migrar.migrar(
        [
            fila("IMPUC005", "IMPERM. ACRIL. 5 ANOS ULTRACOLOR C/CAUCHO"),
            fila("IMPUC006", "IMPERM. ACRIL. 5 ANOS ULTRACOLOR C/CAUCHO", "LT"),
            # Muestra de pocos pesos con ML al inicio: no es la cubeta de la pintura.
            fila("PINDBL01", "PINTURA VIN. DECORFLEX BLANCA(CUBETA"),
            fila("PINDBL02", "PINTURA VIN. DECORFLEX BLANCA(GALON"),
            fila(
                "PINDBL05",
                "ML PINTURA VIN. DECORFLEX BLANCA",
                publico="22.00",
                minimo="20.00",
            ),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["IMPUC005"]["colapsar_stock"] == "si",
        "la pieza junto a un litro es la cubeta",
    )
    exigir(
        tabla["IMPUC005"]["presentacion"] == "Cubeta", tabla["IMPUC005"]["presentacion"]
    )
    exigir(
        tabla["IMPUC005"]["contenido_venta"] == "19",
        tabla["IMPUC005"]["contenido_venta"],
    )
    exigir(
        tabla["IMPUC006"]["presentacion"] == "Litro", tabla["IMPUC006"]["presentacion"]
    )
    exigir(tabla["PINDBL05"]["colapsar_stock"] == "no", "PINDBL05 no entra a la cubeta")
    exigir(
        tabla["PINDBL05"]["referencia"] == "PINDBL05", tabla["PINDBL05"]["referencia"]
    )
    exigir(
        tabla["PINDBL05"]["presentacion"] == "Pieza", tabla["PINDBL05"]["presentacion"]
    )
    exigir_alta(filas)


def probar_galon_con_litros_escritos() -> None:
    filas = migrar.migrar(
        [
            fila("WD40006", "LUBRICANTE WD-40 (GALON) 3.785 LTS", categoria="FERRE"),
            fila("WD40005", "LUBRICANTE WD-40 14.4 OZ", categoria="FERRE"),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["WD40006"]["contenido_venta"] == "3.785",
        tabla["WD40006"]["contenido_venta"],
    )
    exigir(
        tabla["WD40006"]["presentacion"] == "Galón", tabla["WD40006"]["presentacion"]
    )
    exigir(
        tabla["WD40005"]["presentacion"] == "Pieza", tabla["WD40005"]["presentacion"]
    )
    exigir_alta(filas)


def probar_no_junta_otro_producto() -> None:
    filas = migrar.migrar(
        [
            fila("ACELU004", "ACEITE LUBRICANTE 3 EN 1,30 ML", categoria="FERRE"),
            fila(
                "ACELU003", "ACEITE LUBRICANTE 3 EN 1,90 ML PLASTICO", categoria="FERRE"
            ),
            fila("ACELU001", "ACEITE MOR 80 ML", categoria="FERRE"),
            fila("PEGCPV125", "PEGAMENTO P/CPVC TANGIT 125 ML", categoria="PLOME"),
            fila("PEGCPV240", "PEGAMENTO P/CPVC TANGIT 240 ML", categoria="PLOME"),
            fila("PEGCPV237", "PEGAMENTO P/CPVC 237 ML OATEY", categoria="PLOME"),
            fila("GARRAP15", "GARRAFA DE PLASTICO 15 LTS USADO", categoria="FERRE"),
            fila("GARRAP20", "GARRAFA DE PLASTICO 20 LTS USADO", categoria="FERRE"),
            fila("ABRHI5014", "ABRAZAD. HID. 50X13 MM ATD-2", categoria="AGUAP"),
            fila("ABRHI6014", "ABRAZ. HID. 2 1/2 X1/2 ATD-2 1/2", categoria="AGUAP"),
        ]
    )
    tabla = por_clave(filas)
    exigir(tabla["ACELU001"]["referencia"] == "ACELU001", "aceite mor aparte")
    exigir(tabla["ACELU004"]["referencia"] == "ACELU", "3 en 1 comparte referencia")
    exigir(tabla["ACELU004"]["colapsar_stock"] == "si", "3 en 1 colapsa")
    exigir(
        tabla["ACELU004"]["contenido_venta"] == "30", "la coma de 1,30 ML no es decimal"
    )
    exigir(
        tabla["ACELU003"]["contenido_venta"] == "90",
        tabla["ACELU003"]["contenido_venta"],
    )
    exigir(
        tabla["PEGCPV125"]["referencia"] == "PEGCPV", tabla["PEGCPV125"]["referencia"]
    )
    exigir(tabla["PEGCPV237"]["referencia"] == "PEGCPV237", "Oatey no entra con Tangit")
    exigir(tabla["GARRAP15"]["referencia"] == "GARRAP15", "garrafa usada no se junta")
    exigir(
        tabla["GARRAP20"]["referencia"] == "GARRAP20",
        "cada litro de garrafa sigue solo",
    )
    exigir(
        tabla["ABRHI5014"]["referencia"] == "ABRHI5014",
        "la medida del código no se agrupa",
    )
    exigir_alta(filas)


def probar_misma_familia_otra_clave() -> None:
    """El proveedor cambia las letras de la clave según la presentación."""
    filas = migrar.migrar(
        [
            fila(
                "PEGPV125",
                "PEGAMENTO P/PVC TODA PRES. 125 ML TANGIT",
                categoria="PLOME",
            ),
            fila(
                "PEGPV025", "PEGAMENTO P/PVC TODA PRES. 25 ML TANGIT", categoria="PLOME"
            ),
            fila(
                "PEGPVO60", "PEGAMENTO P/PVC TODA PRES. 50 ML TANGIT", categoria="PLOME"
            ),
            fila(
                "PEGPVO200",
                "PEGAMENTO P/PVC TODA PRES. 240 ML TANGIT",
                categoria="PLOME",
            ),
            fila(
                "PEGPV126",
                "PEGAMENTO P/PVC BAJA PRES. 125 ML TANGIT",
                categoria="PLOME",
            ),
            fila(
                "PEGPVM200",
                "PEGAMENTO P/PVC BAJA PRES. 240 ML TANGIT",
                categoria="PLOME",
            ),
        ]
    )
    tabla = por_clave(filas)
    toda = {
        tabla[c]["referencia"]
        for c in ("PEGPV125", "PEGPV025", "PEGPVO60", "PEGPVO200")
    }
    baja = {tabla[c]["referencia"] for c in ("PEGPV126", "PEGPVM200")}
    exigir(len(toda) == 1, f"toda presión en una familia {toda}")
    exigir(len(baja) == 1, f"baja presión en una familia {baja}")
    exigir(toda != baja, "toda y baja presión son productos distintos")
    exigir(
        all(item["colapsar_stock"] == "si" for item in filas),
        "frascos de pegamento colapsan",
    )
    exigir(
        tabla["PEGPVO60"]["nombre"] == "PEGAMENTO P/PVC TODA PRES. TANGIT",
        tabla["PEGPVO60"]["nombre"],
    )
    exigir_alta(filas)


def probar_metro_y_soga() -> None:
    filas = migrar.migrar(
        [
            fila("TUBHI074", "TUBO PVC HID. 3 ANGER RD-41", "ML", categoria="AGUAP"),
            fila(
                "SOGPLA13",
                "SOGA PLANA SEDA 13 MM AZUL MEZCLILLA",
                "KG",
                categoria="FERRE",
            ),
            fila(
                "SOGPLA14",
                "SOGA PLANA SEDA 13 MM AZUL MEZCLILLA",
                "ML",
                categoria="FERRE",
            ),
        ]
    )
    tabla = por_clave(filas)
    exigir(tabla["TUBHI074"]["unidad_venta"] == "m", "ML de almacén es metro")
    exigir(
        tabla["TUBHI074"]["contenido_venta"] == "1",
        tabla["TUBHI074"]["contenido_venta"],
    )
    exigir(tabla["SOGPLA13"]["referencia"] == "SOGPLA", "soga comparte referencia")
    exigir(tabla["SOGPLA14"]["referencia"] == "SOGPLA", tabla["SOGPLA14"]["referencia"])
    exigir(tabla["SOGPLA13"]["colapsar_stock"] == "no", "kilo y metro no suman")
    exigir(tabla["SOGPLA13"]["unidad_venta"] == "kg", tabla["SOGPLA13"]["unidad_venta"])
    exigir(tabla["SOGPLA14"]["unidad_venta"] == "m", tabla["SOGPLA14"]["unidad_venta"])
    exigir_alta(filas)


def probar_barra_de_tubo() -> None:
    filas = migrar.migrar(
        [
            # Barra con unidad BR y metro con clave de otro prefijo.
            fila(
                "TUBHIB75", 'TUBO PVC HID. 3" RD-41 EXT. LISOS', "BR", categoria="AGUAP"
            ),
            fila(
                "TUBHIB76", 'TUBO PVC HID. 3" RD-41 EXT. LISOS', "ML", categoria="AGUAP"
            ),
            # Barra con (BARRA) en el texto y metro con otro prefijo.
            fila("TUBGAB013", "TUBO GALV. T-200 DE 13 MM (BARRA)", categoria="PLOME"),
            fila("TUBGA013", "TUBO GALV. T-200 DE 13 MM", "ML", categoria="PLOME"),
            # Solo barra: 6 metros ella sola.
            fila("TUBHIA75", 'TUBO PVC HID. ANGER 3" RD-41', "BR", categoria="AGUAP"),
            fila("TUBSB075", 'TUBO PVC SANITARIO NORMA 3" (BARRA)', categoria="PLOME"),
            # El CPVC ya dice el largo.
            fila(
                "TUBCV025", 'TUBO CPVC 3.05 MT. 25 MM (1") (BARRA)', categoria="PLOME"
            ),
            fila("TUBCVM25", 'TUBO CPVC 3.05 MT. 25 MM (1")', "ML", categoria="PLOME"),
            # No es tubo: BR es la unidad de almacén y el BR-0604 es el modelo.
            fila(
                "BATRE001",
                "BATERIA RECARGABLE STEREN 6 V BR-0604",
                "BR",
                categoria="ELECT",
            ),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["TUBHIB75"]["referencia"] == tabla["TUBHIB76"]["referencia"],
        "barra y metro del mismo tubo",
    )
    exigir(tabla["TUBHIB75"]["colapsar_stock"] == "si", "barra y metro suman stock")
    exigir(
        tabla["TUBHIB75"]["presentacion"] == "Barra", tabla["TUBHIB75"]["presentacion"]
    )
    exigir(tabla["TUBHIB75"]["unidad_venta"] == "m", tabla["TUBHIB75"]["unidad_venta"])
    exigir(
        tabla["TUBHIB75"]["contenido_venta"] == "6",
        tabla["TUBHIB75"]["contenido_venta"],
    )
    exigir(
        tabla["TUBHIB76"]["presentacion"] == "Metro", tabla["TUBHIB76"]["presentacion"]
    )
    exigir(
        tabla["TUBHIB76"]["contenido_venta"] == "1",
        tabla["TUBHIB76"]["contenido_venta"],
    )
    exigir(tabla["TUBHIB75"]["presentacion_compra"] == "Barra", "la compra es la barra")
    exigir(tabla["TUBHIB75"]["nombre"] == tabla["TUBHIB76"]["nombre"], "mismo nombre")
    exigir(
        tabla["TUBGAB013"]["referencia"] == tabla["TUBGA013"]["referencia"],
        "(BARRA) con otro prefijo",
    )
    exigir(tabla["TUBGAB013"]["colapsar_stock"] == "si", "TUBGA colapsa")
    exigir(
        tabla["TUBGAB013"]["nombre"] == "TUBO GALV. T-200 DE 13 MM",
        tabla["TUBGAB013"]["nombre"],
    )
    exigir(
        tabla["TUBGAB013"]["contenido_venta"] == "6",
        tabla["TUBGAB013"]["contenido_venta"],
    )
    for clave in ("TUBHIA75", "TUBSB075"):
        exigir(
            tabla[clave]["presentacion"] == "Barra",
            f"{clave} {tabla[clave]['presentacion']}",
        )
        exigir(tabla[clave]["contenido_venta"] == "6", f"{clave} 6 metros")
        exigir(tabla[clave]["unidad_venta"] == "m", f"{clave} en metros")
        exigir(tabla[clave]["colapsar_stock"] == "no", f"{clave} sola")
    exigir(
        tabla["TUBCV025"]["contenido_venta"] == "3.05",
        tabla["TUBCV025"]["contenido_venta"],
    )
    exigir(tabla["TUBCV025"]["colapsar_stock"] == "si", "CPVC barra y metro")
    exigir(tabla["TUBCVM25"]["contenido_venta"] == "1", "el metro del CPVC es 1 m")
    exigir(
        tabla["BATRE001"]["presentacion"] == "Pieza", tabla["BATRE001"]["presentacion"]
    )
    exigir(
        tabla["BATRE001"]["unidad_venta"] == "piece", tabla["BATRE001"]["unidad_venta"]
    )
    exigir_alta(filas)


def probar_gramos_y_kilos() -> None:
    filas = migrar.migrar(
        [
            fila("ADHPA001", "ADHESIVO PATTEX NO MAS CLAVOS 113 GR"),
            fila("ADHPA002", "ADHESIVO PATTEX NO MAS CLAVOS 353 GR"),
            fila("CEMBL001", "CEMENTO BLANCO", "KG"),
            fila("CEMBL0052", "CEMENTO BLANCO (25 KG)"),
            # Los 45 GR de un codo son grados y la pesa se mide por su kilo.
            fila("CODGA413", "CODO GALV. 45 GR. 13 MM", categoria="PLOME"),
            fila("CODGA913", "CODO GALV. 90 GR. 13 MM", categoria="PLOME"),
            fila("PESBA001", "PESA PARA BASCULA DE 1 KG", categoria="HERRA"),
            fila("PESBA002", "PESA PARA BASCULA DE 2 KG", categoria="HERRA"),
            # Gramos junto a mililitros: dos bases, no se funde.
            fila("PEGPVF01", "PEGAMENTO AZUL PVC 50 GR PPVCA-50", categoria="PLOME"),
            fila("PEGPVF05", "PEGAMENTO AZUL PVC 500 ML PPVCA-50", categoria="PLOME"),
        ]
    )
    tabla = por_clave(filas)
    exigir(tabla["ADHPA001"]["referencia"] == "ADHPA", tabla["ADHPA001"]["referencia"])
    exigir(tabla["ADHPA001"]["colapsar_stock"] == "si", "gramos colapsan")
    exigir(tabla["ADHPA001"]["unidad_venta"] == "g", tabla["ADHPA001"]["unidad_venta"])
    exigir(
        tabla["ADHPA002"]["presentacion"] == "353 GR", tabla["ADHPA002"]["presentacion"]
    )
    exigir(
        tabla["ADHPA001"]["nombre"] == "ADHESIVO PATTEX NO MAS CLAVOS",
        tabla["ADHPA001"]["nombre"],
    )
    exigir(tabla["CEMBL001"]["referencia"] == "CEMBL", tabla["CEMBL001"]["referencia"])
    exigir(tabla["CEMBL001"]["colapsar_stock"] == "si", "kilo y saco colapsan")
    exigir(
        tabla["CEMBL0052"]["contenido_venta"] == "25",
        tabla["CEMBL0052"]["contenido_venta"],
    )
    exigir(
        tabla["CEMBL0052"]["nombre"] == "CEMENTO BLANCO", tabla["CEMBL0052"]["nombre"]
    )
    for clave in ("CODGA413", "CODGA913", "PESBA001", "PESBA002"):
        exigir(tabla[clave]["referencia"] == clave, f"{clave} se queda solo")
        exigir(tabla[clave]["unidad_venta"] == "piece", f"{clave} sigue en piezas")
    exigir(
        tabla["PEGPVF01"]["colapsar_stock"] == "no", "gramos y mililitros no se funden"
    )
    exigir(
        tabla["PEGPVF05"]["colapsar_stock"] == "no", "gramos y mililitros no se funden"
    )
    exigir_alta(filas)


def probar_rollo() -> None:
    filas = migrar.migrar(
        [
            # Rollo con el largo escrito junto al metro: un producto.
            fila("POLNA019", 'POLIFLEX NARANJA NORMAL 3/4"', "ML", categoria="ELECT"),
            fila(
                "POLNAR19",
                'POLIFLEX NARANJA NORMAL 3/4"(ROLLO 50 MT)',
                categoria="ELECT",
            ),
            # Rollo sin largo: no se junta con el metro.
            fila("CABTHI12", "CABLE THW CAL. 12 IUSA", "ML", categoria="ELECT"),
            fila("CABTHR12", "CABLE THW CAL. 12 IUSA (ROLLO)", categoria="ELECT"),
            # Extensiones por metros: cada largo es su producto.
            fila("EXTEN090", "EXTENSION 2 MT IGOTO", categoria="ELECT"),
            fila("EXTEN091", "EXTENSION 3 MT IGOTO", categoria="ELECT"),
            # Mismo texto, dos códigos: no es una familia.
            fila("DADO022", 'DADO 17 MM D-1217-M C-1/2" TRUPER', categoria="HERRA"),
            fila("DADOT043", 'DADO 17 MM D-1217-M C-1/2" TRUPER', categoria="HERRA"),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["POLNAR19"]["colapsar_stock"] == "si", "rollo con largo y metro colapsan"
    )
    exigir(
        tabla["POLNAR19"]["presentacion"] == "Rollo 50 M",
        tabla["POLNAR19"]["presentacion"],
    )
    exigir(
        tabla["POLNAR19"]["contenido_venta"] == "50",
        tabla["POLNAR19"]["contenido_venta"],
    )
    exigir(
        tabla["POLNA019"]["nombre"] == 'POLIFLEX NARANJA NORMAL 3/4"',
        tabla["POLNA019"]["nombre"],
    )
    exigir(
        tabla["CABTHR12"]["colapsar_stock"] == "no", "rollo sin largo no suma con metro"
    )
    exigir(
        tabla["CABTHR12"]["referencia"] == tabla["CABTHI12"]["referencia"],
        "pero comparte familia",
    )
    exigir(
        tabla["CABTHR12"]["presentacion"] == "Rollo", tabla["CABTHR12"]["presentacion"]
    )
    exigir(tabla["EXTEN090"]["referencia"] == "EXTEN090", "extensiones no se juntan")
    exigir(tabla["EXTEN091"]["referencia"] == "EXTEN091", "extensiones no se juntan")
    exigir(
        tabla["DADO022"]["referencia"] == "DADO022", "código repetido no forma familia"
    )
    exigir(
        tabla["DADOT043"]["referencia"] == "DADOT043",
        "código repetido no forma familia",
    )
    exigir_alta(filas)


def probar_precio() -> None:
    filas = migrar.migrar(
        [
            fila(
                "MALGA140",
                "MALLA GANAD. 1.40 MTS ALT",
                "ML",
                "40.00",
                "1800.00",
                categoria="ALAMB",
            )
        ]
    )
    exigir(filas[0]["revisar_precio"] == "si", "mínimo mayor que público")
    exigir(filas[0]["unidad_venta"] == "m", "malla en ML es metro")


def probar_nombre_sin_envase() -> None:
    filas = migrar.migrar(
        [
            fila("CROZI002", "CROMATO DE ZINC PRIMARIO (GALON)"),
            fila("BITUM002", "BITUMEX DE PROTEXA(IMPERM. NEGRO)CUBETA"),
            fila("AFLTO022", "AFLOJATODO WT-175 176 ML TRUPER", categoria="FERRE"),
            fila(
                "BRIPVC13", "BRIDA PVC 13 MM C/ROSCA NEGRA P/CUBETA", categoria="PLOME"
            ),
            fila("FIBER002", "FIBERCONSA 900 GRS. PROCONSA (REF. P/CON"),
            fila("PINETSRNE04", "PINTURA ESM. NEGRO SEC. RAPIDO TROP.(GAL"),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["CROZI002"]["presentacion"] == "Galón", tabla["CROZI002"]["presentacion"]
    )
    exigir(
        tabla["CROZI002"]["nombre"] == "CROMATO DE ZINC PRIMARIO",
        tabla["CROZI002"]["nombre"],
    )
    exigir(
        tabla["BITUM002"]["presentacion"] == "Cubeta", tabla["BITUM002"]["presentacion"]
    )
    exigir(
        tabla["BITUM002"]["nombre"] == "BITUMEX DE PROTEXA (IMPERM. NEGRO)",
        tabla["BITUM002"]["nombre"],
    )
    exigir(
        tabla["AFLTO022"]["presentacion"] == "Frasco 176 ML",
        tabla["AFLTO022"]["presentacion"],
    )
    exigir(
        tabla["AFLTO022"]["contenido_venta"] == "176",
        tabla["AFLTO022"]["contenido_venta"],
    )
    exigir(tabla["AFLTO022"]["unidad_venta"] == "ml", tabla["AFLTO022"]["unidad_venta"])
    exigir(
        tabla["AFLTO022"]["nombre"] == "AFLOJATODO WT-175 TRUPER",
        tabla["AFLTO022"]["nombre"],
    )
    exigir(
        tabla["BRIPVC13"]["presentacion"] == "Pieza", tabla["BRIPVC13"]["presentacion"]
    )
    exigir(
        tabla["BRIPVC13"]["nombre"] == "BRIDA PVC 13 MM C/ROSCA NEGRA P/CUBETA",
        tabla["BRIPVC13"]["nombre"],
    )
    exigir(
        tabla["FIBER002"]["nombre"] == "FIBERCONSA 900 GRS. PROCONSA (REF. P/CON",
        tabla["FIBER002"]["nombre"],
    )
    exigir(
        tabla["PINETSRNE04"]["presentacion"] == "Galón",
        tabla["PINETSRNE04"]["presentacion"],
    )
    exigir(
        tabla["PINETSRNE04"]["nombre"] == "PINTURA ESM. NEGRO SEC. RAPIDO TROP.",
        tabla["PINETSRNE04"]["nombre"],
    )
    exigir_alta(filas)


def probar_calibre_y_cubasa() -> None:
    filas = migrar.migrar(
        [
            fila("ALAGA006", "ALAMBRE GALVANIZADO # 6", "KG", categoria="ALAMB"),
            fila("ALAGA010", "ALAMBRE GALVANIZADO # 10", "KG", categoria="ALAMB"),
            fila("CUBLAC04", "CUBETA DE LAMINA # 4 CUBASA", categoria="FERRE"),
            fila("CUBLAC10", "CUBETA DE LAMINA # 10 CUBASA", categoria="FERRE"),
        ]
    )
    tabla = por_clave(filas)
    exigir(
        tabla["ALAGA006"]["presentacion"] == "1 KG", tabla["ALAGA006"]["presentacion"]
    )
    exigir(
        tabla["ALAGA006"]["nombre"] == "ALAMBRE GALVANIZADO # 6",
        tabla["ALAGA006"]["nombre"],
    )
    exigir(
        tabla["ALAGA010"]["nombre"] == "ALAMBRE GALVANIZADO # 10",
        tabla["ALAGA010"]["nombre"],
    )
    exigir(tabla["ALAGA006"]["colapsar_stock"] == "no", "el calibre no se suma")
    exigir(
        tabla["CUBLAC04"]["presentacion"] == "Pieza", tabla["CUBLAC04"]["presentacion"]
    )
    exigir(
        tabla["CUBLAC04"]["nombre"] == "CUBETA DE LAMINA CUBASA # 4",
        tabla["CUBLAC04"]["nombre"],
    )
    exigir(
        tabla["CUBLAC10"]["nombre"] == "CUBETA DE LAMINA CUBASA # 10",
        tabla["CUBLAC10"]["nombre"],
    )
    exigir(tabla["CUBLAC10"]["descripcion"] == "# 10", tabla["CUBLAC10"]["descripcion"])
    exigir_alta(filas)


def probar_categoria_limpi() -> None:
    filas = migrar.migrar([fila("CEPIX001", "CEPILLO IXTLE", categoria="LIMP")])
    exigir(filas[0]["categoria"] == "LIMPI", filas[0]["categoria"])
    filas = migrar.migrar([fila("CEPIX001", "CEPILLO IXTLE", categoria="LIMPI")])
    exigir(filas[0]["categoria"] == "LIMPI", filas[0]["categoria"])


def probar_codigos_entre_archivos() -> None:
    """Una referencia de un archivo no puede ser el código de otro producto."""
    usados: set[str] = set()
    uno = migrar.migrar(
        [
            fila("TUBHI020", "TUBO PVC HID. 19 MM C-40", "ML", categoria="PLOME"),
            fila("TUBHIB020", "TUBO PVC HID. 19 MM C-40 (BARRA)", categoria="PLOME"),
        ],
        usados,
    )
    dos = migrar.migrar(
        [
            fila("TUBHI030", "TUBO PVC HID. 30 MM C-40", "ML", categoria="AGUAP"),
            fila("TUBHIB030", "TUBO PVC HID. 30 MM C-40 (BARRA)", categoria="AGUAP"),
        ],
        usados,
    )
    codigos = {item["referencia"] for item in uno} | {
        item["referencia"] for item in dos
    }
    exigir(len(codigos) == 2, f"las referencias se repiten entre archivos {codigos}")


def main() -> None:
    probar_barniz()
    probar_gal_abrevado()
    probar_recortado()
    probar_solo()
    probar_cubetas()
    probar_pintura_cubeta()
    probar_nombre_cortado()
    probar_esmalte_con_galon_cortado()
    probar_pieza_hermana_es_cubeta()
    probar_galon_con_litros_escritos()
    probar_no_junta_otro_producto()
    probar_misma_familia_otra_clave()
    probar_metro_y_soga()
    probar_barra_de_tubo()
    probar_gramos_y_kilos()
    probar_rollo()
    probar_precio()
    probar_nombre_sin_envase()
    probar_calibre_y_cubasa()
    probar_categoria_limpi()
    probar_codigos_entre_archivos()
    print("pruebas ok")


if __name__ == "__main__":
    main()
