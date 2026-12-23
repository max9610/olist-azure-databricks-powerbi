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
