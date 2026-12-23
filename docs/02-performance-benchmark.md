> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.07 — Benchmark de `Dynamic Sales Rank`

Fecha: 2026-12-22 · Modelo abierto en Power BI Desktop (CommercialAnalytics).

## Decisión
La optimización de la Activity 2.06 no aporta una mejora medible. Se restauró la definición original.

## Metodología
- Script: `report-tools/rank-benchmark.ps1 -Port <puerto de la instancia local>` (usa las librerías de DAX Studio).
- Medidas temporales con `DEFINE MEASURE`; el modelo no se modifica para medir.
- Contexto: categoría `bed_bath_table`, 2018-01-01 a 2018-08-31, sin filtro de moneda (BRL). 1.938 productos.
- Antes de cada ejecución: `ClearCache` y `EVALUATE ROW("x", 1)`.
- Orden alternado original/optimizada, 5 pares por tanda; se descarta el primero.
- Métricas de una traza temporal del motor (`QueryEnd`, `VertiPaqSEQueryEnd`, `VertiPaqSEQueryCacheMatch`), eliminada al terminar.
- FE = Total − SE. SE = suma de las duraciones de las lecturas VertiPaq (no es el tiempo paralelo neto de DAX Studio).

## Ejecuciones (ms)
La tanda A registró Total y CPU, pero no SE (filtro erróneo del subtipo de evento en el script, corregido en la tanda B).

| Par | A Total orig. | A Total optim. | B Total orig. | B FE / SE orig. | B Total optim. | B FE / SE optim. |
|---|---|---|---|---|---|---|
| 1 (descartado) | 4547 | 4930 | 5672 | 5667 / 5 | 6650 | 6639 / 11 |
| 2 | 4595 | 4571 | 6007 | 5998 / 9 | 6671 | 6661 / 10 |
| 3 | 5502 | 4837 | 6057 | 6048 / 9 | 6249 | 6216 / 33 |
| 4 | 4926 | 5419 | 5310 | 5299 / 11 | 5150 | 5141 / 9 |
| 5 | 4500 | 4533 | 5608 | 5602 / 6 | 7710 | 7643 / 67 |

Tanda B: 9 consultas SE por ejecución (7 lecturas y 2 lotes) y 3 aciertos de caché.

## Estadística (pares 2–5)
| Tanda | Variante | Total mediana | Mín. | Máx. | FE mediana | SE mediana | CPU mediana |
|---|---|---|---|---|---|---|---|
| A | Original | 4760,5 | 4500 | 5502 | — | — | 3609,5 |
| A | Optimizada | 4704 | 4533 | 5419 | — | — | 3648,5 |
| B | Original | 5807,5 | 5310 | 6057 | 5800 | 9 | 4187,5 |
| B | Optimizada | 6460 | 5150 | 7710 | 6438,5 | 21,5 | 4265,5 |
| A + B | Original | 5406 | 4500 | 6057 | — | — | — |
| A + B | Optimizada | 5284,5 | 4533 | 7710 | — | — | — |

Diferencia de la optimizada: −1,2 % (A), +11,2 % (B), −2,2 % (A + B). Más rápida en 3 de 8 pares.

Medición manual previa en DAX Studio (una ejecución por variante): original 8307 (FE 8298, SE 9), optimizada 7901 (FE 7895, SE 6), 9 consultas SE y 77,8 % de caché. El −4,89 % queda dentro de la variación observada.

## Equivalencia funcional
| Validación | Filas | Diferencias |
|---|---|---|
| Benchmark, 1.938 productos, BRL | 1.938 | 0 |
| Benchmark, 1.938 productos, USD | 1.938 | 0 |
| Tras restaurar, BRL, productos de todas las categorías (hasta 2018-08-31) | 32.951 | 0 |
| Tras restaurar, BRL, subtotales de categoría | 74 | 0 |
| Tras restaurar, USD, productos | 32.951 | 0 |
| Tras restaurar, USD, subtotales de categoría | 74 | 0 |
| `bed_bath_table` (USD) frente a un ranking calculado aparte | 3.029 | 0 |

El total general queda en blanco en ambas monedas. Las 74 categorías incluyen el grupo sin nombre de categoría.

## Limitaciones
- La herramienta MCP, al lanzar varias consultas seguidas, devolvió métricas y texto de la consulta anterior. Sus métricas no se usaron en este benchmark.
- Las cifras de la Activity 2.06 (4,92 s frente a 4,58 s) eran una sola ejecución por variante obtenida con esa herramienta; quedan sustituidas por estas.
- Los tiempos varían según la carga del equipo (hasta un 50 % dentro de una misma variante).
- No se midió el renderizado del visual en Desktop.

## Caché fría y caliente (consulta original)
Script: `report-tools/rank-cache-plan.ps1`. Cold = `ClearCache` previo; Warm = repetición inmediata sin limpiar.

| Par | Caché | Total | FE | SE | Consultas SE | Aciertos | SE Cache |
|---|---|---|---|---|---|---|---|
| 1 | Cold | 4494 | 4489 | 5 | 9 | 3 | 33,3 % |
| 1 | Warm | 4137 | 4137 | 0 | 9 | 7 | 77,8 % |
| 2 | Cold | 4307 | 4300 | 7 | 9 | 3 | 33,3 % |
| 2 | Warm | 4416 | 4415 | 1 | 9 | 7 | 77,8 % |
| 3 | Cold | 4318 | 4311 | 7 | 9 | 3 | 33,3 % |
| 3 | Warm | 4208 | 4207 | 1 | 9 | 7 | 77,8 % |

| Mediana | Total | FE | SE | SE Cache |
|---|---|---|---|---|
| Cold | 4318 | 4311 | 7 | 33,3 % |
| Warm | 4208 | 4207 | 1 | 77,8 % |

- La caché caliente sube los aciertos de 3 a 7 y deja SE casi en cero, pero el Total apenas cambia (−2,5 % en la mediana, con un par en el que fue más lento).
- Motivo: la caché del Storage Engine guarda resultados de lecturas VertiPaq; el trabajo del Formula Engine se repite en cada ejecución.
- En frío hay 3 aciertos porque la propia consulta reutiliza lecturas.
- El 77,8 % visto en DAX Studio coincide con el valor de caché caliente; no puedo confirmar cómo se ejecutó aquella prueba.

## Query Plan
Plan completo (traza `DAXQueryPlan`, ejecución en frío aparte): no incluido en la versión pública.

- **Logical Query Plan:** qué operaciones pide la consulta, como árbol de operadores.
- **Physical Query Plan:** cómo se ejecutan; `#Records` es el número de filas que maneja cada operador.

### Operadores lógicos relevantes
| Operador | Función en esta consulta |
|---|---|
| `GroupSemiJoin` | Raíz de `SUMMARIZECOLUMNS`: productos más la columna `Rank`. |
| `TreatAs`, `Filter_Vertipaq` | Filtros de categoría y de fechas. |
| `Switch`, `PredicateCheck` | Ramas de `SWITCH ( TRUE () … )`. |
| `CalculateTable_Vertipaq` | Construye `ProductsInCategory`; depende del producto actual. |
| `RankX` | Calcula la posición. |
| `Sum_Vertipaq` | `Merchandise Value BRL`. `Selected Currency` aparece como constante `BRL`. |

### Operadores físicos relevantes
| Operador | Filas | Lectura |
|---|---|---|
| `Spool_UniqueHashLookup` | 3.029 | Productos de la categoría en `dim_product`. |
| `AggregationSpool<GroupBy>` / `PredicateCheck` | 1.938 | Productos con ventas (no en blanco). |
| `SpoolLookup` de `Sum_Vertipaq` | 1.938 | Las ventas se calculan una vez por producto y luego se consultan. |
| `CrossApply` → `TableVarProxy_VertiPaq` | **5.870.202** | Pares (producto actual, producto de la categoría): 1.938 × 3.029. |
| `AggregationSpool<Rank>` / `RankX` | 1.938 | Un resultado de ranking por producto. |
| `Cache` | — | Datos que llegan del Storage Engine. |

### Relación con RANKX
`ProductsInCategory` depende del producto de la fila, así que el motor materializa la lista de la categoría para cada producto: 5,87 millones de pares que alimentan `RankX`. Ese recorrido ocurre en el Formula Engine.

## Conclusión técnica
El cuello de botella está en el Formula Engine (≥ 99 % del Total): materializar y recorrer 5.870.202 pares. **Corrige la explicación anterior de esta actividad:** no son 5,9 millones de evaluaciones de ventas; las sumas se hacen una vez por producto.

La variante optimizada de la Activity 2.06 solo cambiaba la elección de moneda. El plan de la original ya trata `Selected Currency` como constante, lo que es coherente con que no hubiera mejora (no se capturó el plan de la variante optimizada).

## Conceptos
- **Total / FE / SE:** duración de la consulta; cálculo en el Formula Engine; lecturas en el Storage Engine (VertiPaq).
- **Cold / Warm cache:** medir en frío para comparar; en caliente se ve lo que ahorra la caché SE.
- **SE Cache:** porcentaje de consultas SE resueltas desde caché; un valor alto no implica una consulta rápida.
- **Benchmark:** repetir, alternar variantes, usar medianas y comparar la diferencia con la dispersión.

## Pendiente
- No se midió el renderizado del visual en Desktop.
- No se probó ningún algoritmo alternativo que evite materializar los pares.
- El ranking se analizó con una categoría (`bed_bath_table`), en BRL.

## Respaldo
una carpeta local no publicada contiene las definiciones original y optimizada en TMDL.
