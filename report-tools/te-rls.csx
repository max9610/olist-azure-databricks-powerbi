// Activity 2.09 - RLS por estado del cliente (Tabular Editor 2.29.0)
// Crea o corrige las tablas, la medida de corte y los dos roles. No asigna miembros.
// Después de aplicar: recalcular las tablas nuevas (no hace falta refrescar las fuentes).
var apply = false;   // false = vista previa | true = aplicar en memoria

var cutoffTable = @"
VAR LastSale = MAX ( '`commercial` `gold` `fact_sales`'[order_purchase_timestamp] )
VAR LastDay = DATE ( YEAR ( LastSale ), MONTH ( LastSale ), DAY ( LastSale ) )
RETURN
    ROW ( ""analysis_end_date"", IF ( LastDay = EOMONTH ( LastDay, 0 ), LastDay, EOMONTH ( LastDay, -1 ) ) )";

var permissionTable = @"
DATATABLE (
    ""user_principal_name"", STRING,
    ""customer_state"", STRING,
    {
        { ""gerente.usa@example.com"", ""SP"" },
        { ""gerente.europa@example.com"", ""RJ"" },
        { ""gerente.europa@example.com"", ""MG"" },
        { ""gerente.canada@example.com"", ""PR"" }
    }
)";

var cutoffMeasure = @"
CALCULATE (
    MAX ( analysis_cutoff[analysis_end_date] ),
    REMOVEFILTERS ( analysis_cutoff )
)";
var cutoffDescription = "Fin del último mes completo observado en fact_sales, con todos los datos (tabla analysis_cutoff, igual para todos los usuarios). Ancla de PY, YoY y Rolling 3M.";

var staticCustomer = @"
'`commercial` `gold` `dim_customer`'[customer_state] = ""SP""";

var staticOrder = @"
dim_order[customer_id]
    IN CALCULATETABLE (
        VALUES ( '`commercial` `gold` `dim_customer`'[customer_id] ),
        '`commercial` `gold` `dim_customer`'[customer_state] = ""SP""
    )";

var dynamicCustomer = @"
VAR CurrentUser = USERPRINCIPALNAME ()
RETURN
    '`commercial` `gold` `dim_customer`'[customer_state]
        IN CALCULATETABLE (
            VALUES ( security_user_state[customer_state] ),
            security_user_state[user_principal_name] = CurrentUser
        )";

var dynamicOrder = @"
VAR CurrentUser = USERPRINCIPALNAME ()
VAR AllowedStates =
    CALCULATETABLE (
        VALUES ( security_user_state[customer_state] ),
        security_user_state[user_principal_name] = CurrentUser
    )
VAR AllowedCustomers =
    CALCULATETABLE (
        VALUES ( '`commercial` `gold` `dim_customer`'[customer_id] ),
        TREATAS ( AllowedStates, '`commercial` `gold` `dim_customer`'[customer_state] )
    )
RETURN
    dim_order[customer_id] IN AllowedCustomers";

Func<string, string> clean = text => (text ?? "").Replace("\r\n", "\n").Trim();
Func<string, string> shortName = text => text.Replace("`commercial` `gold` ", "").Replace("`", "");

var newTables = new[] {
    new[] { "analysis_cutoff", clean(cutoffTable), "Fecha de corte global (una fila). Sin filtro RLS a propósito: solo contiene una fecha." },
    new[] { "security_user_state", clean(permissionTable), "Permisos de RLS: usuario y estado del cliente autorizado." }
};
var roles = new[] {
    new[] { "RLS_Static_SP", "Prueba estática: solo clientes del estado SP.", clean(staticCustomer), clean(staticOrder), "FALSE ()" },
    new[] { "RLS_Dynamic", "Estados según security_user_state y USERPRINCIPALNAME ().", clean(dynamicCustomer), clean(dynamicOrder),
        "security_user_state[user_principal_name] = USERPRINCIPALNAME ()" }
};

var customer = Model.Tables.FirstOrDefault(t => shortName(t.Name) == "dim_customer");
var order = Model.Tables.FirstOrDefault(t => shortName(t.Name) == "dim_order");
var measure = Model.AllMeasures.FirstOrDefault(m => m.Name == "Analysis End Date");

if (customer == null || order == null || measure == null)
{
    Error("Sin cambios. Falta dim_customer, dim_order o la medida Analysis End Date.");
}
else
{
    var changes = new List<string>();
    var expressions = Model.AllMeasures.Where(m => m != measure).ToDictionary(m => m.Name, m => m.Expression);

    foreach (var spec in newTables)
    {
        var table = Model.Tables.FirstOrDefault(t => t.Name == spec[0]) as CalculatedTable;
        if (table == null)
        {
            changes.Add("crear tabla " + spec[0]);
            if (apply) table = Model.AddCalculatedTable(spec[0], spec[1]);
        }
        else if (clean(table.Expression) != spec[1])
        {
            changes.Add("expresión de " + spec[0]);
            if (apply) table.Expression = spec[1];
        }
        if (table != null && apply) { table.IsHidden = true; table.Description = spec[2]; }
    }

    if (clean(measure.Expression) != clean(cutoffMeasure))
    {
        changes.Add("medida Analysis End Date");
        if (apply) { measure.Expression = clean(cutoffMeasure); measure.Description = cutoffDescription; }
    }

    foreach (var spec in roles)
    {
        var role = Model.Roles.FirstOrDefault(r => r.Name == spec[0]);
        if (role == null)
        {
            changes.Add("crear rol " + spec[0]);
            if (apply) role = Model.AddRole(spec[0]);
        }
        if (role == null) continue;
        if (apply) { role.ModelPermission = ModelPermission.Read; role.Description = spec[1]; }

        var permissions = Model.Tables.FirstOrDefault(t => t.Name == "security_user_state");
        var filtered = new[] { customer, order, permissions };
        for (var i = 0; i < filtered.Length; i++)
        {
            if (filtered[i] == null) continue;
            if (clean(filtered[i].RowLevelSecurity[spec[0]]) != spec[2 + i])
            {
                changes.Add(spec[0] + ": filtro de " + shortName(filtered[i].Name));
                if (apply) filtered[i].RowLevelSecurity[spec[0]] = spec[2 + i];
            }
        }
    }

    var touched = expressions.Count(p => Model.AllMeasures.First(m => m.Name == p.Key).Expression != p.Value);
    Output((apply ? "APLICADO: " : "VISTA PREVIA: ") + changes.Count + " cambios"
        + (changes.Count > 0 ? "\r\n - " + string.Join("\r\n - ", changes) : "")
        + "\r\nOtras medidas modificadas: " + touched);
}
