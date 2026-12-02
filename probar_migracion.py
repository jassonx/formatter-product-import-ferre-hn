#!/usr/bin/env python3
"""Comprueba los casos que el documento de migración deja cerrados."""

from __future__ import annotations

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
    exigir(claves == ["BARDCA01", "BARDCA02", "BARDCA03", "BARDCA04"], f"orden {claves}")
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
    exigir(filas[3]["contenido_venta"] == "19", filas[3]["contenido_venta"])
    exigir(all(item["presentacion_compra"] == "Galón" for item in filas), "compra galón")
    exigir(filas[0]["contenido_compra"] == "19", "compra 19 litros")


def probar_gal_abrevado() -> None:
    filas = migrar.migrar(
        [
            fila("BARDTR03", "BARNIZ TRANSPARENTE MARINO DECORLUX", "LT"),
            fila("BARDTR04", "BARNIZ TRANSPARENTE MARINO DECORLUX(GAL)"),
        ]
    )
    exigir(all(item["colapsar_stock"] == "si" for item in filas), "(GAL) cuenta como galón")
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
    exigir(all(item["colapsar_stock"] == "si" for item in filas), "esmalte recortado colapsa")


def probar_solo() -> None:
    filas = migrar.migrar([fila("BARDMA01", "BARNIZ MAPLE DECORLUX 250 ML")])
    exigir(filas[0]["referencia"] == "BARDMA01", "sin hermanos la referencia es la clave")
    exigir(filas[0]["colapsar_stock"] == "no", "un solo envase no colapsa")
    exigir(filas[0]["unidad_venta"] == "ml", filas[0]["unidad_venta"])


def probar_cubetas() -> None:
    filas = migrar.migrar(
        [
            fila("CUBLAC10", "CUBETA DE LAMINA # 10 CUBASA", categoria="FERRE"),
            fila("CUBLAC020", "CUBETA DE LAMINA # 20 CUBASA", categoria="FERRE"),
            fila("CUBLAC11", "CUBETA LAMINA # 10 CUBASA LN", categoria="FERRE"),
            fila("CUBLAC005", "CUBETA DE LAMINA Nª 5 CUBASA LINEA NUEVA", categoria="FERRE"),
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
    exigir(tabla["CUBLAC10"]["referencia"] == "CUB-CUBASA", tabla["CUBLAC10"]["referencia"])
    exigir(tabla["CUBLAC020"]["referencia"] == "CUB-CUBASA", "sufijo de 3 dígitos sigue en Cubasa")
    exigir(tabla["CUBLAC10"]["descripcion"] == "# 10", tabla["CUBLAC10"]["descripcion"])
    exigir(tabla["CUBLAC10"]["presentacion_compra"] == "# 20", "la compra es el número mayor")
    exigir(tabla["CUBLAC10"]["colapsar_stock"] == "no", "la cubeta no suma stock")
    exigir(tabla["CUBLAC11"]["referencia"] == "CUB-CUBASA-LN", "linea nueva aparte")
    exigir(tabla["CUBLAC005"]["referencia"] == "CUB-CUBASA-LN", tabla["CUBLAC005"]["referencia"])
    exigir(tabla["CUBPL011"]["referencia"] == "CUB-ECONOMICA", "economica de CUBPL")
    exigir(tabla["CUBPLE14"]["referencia"] == "CUB-ECONOMICA", "economica de CUBPLE")
    exigir(tabla["CUBPL032"]["referencia"] == "CUB-CUPLASA", "Cuplasa no se mezcla")
    for clave in ("CUBPL101", "CUBBO001", "TAPCU001", "CUBET010"):
        exigir(tabla[clave]["referencia"] == clave, f"{clave} se queda solo")


def probar_pintura_cubeta() -> None:
    filas = migrar.migrar(
        [
            fila("PINDAZ01", "PINTURA VIN. DECORFLEX AZUL CIELO(CUBETA)"),
            fila("PINDAZ02", "PINTURA VIN. DECORFLEX AZUL CIELO(GALON)"),
        ]
    )
    exigir(all(item["referencia"] == "PINDAZ" for item in filas), "cubeta y galón comparten referencia")
    exigir(all(item["colapsar_stock"] == "no" for item in filas), "la cubeta no trae litros")
    descripciones = {item["clave"]: item["descripcion"] for item in filas}
    exigir(descripciones["PINDAZ01"] == "Cubeta", descripciones["PINDAZ01"])
    exigir(descripciones["PINDAZ02"] == "Galón", descripciones["PINDAZ02"])


def probar_no_junta_otro_producto() -> None:
    filas = migrar.migrar(
        [
            fila("ACELU004", "ACEITE LUBRICANTE 3 EN 1,30 ML", categoria="FERRE"),
            fila("ACELU003", "ACEITE LUBRICANTE 3 EN 1,90 ML PLASTICO", categoria="FERRE"),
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
    exigir(tabla["ACELU004"]["contenido_venta"] == "30", "la coma de 1,30 ML no es decimal")
    exigir(tabla["ACELU003"]["contenido_venta"] == "90", tabla["ACELU003"]["contenido_venta"])
    exigir(tabla["PEGCPV125"]["referencia"] == "PEGCPV", tabla["PEGCPV125"]["referencia"])
    exigir(tabla["PEGCPV237"]["referencia"] == "PEGCPV237", "Oatey no entra con Tangit")
    exigir(tabla["GARRAP15"]["referencia"] == "GARRAP15", "garrafa usada no se junta")
    exigir(tabla["GARRAP20"]["referencia"] == "GARRAP20", "cada litro de garrafa sigue solo")
    exigir(tabla["ABRHI5014"]["referencia"] == "ABRHI5014", "la medida del código no se agrupa")


def probar_metro_y_soga() -> None:
    filas = migrar.migrar(
        [
            fila("TUBHI074", "TUBO PVC HID. 3 ANGER RD-41", "ML", categoria="AGUAP"),
            fila("SOGPLA13", "SOGA PLANA SEDA 13 MM AZUL MEZCLILLA", "KG", categoria="FERRE"),
            fila("SOGPLA14", "SOGA PLANA SEDA 13 MM AZUL MEZCLILLA", "ML", categoria="FERRE"),
        ]
    )
    tabla = por_clave(filas)
    exigir(tabla["TUBHI074"]["unidad_venta"] == "m", "ML de almacén es metro")
    exigir(tabla["TUBHI074"]["contenido_venta"] == "1", tabla["TUBHI074"]["contenido_venta"])
    exigir(tabla["SOGPLA13"]["referencia"] == "SOGPLA", "soga comparte referencia")
    exigir(tabla["SOGPLA14"]["referencia"] == "SOGPLA", tabla["SOGPLA14"]["referencia"])
    exigir(tabla["SOGPLA13"]["colapsar_stock"] == "no", "kilo y metro no suman")
    exigir(tabla["SOGPLA13"]["unidad_venta"] == "kg", tabla["SOGPLA13"]["unidad_venta"])
    exigir(tabla["SOGPLA14"]["unidad_venta"] == "m", tabla["SOGPLA14"]["unidad_venta"])


def probar_precio() -> None:
    filas = migrar.migrar(
        [fila("MALGA140", "MALLA GANAD. 1.40 MTS ALT", "ML", "40.00", "1800.00", categoria="ALAMB")]
    )
    exigir(filas[0]["revisar_precio"] == "si", "mínimo mayor que público")
    exigir(filas[0]["unidad_venta"] == "m", "malla en ML es metro")


def probar_nombre_sin_envase() -> None:
    filas = migrar.migrar(
        [
            fila("CROZI002", "CROMATO DE ZINC PRIMARIO (GALON)"),
            fila("BITUM002", "BITUMEX DE PROTEXA(IMPERM. NEGRO)CUBETA"),
            fila("AFLTO022", "AFLOJATODO WT-175 176 ML TRUPER", categoria="FERRE"),
            fila("BRIPVC13", "BRIDA PVC 13 MM C/ROSCA NEGRA P/CUBETA", categoria="PLOME"),
            fila("FIBER002", "FIBERCONSA 900 GRS. PROCONSA (REF. P/CON"),
            fila("PINETSRNE04", "PINTURA ESM. NEGRO SEC. RAPIDO TROP.(GAL"),
        ]
    )
    tabla = por_clave(filas)
    exigir(tabla["CROZI002"]["presentacion"] == "Galón", tabla["CROZI002"]["presentacion"])
    exigir(tabla["CROZI002"]["nombre"] == "CROMATO DE ZINC PRIMARIO", tabla["CROZI002"]["nombre"])
    exigir(tabla["BITUM002"]["presentacion"] == "Cubeta", tabla["BITUM002"]["presentacion"])
    exigir(
        tabla["BITUM002"]["nombre"] == "BITUMEX DE PROTEXA (IMPERM. NEGRO)",
        tabla["BITUM002"]["nombre"],
    )
    exigir(tabla["AFLTO022"]["presentacion"] == "Frasco 176 ML", tabla["AFLTO022"]["presentacion"])
    exigir(tabla["AFLTO022"]["contenido_venta"] == "176", tabla["AFLTO022"]["contenido_venta"])
    exigir(tabla["AFLTO022"]["unidad_venta"] == "ml", tabla["AFLTO022"]["unidad_venta"])
    exigir(
        tabla["AFLTO022"]["nombre"] == "AFLOJATODO WT-175 TRUPER",
        tabla["AFLTO022"]["nombre"],
    )
    exigir(tabla["BRIPVC13"]["presentacion"] == "Pieza", tabla["BRIPVC13"]["presentacion"])
    exigir(
        tabla["BRIPVC13"]["nombre"] == "BRIDA PVC 13 MM C/ROSCA NEGRA P/CUBETA",
        tabla["BRIPVC13"]["nombre"],
    )
    exigir(
        tabla["FIBER002"]["nombre"] == "FIBERCONSA 900 GRS. PROCONSA (REF. P/CON",
        tabla["FIBER002"]["nombre"],
    )
    exigir(tabla["PINETSRNE04"]["presentacion"] == "Galón", tabla["PINETSRNE04"]["presentacion"])
    exigir(
        tabla["PINETSRNE04"]["nombre"] == "PINTURA ESM. NEGRO SEC. RAPIDO TROP.",
        tabla["PINETSRNE04"]["nombre"],
    )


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
    exigir(tabla["ALAGA006"]["presentacion"] == "1 KG", tabla["ALAGA006"]["presentacion"])
    exigir(tabla["ALAGA006"]["nombre"] == "ALAMBRE GALVANIZADO # 6", tabla["ALAGA006"]["nombre"])
    exigir(tabla["ALAGA010"]["nombre"] == "ALAMBRE GALVANIZADO # 10", tabla["ALAGA010"]["nombre"])
    exigir(tabla["ALAGA006"]["colapsar_stock"] == "no", "el calibre no se suma")
    exigir(tabla["CUBLAC04"]["presentacion"] == "Pieza", tabla["CUBLAC04"]["presentacion"])
    exigir(
        tabla["CUBLAC04"]["nombre"] == "CUBETA DE LAMINA CUBASA # 4",
        tabla["CUBLAC04"]["nombre"],
    )
    exigir(
        tabla["CUBLAC10"]["nombre"] == "CUBETA DE LAMINA CUBASA # 10",
        tabla["CUBLAC10"]["nombre"],
    )
    exigir(tabla["CUBLAC10"]["descripcion"] == "# 10", tabla["CUBLAC10"]["descripcion"])


def probar_categoria_limpi() -> None:
    filas = migrar.migrar(
        [fila("CEPIX001", "CEPILLO IXTLE", categoria="LIMP")]
    )
    exigir(filas[0]["categoria"] == "LIMPI", filas[0]["categoria"])
    filas = migrar.migrar(
        [fila("CEPIX001", "CEPILLO IXTLE", categoria="LIMPI")]
    )
    exigir(filas[0]["categoria"] == "LIMPI", filas[0]["categoria"])


def main() -> None:
    probar_barniz()
    probar_gal_abrevado()
    probar_recortado()
    probar_solo()
    probar_cubetas()
    probar_pintura_cubeta()
    probar_no_junta_otro_producto()
    probar_metro_y_soga()
    probar_precio()
    probar_nombre_sin_envase()
    probar_calibre_y_cubasa()
    probar_categoria_limpi()
    print("pruebas ok")


if __name__ == "__main__":
    main()
