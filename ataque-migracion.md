# Cómo atacar la migración

El script `migrar_catalogo.py` ya aplica la misma forma a los once catálogos. Este documento dice qué hace con cada bloqueo y qué queda para el importador o para una lista de sinónimos.

No sube nada a la API. Lee el CSV de `formatear_lista.py` y escribe `migracion/{CATEGORIA}.csv`.

## Qué hace el importador con cada fila

| `colapsar_stock` | Producto en el sistema | Existencia |
| --- | --- | --- |
| `si` | Uno solo. Su clave es `referencia` (por ejemplo `BARDCA`). Cada fila es una unidad de venta y conserva la clave vieja en `clave`. El nombre de esa unidad es `presentacion` (`Frasco 250 ML`, `Galón`). | Se convierte a la unidad base y se suma. |
| `no` | Uno por `clave`. Su unidad de venta también se llama como `presentacion` (`Pieza`, `1 KG`, `Metro`). | Se queda en esa clave. La `referencia` no se usa como clave de producto. |

`nombre` ya no repite el envase que dice `presentacion`. `CROMATO DE ZINC PRIMARIO (GALON)` queda como nombre `CROMATO DE ZINC PRIMARIO` y presentación `Galón`. `176 ML` sale del aflojatodo y la unidad se llama `Frasco 176 ML`. `P/CUBETA` y un paréntesis cortado que no es envase, como `(REF. P/CON`, se quedan. En el calibre y la cubeta por número, el `#` entra al nombre (`ALAMBRE GALVANIZADO # 6`, `CUBETA DE LAMINA CUBASA # 4`) y la presentación es `1 KG` o `Pieza`.

Si se importa una familia con `colapsar_stock = no` como un solo producto, las presentaciones de 1 pieza chocan: el sistema rechaza dos unidades de venta con el mismo descuento.

`revisar_precio = si` significa que el mínimo es mayor que el público. Hay 47 filas así (por ejemplo `MALGA140`, público 40 y mínimo 1,800). Esas filas salen en el CSV y el importador las detiene hasta corregir el precio.

Código de proveedor, última compra, código de barras, clave SAT, unidad SAT y stock mínimo no vienen en el listado. Esos campos se capturan en el sistema.

La categoría en el CSV de migración es el código de ferre-hn: `PINTU`, `FERRE`, `PLOME`, `ELECT`, `CERRA`, `HERRA`, `LIMPI`, `TORNI`, `BOMBA`, `ALAMB`, `AGUAP`. El archivo fuente de limpieza se llama `LIMP.csv` y se normaliza a `LIMPI`.

Un galón de este catálogo son 19 litros. El sistema guarda ese stock en mililitros (19 L = 19,000 ml). El 19 no viene en el CSV: es regla del negocio. El envase de `N ML` se etiqueta `Frasco N ML`.

## Envase con medida

Señal: mismas letras de clave, y al quitar galón, `(GAL)`, cubeta y `N ML` el nombre queda igual. Cada fila tiene una cantidad distinta de la misma dimensión.

Ejemplos que ya salen con `colapsar_stock = si`:

- Barniz `BARDCA`, `BARDMA`, `BARDNO`, `BARDRC`, `BARDRO`: frasco 250 ml, frasco 500 ml, litro, galón. La compra es el galón, 19 litros.
- Esmaltes y primarios de PINTU con el mismo patrón (`PINETBL`, `PINETAL`, `PINETPG`, y los que el nombre trae cortado: `TROP`, `TROPI`, `TROPILUX`).
- Pegamento Tangit de CPVC y de PVC, resanador, silicón, aceite 3 en 1, Sika Boom, atomizador cónico y atomizador gusano.

La coma de `3 EN 1,30 ML` separa la frase del tamaño: son 30 ml. El decimal sí lleva punto (`82.8 ML`).

`(GAL)` cuenta como galón, igual que `(GALON)`.

Ataque que sigue a mano: el nombre abreviado no alcanza a ser el mismo texto.

- `BARDTR01`/`02` dicen `TRANSP.` y `BARDTR03`/`04` dicen `TRANSPARENTE`. Quedan dos productos, cada uno con su stock junto por dentro.
- El galón de secado rápido (`PINETSRBL04`, `PINETSRNE04`) dice `PINT.` y `SEC.` y se queda solo. El litro y los frascos de ese esmalte sí se juntan.
- `ATOMI016` (gusano 500 ml transparente) no entra con el gusano liso: la palabra `TRANSP.` lo deja fuera.
- Aflojatodo `WT-175` y espuma `ESEX-300` repiten el tamaño en el código del fabricante. Cada bote sigue siendo su producto.

## Cubeta de ferretería

Señal: la descripción dice `CUBETA` y trae `#` o `Nª`. La familia es la marca, no el prefijo `CUBPL` entero.

| Referencia | Qué junta | Compra (el número mayor) |
| --- | --- | --- |
| `CUB-CUBASA` | Lámina Cubasa, 11 tallas del #4 al #22, incluidos `CUBLAC10` y `CUBLAC020` | # 22 |
| `CUB-CUBASA-LN` | Línea nueva y las que dicen `LN` | # 10 |
| `CUB-IDEAL` | Lámina Ideal | # 18 |
| `CUB-OMEGA` | Lámina Omega | # 16 |
| `CUB-CUPLASA` | Plástico Cuplasa | # 20 |
| `CUB-ECONOMICA` | Económica, venga de `CUBPL` o de `CUBPLE` | # 20 |
| `CUB-PYMSA` | Pymsa | # 20 |

`colapsar_stock = no`. La descripción de cada fila es el número (`# 10`, `Nª 5`). Unidad pieza, contenido 1. El número no se convierte a litros.

Se quedan solos, con su propia clave:

- Una sola talla: Silka, Ondulado y Uvas.
- Usados: `CUBPL101` (10 LTS), `CUBPL100` (19 LTS) y `CUBET010` (cubetón 50 LTS).
- `CUBBO001` es cubrebocas.
- `TAPCU001` es tapa.

## Cubeta escrita en pintura

Señal: la descripción dice `CUBETA` o `(CUB)` y hay otra clave del mismo prefijo cuyo nombre, ya sin esa palabra y sin el galón, es el mismo. Ejemplo: `PINDAZ01` cubeta y `PINDAZ02` galón de Decorflex azul cielo.

Comparten referencia. La cubeta se llama `Cubeta` y el galón `Galón`. `colapsar_stock = no`, porque el CSV no dice cuántos litros trae la cubeta. No se usa el 19 del galón para rellenar la cubeta.

`BITUM` no entra: una fila dice `IMPERMEAB` y la otra `IMPERM`. Lo mismo `RESIKOM` / `RESIKON`. Hace falta una lista de abreviaturas, no otra regla automática.

`IMPFI` tampoco se junta entero: Cover Plus, Impercool 5 años, Impercool 7 años e Impac son productos distintos que comparten prefijo.

## Calibre o número

Señal: todas las claves del prefijo traen `#` o `Nª`, al quitar ese número el nombre queda igual y la unidad de almacén es la misma.

Ejemplos: alambre galvanizado #6 a #18 (kilo), lija de agua, anzuelo, tina de lámina, aguja arriera, aldaba solo cuando el resto del texto coincide.

`colapsar_stock = no`. Cada número es su producto. La descripción queda en el número. En el alambre la unidad de venta sigue siendo el kilo, contenido 1: el #10 y el #16 no se suman en el mismo kilo.

Si el texto también cambia (aldaba #4 de 100 mm y #5 de 125 mm), no hay familia. Cada clave sigue sola. El número de la clave de una abrazadera (`ABRHI5014`, 50×13 mm) o de un codo (`CODHI9201`) es la medida del producto, no una presentación. Esas claves no se agrupan.

## Litro escrito y unidad PZ

Tambor, garrafa, tinaco, cubeta usada y atomizador `1 LT` con unidad `PZ` siguen siendo una clave por producto. El litro del nombre describe el envase vacío o el tamaño, y el almacén cuenta piezas. No se pasan a mililitros.

## ML es metro lineal

En estos catálogos la unidad de almacén `ML` es metro (tubo, malla, cable, soga, poliducto). Ninguna de esas 338 filas trae `250 ML` en el texto. El mililitro del envase va escrito en la descripción y la unidad de almacén es `PZ` o `LT`.

El script pone unidad `m` y contenido 1. En el sistema nuevo el metro se guarda en centímetros: el importador multiplica la existencia por 100.

Cuando el mismo tubo está en metro y en barra (`TUBHIB75` / `TUBHIB76`), o la misma soga en kilo y en metro (`SOGPLA13` / `SOGPLA14`), comparten referencia y `colapsar_stock = no`. Son dos productos.

## Empaque

`RO`, `PQ`, `PR`, `JG`, `ST`, `CA`, `CJ`, `KT`, `BR` y `BO` no existen en el sistema nuevo. Salen como pieza, contenido 1. `presentacion` dice Rollo, Paquete, Par, Juego, Set, Caja, Kit, Barra, Bote.

Si el nombre coincide con la pieza suelta (taquete en bote y en pieza, cable en rollo y en metro), comparten referencia y `colapsar_stock = no`.

## Lo que no se toca

- Tres filas sin unidad, existencia 0: `MATPR004`, `DISDIP370`, `YEEPV026`. Salen como pieza.
- Claves que no terminan en dígito: los cinchos `CINCHV1811Z` (el color va en la letra) y `BUZON001.`. Cada una es su producto.
- Precio público en cero: en estos CSV ya formateados no hay. Un cero sí se conservaría.

## Cómo volver a generarlo

```bash
python migrar_catalogo.py formateado/PINTU-formateado.csv -o migracion
python probar_migracion.py
```

`probar_migracion.py` cubre barniz, `(GAL)`, nombre cortado, cubeta por marca, cubeta de pintura, aceite mor aparte de 3 en 1, Tangit aparte de Oatey, garrafa, abrazadera, metro y soga, y el precio invertido.
