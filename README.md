# Lista de precios FERRE

El reporte original es un listado de ancho fijo, repetido en cada página, que Excel guardó como CSV. Este proyecto lo deja en una tabla con los productos que traen descripción.

## Columnas

| Columna          | Contenido                                                                                                      |
| ---------------- | -------------------------------------------------------------------------------------------------------------- |
| Producto         | Código                                                                                                         |
| Codigo proveedor | Código numérico con el que empieza la descripción, si lo hay (`100173`). Si no hay, queda vacío                |
| Descripcion      | Descripción del producto, ya sin ese código                                                                    |
| Un Ctrl. alm.    | Unidad (`PZ`, `KG`, `ML`, `RO`, `PQ`, `ST`, `PR`, `JG`)                                                        |
| Ult.comp.        | Fecha de la última compra, como viene en el reporte (`19/Jun/23`)                                              |
| Existencias      | Existencia                                                                                                     |
| Precio publico   | Precio público                                                                                                 |
| Precio minimo    | Precio mínimo                                                                                                  |
| categoria        | Nombre del archivo de entrada, sin extensión y en mayúsculas. `PLOMERIA.csv` llena esta columna con `PLOMERIA` |

Se quitó el encabezado de cada página: empresa, fecha, número de página, título «Lista de precios», el orden, la línea de producto y las líneas de guiones. También se quitó la nota final y el total impreso.

Cuando la descripción empieza con un código numérico, ese código pasa a `Codigo proveedor` y sale de la descripción. Por ejemplo, `100173 GANCHO GA-MA-N P/MANGUER JARD TRU` queda como código `100173` y descripción `GANCHO GA-MA-N P/MANGUER JARD TRU`. Un texto como `1/2 TAMBOR DE LAMINA CON ASAS` se queda completo en la descripción, porque `1/2` no es un código.

Si después de eso la descripción queda vacía, el renglón se omite. Unidad, fecha de última compra, existencias y precios pueden venir vacíos: la celda queda en blanco. Un cero sí se conserva, porque es un dato.

## Archivos

- `datos/FERRE.csv` — reporte de ejemplo, tal como se exportó
- `formateado/FERRE-formateado.csv` — tabla en CSV (UTF-8 con BOM)
- `formateado/FERRE-formateado.xlsx` — la misma tabla en Excel, con filtro y encabezado fijo

El nombre de la salida es el de la categoría. Un archivo llamado `PLOMERIA.csv` produce `formateado/PLOMERIA-formateado.csv` y `formateado/PLOMERIA-formateado.xlsx`. Si el export se llama `FERRE.XLS_-_FERRE.XLS_3d0a.csv`, la categoría sigue siendo `FERRE`.

Los precios quedan como número con dos decimales, sin separador de miles. En el Excel se muestran con formato `#,##0.00`.

Cuatro caracteres del reporte original estaban cambiados por la página de códigos del sistema (CP850 leída como Latin-1). En la tabla ya dicen lo que son: `Ñ`, `º`, `ª` y `°` (por ejemplo `PIÑATA`, `Nº`, `Nª`, `N°`).

## Cómo volver a generarla

En la carpeta del proyecto, con Python 3.10 o posterior. En Mac, `pip` a veces no existe como comando; se usa el de un entorno virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python formatear_lista.py
```

En Windows, el entorno se activa con `.venv\Scripts\activate`.

Otra ruta de entrada, ya con el entorno activado:

```bash
python formatear_lista.py PLOMERIA.csv -o formateado
```

Eso crea `formateado/PLOMERIA-formateado.csv` y `formateado/PLOMERIA-formateado.xlsx`, con `PLOMERIA` en la columna categoria.

## Migrar al inventario

`migrar_catalogo.py` lee ese CSV ya formateado. No importa nada a la API. Arma otro CSV con una fila por presentación de venta.

Cuando varios códigos comparten la raíz y la medida (`BARDCA01`, `BARDCA02`, `BARDCA03`, `BARDCA04`), salen con la misma `referencia`. La descripción queda solo con la presentación (`Frasco 250 ML`, `Litro`, `Galón`). La compra es la presentación más grande. Un galón cuenta como 19 litros.

```bash
python migrar_catalogo.py formateado/PINTU-formateado.csv -o migracion
```

Eso escribe `migracion/PINTU-formateado.csv`. Un código sin hermanos se queda solo: su referencia es su propia clave.
