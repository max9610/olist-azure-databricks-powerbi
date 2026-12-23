> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.08 — Validación del Calculation Group `Time Calculation`

Fecha: 2026-12-23 · Copia de prueba `CommercialAnalytics_TestCopy` · Todas las comprobaciones fueron consultas de solo lectura.

## Conclusión
- **Defecto de las fechas corregido** en la copia.
- **Diferencias funcionales en las siete medidas admitidas: 0.**
- **Regresiones por `variant` en las 89 medidas: 0** en valores y formatos consultados.
- **Pendiente:** guardar la copia en Desktop y revisar visualmente el reporte.
- **Decisión:** el grupo se conserva como práctica aislada en `CommercialAnalytics_TestCopy`; no se incorpora al proyecto definitivo.

## Estado del grupo
- Tres items en estado correcto, con expresiones idénticas al script aprobado.
- Las 89 medidas conservan su DAX.
- En los TMDL guardados, la copia solo difiere del original en la tabla `Time Calculation`, su referencia en `model.tmdl` y la anotación `CG_TEST_COPY`.

## Resultados por moneda y periodo
Archivo `report-tools/te-calculation-group-validation.dax`:

| Moneda | Periodo | Diferencias | Celdas con PY | Celdas con YoY |
|---|---|---|---|---|
| BRL | Mensual (60 meses) | 0 | 56 | 56 |
| BRL | Anual (5 años) | 0 | 7 | 7 |
| BRL | Total | 0 | 7 | 0 |
| USD | Mensual (60 meses) | 0 | 56 | 56 |
| USD | Anual (5 años) | 0 | 7 | 7 |
| USD | Total | 0 | 7 | 0 |

Exclusiones: `Average Order Value` queda en blanco en PY y YoY, `Merchandise Value PY` no se desplaza dos veces y la moneda se mantiene en USD.

Pruebas adicionales, en BRL y USD, también con 0 diferencias:

| Nivel | Combinaciones por moneda |
|---|---|
| Estado del cliente × año | 135 |
| Categoría de producto × año | 370 |
| Estado del cliente × mes | 1.620 |

Cómo se compara: `Merchandise Value` contra `Merchandise Value PY` y `Merchandise Value YoY %`, además de un cálculo independiente; las otras seis, solo contra el cálculo independiente, porque no tienen medidas PY/YoY originales.

## Valores de 2018 por item

| Medida | Current BRL | PY BRL | YoY BRL | Current USD | PY USD | YoY USD |
|---|---|---|---|---|---|---|
| Merchandise Value | R$ 7,386,050.80 | R$ 3,113,000.32 | +137.26% | US$ 2,111,251.59 | US$ 978,810.47 | +115.69% |
| Freight Value | R$ 1,257,646.80 | R$ 497,269.83 | +152.91% | US$ 359,017.90 | US$ 156,285.45 | +129.72% |
| Total Item Value | R$ 8,643,697.60 | R$ 3,610,270.15 | +139.42% | US$ 2,470,269.49 | US$ 1,135,095.92 | +117.62% |
| Total Paid | R$ 8,699,763.05 | R$ 3,669,022.12 | +136.98% | US$ 2,485,709.15 | US$ 1,153,630.26 | +115.36% |
| Total Orders | 54,011 | 22,968 | +135.07% | 54,011 | 22,968 | +135.07% |
| Delivered Orders | 52,783 | 21,998 | +139.94% | 52,783 | 21,998 | +139.94% |
| Total Items | 61,416 | 25,738 | +138.62% | 61,416 | 25,738 | +138.62% |

`Current` incluye todo lo filtrado; `YoY %` compara solo hasta `Analysis End Date` (2018-08-31). Por eso `Current / PY - 1` puede no coincidir exactamente con `YoY %`.

## Formatos
| Comprobación | Resultado |
|---|---|
| 89 medidas, copia frente a original (total y 2018 en BRL y USD; un pedido en BRL) | 0 formatos distintos |
| Current y PY de las siete medidas | Conservan `R$`, `US$` o entero |
| YoY de las siete medidas | `+0.00%` |
| Medidas de texto bajo cualquier item | Sin cambios |
| Medidas de fecha bajo `YoY %` | **Defecto** |

Los formatos se leyeron con MDX (`FORMATTED_VALUE`), no en los visuales.

## Regresión por tipo Variant
- Tipos en el original: 50 decimales, 20 enteros, 11 texto y 8 fecha. En la copia: **89 `variant`**.
- Estados y formatos dinámicos sin errores.
- 89 medidas en BRL y USD, por total, año, mes, estado, categoría, cohorte y 25 pedidos: **137.060 comparaciones, 0 diferencias** (incluye celdas en blanco en ambos).
- Efecto observado: `Positive Review Rate`, `Negative Review Rate` y `Repeat Purchase Rate` devuelven el 0 como entero en lugar de decimal. En un caso de cada una, ambos se muestran `0.00%`.
- `Current` devuelve lo mismo que la medida base en las 89 (año 2018, marzo 2018 y un pedido).

## Defecto corregido
**Antes:** en PY y YoY pasaban sin cambios las medidas de texto y también las 8 de fecha; `YoY %` las mostraba como porcentajes (p. ej. `+4299137.43%`).

**Cambios** (solo en el calculation group de la copia):
1. `Previous Year` y `YoY %`: en las medidas no admitidas solo pasa el texto (`ISTEXT`); se evalúa con `Current` para que no herede el desplazamiento.
2. Formato de `YoY %`: porcentaje solo para las siete admitidas; el resto usa `SELECTEDMEASUREFORMATSTRING ()`.

| Medida, un pedido | Current | Previous Year | YoY % |
|---|---|---|---|
| Order Detail Purchased | 2017-09-13 08:59 | en blanco | en blanco |
| Analysis End Date | 2018-08-31 | en blanco | en blanco |
| Order Detail Status | delivered | delivered | delivered |

## Pruebas repetidas tras la corrección
| Prueba | Comprobaciones | Incumplimientos |
|---|---|---|
| Archivo de validación (BRL y USD; mensual, anual, total) | 6 filas y exclusiones | 0 |
| Estado × año, categoría × año, estado × mes | 2.125 combinaciones por moneda | 0 |
| 3 items sobre 89 medidas (total, 2018, marzo 2018, un pedido; BRL y USD) | 2.024 | 0 |
| Formatos bajo cada item (2018 y un pedido; BRL y USD) | 1.068 | 0 |
| 89 medidas sin items, copia frente a original | 137.060 | 0 |

Las 8 medidas de fecha con valor quedan en blanco bajo PY y YoY. En 32 celdas en blanco de `YoY %`, el formato de fecha se devuelve escrito de otra forma (`yyyy\-MM\-dd` en lugar de `yyyy-mm-dd`), sin efecto visible.

BPA: 313 incumplimientos en 23 reglas, tanto en la copia como en el original.

## Riesgos pendientes
1. **Sin guardar en disco:** la corrección está en la instancia abierta. Los TMDL de la copia conservan la versión anterior hasta mover una tabla en la vista Modelo y pulsar Ctrl+S.
2. **Visuales sin revisar** en la copia, en BRL y USD:
   - Importes con formato dinámico: Executive Overview, Sales & Mix, Customers, Payments & Reconciliation.
   - Textos y fechas: Order Details, Order Lookup, Sales & Mix.
   - Formato condicional y títulos: `Merchandise Value YoY %`, `Customer Retention Rate`, `Late Delivery Rate`, `Absolute Reconciliation Gap BRL`, `Comparable Period Label`.
3. No se probaron el grupo dentro de un visual (subtotales), el rendimiento, el refresco de datos ni el servicio de Power BI.
4. La lista de medidas admitidas es fija; una medida nueva o renombrada obliga a revisar los items.

## Decisión
**Conservar el grupo solo como práctica aislada.** Ningún visual lo necesita, `Merchandise Value` ya tiene PY y YoY, e incorporarlo convierte las 89 medidas en `variant`.

Reconsiderarlo si hace falta PY/YoY de las otras seis medidas, después de revisar los visuales.

El respaldo previo a la corrección está en una carpeta local no publicada. El proyecto original no se modificó: sus 414 archivos de reporte y modelo mantienen la misma huella.
