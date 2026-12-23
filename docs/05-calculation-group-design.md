> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.08 — Diseño del Calculation Group `Time Calculation`

Fecha: 2026-12-23 · Tabular Editor 2.29.0 · **Estado: aplicado y corregido solo en la copia `CommercialAnalytics_TestCopy`; práctica aislada.** Resultados en `06-calculation-group-validation.md`.

## 1. Calculation Group

- **Tabla:** `Time Calculation`
- **Columna:** `Time Calculation` (más `Ordinal`, oculta, para ordenar)
- **Precedencia:** 10
- **Items:** `Current` (0), `Previous Year` (1), `YoY %` (2)

## 2. Expresiones DAX

**`Current`**
```dax
SELECTEDMEASURE ()
```

**`Previous Year`**
```dax
VAR AnalysisEndDate =
    CALCULATE ( [Analysis End Date], 'Time Calculation'[Time Calculation] = "Current" )
RETURN
    IF (
        ISSELECTEDMEASURE ( [Merchandise Value], [Freight Value], [Total Item Value], [Total Paid], [Total Orders], [Delivered Orders], [Total Items] ),
        CALCULATE (
            CALCULATE (
                SELECTEDMEASURE (),
                SAMEPERIODLASTYEAR ( '`commercial` `gold` `dim_date`'[date] ),
                'Time Calculation'[Time Calculation] = "Current"
            ),
            KEEPFILTERS (
                '`commercial` `gold` `dim_date`'[date] >= DATE ( 2018, 1, 1 )
                    && '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
            )
        ),
        VAR Original =
            CALCULATE ( SELECTEDMEASURE (), 'Time Calculation'[Time Calculation] = "Current" )
        RETURN
            IF ( ISTEXT ( Original ), Original )
    )
```

**`YoY %`**
```dax
VAR AnalysisEndDate =
    CALCULATE ( [Analysis End Date], 'Time Calculation'[Time Calculation] = "Current" )
VAR ShownDates =
    FILTER (
        VALUES ( '`commercial` `gold` `dim_date`'[date] ),
        '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
    )
VAR MinDay = MINX ( ShownDates, '`commercial` `gold` `dim_date`'[date] )
VAR MaxDay = MAXX ( ShownDates, '`commercial` `gold` `dim_date`'[date] )
RETURN
    IF (
        ISSELECTEDMEASURE ( [Merchandise Value], [Freight Value], [Total Item Value], [Total Paid], [Total Orders], [Delivered Orders], [Total Items] ),
        IF (
            MinDay >= DATE ( 2018, 1, 1 ) && YEAR ( MinDay ) = YEAR ( MaxDay ),
            VAR CurrentValue =
                CALCULATE (
                    SELECTEDMEASURE (),
                    KEEPFILTERS ( '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate ),
                    'Time Calculation'[Time Calculation] = "Current"
                )
            VAR PriorValue =
                CALCULATE ( SELECTEDMEASURE (), 'Time Calculation'[Time Calculation] = "Previous Year" )
            RETURN
                IF (
                    NOT ISBLANK ( CurrentValue ) && NOT ISBLANK ( PriorValue ),
                    DIVIDE ( CurrentValue - PriorValue, PriorValue )
                )
        ),
        VAR Original =
            CALCULATE ( SELECTEDMEASURE (), 'Time Calculation'[Time Calculation] = "Current" )
        RETURN
            IF ( ISTEXT ( Original ), Original )
    )
```

**Formato de `YoY %`**
```dax
IF (
    ISSELECTEDMEASURE ( [Merchandise Value], [Freight Value], [Total Item Value], [Total Paid], [Total Orders], [Delivered Orders], [Total Items] ),
    "+0.00%;-0.00%;0.00%",
    SELECTEDMEASUREFORMATSTRING ()
)
```

## 3. Script C#

```
report-tools\te-calculation-group.csx
```

Tiene `apply = false` (solo vista previa). Crea el grupo o actualiza sus items, y solo actúa en un modelo con la anotación `CG_TEST_COPY`. El código completo está en el [anexo](#anexo--script-c-completo).

## 4. Medidas compatibles

`Current` devuelve cualquier medida sin cambios. `Previous Year` y `YoY %` admiten estas siete:

| Medida | Moneda BRL/USD |
|---|---|
| Merchandise Value, Freight Value, Total Item Value, Total Paid | Sí, con formato dinámico |
| Total Orders, Delivered Orders, Total Items | No aplica |

En PY y YoY, las demás medidas quedan en blanco (números, fechas y booleanos); solo las de texto pasan sin cambios.

## 5. Plan de validación funcional

**Antes**
1. Copia `.pbip`, `.Report` y `.SemanticModel` (con `.pbi`) a otra carpeta y practica ahí.
2. Guarda un `.bim` desde Tabular Editor.

**Aplicar (solo con aprobación)**

3. Ejecuta con `apply = false`, luego con `apply = true`, y pulsa Ctrl+S.
4. En Desktop, mueve una tabla en la vista Modelo y pulsa Ctrl+S. Comprobar que los TMDL tengan 14 tablas y 89 medidas.

**Consulta 1:** ejecútala con `BRL` y `USD`. Esperado: `filas = 78`, `diferencias = 0`.
```dax
EVALUATE
VAR T =
    CALCULATETABLE (
        ADDCOLUMNS (
            CROSSJOIN (
                VALUES ( '`commercial` `gold` `dim_date`'[year] ),
                VALUES ( '`commercial` `gold` `dim_date`'[month_number] )
            ),
            "@cur", [Merchandise Value],
            "@curCG", CALCULATE ( [Merchandise Value], 'Time Calculation'[Time Calculation] = "Current" ),
            "@py", [Merchandise Value PY],
            "@pyCG", CALCULATE ( [Merchandise Value], 'Time Calculation'[Time Calculation] = "Previous Year" ),
            "@yoy", [Merchandise Value YoY %],
            "@yoyCG", CALCULATE ( [Merchandise Value], 'Time Calculation'[Time Calculation] = "YoY %" )
        ),
        TREATAS ( { "BRL" }, Currency[Currency] )
    )
RETURN
    ROW (
        "filas", COUNTROWS ( T ),
        "diferencias",
            COUNTROWS (
                FILTER (
                    T,
                    ISBLANK ( [@cur] ) <> ISBLANK ( [@curCG] ) || ABS ( [@cur] - [@curCG] ) > 0.000001
                        || ISBLANK ( [@py] ) <> ISBLANK ( [@pyCG] ) || ABS ( [@py] - [@pyCG] ) > 0.000001
                        || ISBLANK ( [@yoy] ) <> ISBLANK ( [@yoyCG] ) || ABS ( [@yoy] - [@yoyCG] ) > 0.000001
                )
            ) + 0
    )
```

**Consulta 2:** esperado: los dos valores de pedidos iguales, `NoElegible` en blanco y `Moneda` = `BRL`. La versión ampliada, con las comprobaciones de fechas, está en `report-tools/te-calculation-group-validation.dax`.
```dax
EVALUATE
VAR EndMonth = MONTH ( [Analysis End Date] )
RETURN
    ROW (
        "PedidosPY_grupo", CALCULATE ( [Total Orders], '`commercial` `gold` `dim_date`'[year] = 2018, 'Time Calculation'[Time Calculation] = "Previous Year" ),
        "PedidosPY_esperado", CALCULATE ( [Total Orders], '`commercial` `gold` `dim_date`'[year] = 2017, '`commercial` `gold` `dim_date`'[month_number] <= EndMonth ),
        "NoElegible", CALCULATE ( [Average Order Value], 'Time Calculation'[Time Calculation] = "Previous Year" ),
        "Moneda", CALCULATE ( [Selected Currency], 'Time Calculation'[Time Calculation] = "Previous Year" )
    )
```

**Visual**

5. En una matriz temporal, pon las siete medidas como valores y los items en columnas, filtra 2018 y revisa formatos en BRL y USD. Después, elimínala.
6. Revisa los visuales indicados en la [sección 6](#6-riesgo-del-tipo-variant). Si algo falla, no conserves el grupo.

**Ya probado sin crear el grupo:** las fórmulas se emularon con consultas y no hubo diferencias (Merchandise Value en BRL y USD; las otras seis, por año y mes). El comportamiento propio del grupo solo se puede probar después de crearlo.

## 6. Riesgo del tipo Variant

Al añadir cualquier Calculation Group, Power BI trata **todas** las medidas como `variant`, también las que el grupo no admite. [Microsoft indica](https://learn.microsoft.com/en-us/power-bi/transform-model/calculation-groups) que vuelven a su tipo original al eliminar todos los grupos.

| Posible consecuencia | Qué tenemos expuesto | Valoración (sin probar) |
|---|---|---|
| Error en formatos dinámicos que reutilizan una medida | 9 medidas usan `[Selected Currency]` en su formato; hay 15 visuales con ellas en Customers, Sales & Mix, Executive Overview y Payments & Reconciliation | **El riesgo principal.** Devuelven texto fijo y solo comparan la medida, así que se espera que funcionen |
| Error al convertir texto en número | 11 medidas de texto, en 5 visuales de Order Details, Order Lookup y Sales & Mix | Bajo: deberían verse igual |
| Cambios en formato condicional o títulos | `Merchandise Value YoY %`, `Customer Retention Rate`, `Late Delivery Rate`, `Absolute Reconciliation Gap BRL`, `Comparable Period Label` | Revisar; Microsoft no lo menciona |

Si fallara el formato de moneda, una opción sería cambiar en esas 9 expresiones de formato `[Selected Currency]` por `SELECTEDVALUE ( Currency[Currency], "BRL" )`. No cambia el cálculo, pero sí modifica medidas existentes, así que requiere aprobación.

## Anexo — Script C# completo

```csharp
// Activity 2.08 - Calculation Group "Time Calculation" (Tabular Editor 2.29.0)
// Crea el grupo o, si ya existe, actualiza sus items. Solo en la copia de prueba.
var apply = false;   // false = vista previa | true = aplicar en memoria
// Solo actúa en un modelo con la anotación CG_TEST_COPY.
var requireTestCopy = true;
var name = "Time Calculation";

// Únicas medidas con Previous Year y YoY %.
var eligible = "ISSELECTEDMEASURE ( [Merchandise Value], [Freight Value], [Total Item Value], [Total Paid], [Total Orders], [Delivered Orders], [Total Items] )";

// En las demás medidas solo pasa el texto (lo necesitan los formatos dinámicos y las etiquetas).
// Fechas, números y booleanos quedan en blanco.
var previousYear = @"
VAR AnalysisEndDate =
    CALCULATE ( [Analysis End Date], 'Time Calculation'[Time Calculation] = ""Current"" )
RETURN
    IF (
        __ELIGIBLE__,
        CALCULATE (
            CALCULATE (
                SELECTEDMEASURE (),
                SAMEPERIODLASTYEAR ( '`commercial` `gold` `dim_date`'[date] ),
                'Time Calculation'[Time Calculation] = ""Current""
            ),
            KEEPFILTERS (
                '`commercial` `gold` `dim_date`'[date] >= DATE ( 2018, 1, 1 )
                    && '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
            )
        ),
        VAR Original =
            CALCULATE ( SELECTEDMEASURE (), 'Time Calculation'[Time Calculation] = ""Current"" )
        RETURN
            IF ( ISTEXT ( Original ), Original )
    )";

var yoy = @"
VAR AnalysisEndDate =
    CALCULATE ( [Analysis End Date], 'Time Calculation'[Time Calculation] = ""Current"" )
VAR ShownDates =
    FILTER (
        VALUES ( '`commercial` `gold` `dim_date`'[date] ),
        '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
    )
VAR MinDay = MINX ( ShownDates, '`commercial` `gold` `dim_date`'[date] )
VAR MaxDay = MAXX ( ShownDates, '`commercial` `gold` `dim_date`'[date] )
RETURN
    IF (
        __ELIGIBLE__,
        IF (
            MinDay >= DATE ( 2018, 1, 1 ) && YEAR ( MinDay ) = YEAR ( MaxDay ),
            VAR CurrentValue =
                CALCULATE (
                    SELECTEDMEASURE (),
                    KEEPFILTERS ( '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate ),
                    'Time Calculation'[Time Calculation] = ""Current""
                )
            VAR PriorValue =
                CALCULATE ( SELECTEDMEASURE (), 'Time Calculation'[Time Calculation] = ""Previous Year"" )
            RETURN
                IF (
                    NOT ISBLANK ( CurrentValue ) && NOT ISBLANK ( PriorValue ),
                    DIVIDE ( CurrentValue - PriorValue, PriorValue )
                )
        ),
        VAR Original =
            CALCULATE ( SELECTEDMEASURE (), 'Time Calculation'[Time Calculation] = ""Current"" )
        RETURN
            IF ( ISTEXT ( Original ), Original )
    )";

// Porcentaje solo para las admitidas; el resto conserva su formato.
var yoyFormat = @"
IF (
    __ELIGIBLE__,
    ""+0.00%;-0.00%;0.00%"",
    SELECTEDMEASUREFORMATSTRING ()
)";

Func<string, string> clean = text => (text ?? "").Replace("\r\n", "\n").Replace("__ELIGIBLE__", eligible).Trim();

var itemNames = new[] { "Current", "Previous Year", "YoY %" };
var expressions = new[] { "SELECTEDMEASURE ()", clean(previousYear), clean(yoy) };
var formats = new[] { "", "", clean(yoyFormat) };

var required = new[] { "Analysis End Date", "Merchandise Value", "Freight Value", "Total Item Value",
    "Total Paid", "Total Orders", "Delivered Orders", "Total Items" };
var missing = required.Where(n => !Model.AllMeasures.Any(m => m.Name == n)).ToList();
var table = Model.Tables.FirstOrDefault(t => t.Name == name);
var group = table as CalculationGroupTable;
var isTestCopy = Model.GetAnnotation("CG_TEST_COPY") == "1";

var changes = new List<string>();
if (group == null) changes.Add("crear el grupo con 3 items");
else
    for (var i = 0; i < itemNames.Length; i++)
    {
        var item = group.CalculationItems.FirstOrDefault(x => x.Name == itemNames[i]);
        if (item == null) { changes.Add("crear item " + itemNames[i]); continue; }
        if (clean(item.Expression) != expressions[i]) changes.Add(itemNames[i] + ": expresión");
        if (clean(item.FormatStringExpression) != formats[i]) changes.Add(itemNames[i] + ": formato");
        if (item.Ordinal != i) changes.Add(itemNames[i] + ": orden");
    }

var summary = changes.Count + " cambios" + (changes.Count > 0 ? " (" + string.Join("; ", changes) + ")" : "");

if (missing.Count > 0 || (table != null && group == null))
{
    Error("Sin cambios. '" + name + "' no es un Calculation Group o faltan medidas: " + string.Join(", ", missing));
}
else if (!apply)
{
    Output("VISTA PREVIA: " + summary + "\r\nCopia de prueba: " + (isTestCopy ? "SÍ" : "NO, no lo apliques aquí"));
}
else if (requireTestCopy && !isTestCopy)
{
    Error("Sin cambios. Este modelo no es la copia de prueba (falta la anotación CG_TEST_COPY).");
}
else
{
    if (group == null)
    {
        group = Model.AddCalculationGroup(name);
        group.Description = "Prueba: Current, Previous Year y YoY % sobre medidas aditivas.";
        group.CalculationGroupPrecedence = 10;
        group.Columns["Name"].Name = name;
        group.Columns[name].Description = "Cálculo temporal a aplicar: Current, Previous Year o YoY %.";
    }
    for (var i = 0; i < itemNames.Length; i++)
    {
        var item = group.CalculationItems.FirstOrDefault(x => x.Name == itemNames[i])
            ?? group.AddCalculationItem(itemNames[i], expressions[i]);
        item.Expression = expressions[i];
        item.FormatStringExpression = formats[i] == "" ? null : formats[i];
        item.Ordinal = i;
    }
    Model.DiscourageImplicitMeasures = true;
    Output("APLICADO: " + summary + ". Medidas: " + Model.AllMeasures.Count());
}
```
