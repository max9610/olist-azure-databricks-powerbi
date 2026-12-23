// Activity 2.08 - ajustes BPA seguros (solo metadatos). Tabular Editor 2.29.0.
var apply = false;   // false = vista previa | true = aplicar en memoria

var hide = new[] {
    "fact_sales|price_brl", "fact_sales|price_usd", "fact_sales|freight_value_brl", "fact_sales|freight_value_usd",
    "fact_sales|item_total_brl", "fact_sales|item_total_usd", "fact_payments|payment_value_brl",
    "fact_payments|payment_value_usd", "fact_orders|payment_difference_brl"
};
var noSummarize = new[] {
    "fact_orders|expected_amount_brl", "fact_orders|expected_amount_usd", "fact_orders|order_count",
    "fact_payments|payment_count", "fact_reviews|review_count", "fact_sales|item_count"
};
var tables = new Dictionary<string, string> {
    { "dim_date", "Calendario. Una fila por fecha." },
    { "dim_customer", "Clientes por customer_id; customer_unique_id identifica al comprador real." },
    { "dim_seller", "Vendedores. Una fila por seller_id." },
    { "dim_product", "Productos. Una fila por product_id." },
    { "fact_orders", "Un registro por pedido: fechas, plazos e importes conciliados." },
    { "fact_sales", "Un registro por ítem vendido (order_id + order_item_id)." },
    { "fact_payments", "Un registro por pago (order_id + payment_sequential)." },
    { "fact_reviews", "Un registro por reseña; review_id no es único." }
};

// Los nombres de tabla llevan el prefijo `commercial` `gold` con acentos graves.
Func<string, string> shortName = n => n.Replace("`commercial` `gold` ", "").Replace("`", "");
var allColumns = Model.Tables.SelectMany(t => t.Columns).ToList();
var targets = hide.Concat(noSummarize).ToDictionary(k => k,
    k => allColumns.FirstOrDefault(c => shortName(c.Table.Name) + "|" + c.Name == k));
var tableTargets = tables.Keys.ToDictionary(k => k, k => Model.Tables.FirstOrDefault(t => shortName(t.Name) == k));
var missing = targets.Where(p => p.Value == null).Select(p => p.Key)
    .Concat(tableTargets.Where(p => p.Value == null).Select(p => p.Key)).ToList();

if (missing.Count > 0)
{
    Error("Sin cambios. No encontrados: " + string.Join(", ", missing));
}
else
{
    var changes = 0;
    foreach (var key in targets.Keys)
    {
        var column = targets[key];
        if (column.SummarizeBy != AggregateFunction.None) { changes++; if (apply) column.SummarizeBy = AggregateFunction.None; }
        if (!hide.Contains(key)) continue;
        if (!column.IsHidden) { changes++; if (apply) column.IsHidden = true; }
        if (column.IsAvailableInMDX) { changes++; if (apply) column.IsAvailableInMDX = false; }
    }
    foreach (var pair in tables)
    {
        var table = tableTargets[pair.Key];
        if (table.Description != pair.Value) { changes++; if (apply) table.Description = pair.Value; }
    }
    Output((apply ? "APLICADO: " : "VISTA PREVIA: ") + changes + " cambios de metadatos.");
}
