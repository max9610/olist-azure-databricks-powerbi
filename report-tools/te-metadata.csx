// CommercialAnalytics - metadatos de medidas (Tabular Editor 2.29.0)
// Solo cambia Description, DisplayFolder y FormatString. Nunca Expression.
var apply = false;   // false = vista previa | true = aplicar en memoria

var descriptions = new Dictionary<string, string> {
    // Order Detail: sin descripción
    { "Order Context Message", "Aviso \"Select a single order\" cuando no hay exactamente un pedido seleccionado. En blanco si el contexto es válido." },
    { "Order Detail ID", "order_id del pedido seleccionado. En blanco sin un único pedido." },
    { "Order Detail Status", "order_status del pedido seleccionado. En blanco sin un único pedido." },
    { "Order Detail Reconciliation", "reconciliation_status del pedido seleccionado. En blanco sin un único pedido." },
    { "Order Detail Customer ID", "customer_unique_id del cliente del pedido seleccionado, resuelto a través de fact_orders." },
    { "Order Detail Customer City", "Ciudad del cliente del pedido seleccionado, resuelta a través de fact_orders." },
    { "Order Detail Customer State", "Estado (UF) del cliente del pedido seleccionado, resuelto a través de fact_orders." },
    { "Order Detail Customer ZIP", "Prefijo postal del cliente del pedido seleccionado, resuelto a través de fact_orders." },
    { "Order Detail Purchased", "Fecha y hora de compra del pedido seleccionado." },
    { "Order Detail Approved", "Fecha y hora de aprobación del pedido seleccionado. En blanco si no se registró." },
    { "Order Detail Shipped", "Fecha y hora de entrega al transportista. En blanco si no se registró." },
    { "Order Detail Delivered", "Fecha y hora de entrega al cliente. En blanco si no se registró." },
    { "Order Detail Estimated", "Fecha estimada de entrega del pedido seleccionado." },
    { "Order Detail Delivery Days", "Días de compra a entrega del pedido seleccionado. Solo entregas válidas; en blanco en el resto." },
    { "Order Detail Delay Days", "Días entre entrega real y estimada del pedido seleccionado (negativo = anticipada). Solo entregas válidas." },
    { "Order Detail Merchandise BRL", "Valor de mercancía en BRL del pedido seleccionado. En blanco si no tiene ítems." },
    { "Order Detail Freight BRL", "Flete en BRL del pedido seleccionado. En blanco si no tiene ítems." },
    { "Order Detail Item Total BRL", "Mercancía más flete en BRL del pedido seleccionado. En blanco si no tiene ítems." },
    { "Order Detail Paid BRL", "Importe pagado en BRL del pedido seleccionado. En blanco si no tiene pagos." },
    { "Order Detail Net Gap BRL", "Pagado menos valor de ítems en BRL del pedido seleccionado. En blanco si faltan ítems o pagos." },
    { "Order Detail Review Score", "Puntuación media de las reseñas del pedido seleccionado. En blanco si no tiene reseñas." },

    // Desactualizadas tras la Activity 2.06
    { "Merchandise Value PY", "Merchandise Value de las mismas fechas del año anterior. Solo para fechas desde 2018-01-01 (base desde enero de 2017) y hasta Analysis End Date." },
    { "Merchandise Value YoY %", "Variación interanual de Merchandise Value hasta Analysis End Date. Solo si las fechas visibles son de un único año natural desde 2018; en blanco con varios años o antes de 2018." },
    { "Rolling 3M Merchandise Value PY", "Ventana móvil de 3 meses equivalente del año anterior. En blanco si esa ventana empieza antes de 2017-01-01." },
    { "Rolling 3M Merchandise Value YoY %", "Variación interanual de la ventana móvil de 3 meses. En blanco si la ventana del año anterior empieza antes de 2017-01-01." },
    { "Paid Amount Comparable BRL", "Total Paid BRL de los pedidos comparables (con ítems y con pagos). Ignora el filtro de payment_type; respeta fecha, cliente y estado de conciliación." },

    // Ratios: falta la regla 0% frente a en blanco
    { "Positive Review Rate", "Positive Reviews / Total Reviews. 0% si hay reseñas y ninguna es positiva; en blanco si no hay reseñas." },
    { "Negative Review Rate", "Reseñas negativas (scores 1 y 2) / Total Reviews. 0% si hay reseñas y ninguna es negativa; en blanco si no hay reseñas." },
    { "Exact Match Rate", "Matched Orders / pedidos comparables (con ítems y con pagos). 0% si ninguno coincide; en blanco si no hay pedidos comparables." },
    { "Late Delivery Rate", "% de entregas válidas posteriores a la fecha estimada. 0% si ninguna llegó tarde; en blanco si no hay entregas válidas." },
    { "On-Time Delivery Rate", "% de entregas válidas en o antes de la fecha estimada. 0% si ninguna llegó a tiempo; en blanco si no hay entregas válidas." },
    { "Repeat Purchase Rate", "Repeat Buyers / Delivered Buyers. 0% si hay compradores y ninguno repite; en blanco si no hay compradores." }
};

// Carpetas duplicadas: se unifican
var folders = new Dictionary<string, string> {
    { "Unique Buyers", "Customer Analytics" },
    { "Average Delivery Days", "Fulfillment & CX" },
    { "Average Delivery Delay Days", "Fulfillment & CX" },
    { "Late Delivery Rate", "Fulfillment & CX" },
    { "On-Time Delivery Rate", "Fulfillment & CX" }
};

// Única medida numérica sin formato (las otras 11 sin formato devuelven texto)
var formats = new Dictionary<string, string> {
    { "Order Context Is Valid", "0" }
};

var measures = Model.AllMeasures.ToList();
var missing = descriptions.Keys.Concat(folders.Keys).Concat(formats.Keys).Distinct()
    .Where(n => !measures.Any(m => m.Name == n)).ToList();

if (measures.Count != 89 || missing.Count > 0)
{
    Error("Sin cambios. Medidas: " + measures.Count + " (se esperaban 89). No encontradas: " + string.Join(", ", missing));
}
else
{
    var expressions = measures.ToDictionary(m => m.Name, m => m.Expression);
    var log = new System.Text.StringBuilder();
    var touched = new HashSet<string>();
    var changes = 0;
    string value;

    foreach (var m in measures)
    {
        if (descriptions.TryGetValue(m.Name, out value) && m.Description != value)
        {
            log.AppendLine("Description   | " + m.Name);
            if (apply) m.Description = value;
            changes++; touched.Add(m.Name);
        }
        if (folders.TryGetValue(m.Name, out value) && m.DisplayFolder != value)
        {
            log.AppendLine("DisplayFolder | " + m.Name + " : " + m.DisplayFolder + " -> " + value);
            if (apply) m.DisplayFolder = value;
            changes++; touched.Add(m.Name);
        }
        if (formats.TryGetValue(m.Name, out value) && m.FormatString != value)
        {
            log.AppendLine("FormatString  | " + m.Name + " -> " + value);
            if (apply) m.FormatString = value;
            changes++; touched.Add(m.Name);
        }
    }

    var daxChanged = measures.Count(m => m.Expression != expressions[m.Name]);
    Output((apply ? "APLICADO" : "VISTA PREVIA") + ": " + changes + " cambios en " + touched.Count
        + " medidas. Expresiones DAX modificadas: " + daxChanged + "\r\n\r\n" + log);
}
