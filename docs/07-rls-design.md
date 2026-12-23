> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.09 — Diseño de RLS por estado del cliente

Fecha: 2026-12-23 · Proyecto: `CommercialAnalytics` original · **Estado: aplicado en Desktop; ver `08-rls-validation.md`.**

**Decisión aprobada:** fecha de análisis global para todos los usuarios, sin dar acceso a datos no autorizados.

## 1. Arquitectura

| Objeto | Tipo | Función |
|---|---|---|
| `security_user_state` | Tabla calculada nueva, oculta, sin relaciones | Permisos usuario–estado |
| `analysis_cutoff` | Tabla calculada nueva, oculta, sin relaciones | Fecha de corte global (una fila) |
| `RLS_Static_SP` | Rol, permiso de lectura | Pruebas del estado SP |
| `RLS_Dynamic` | Rol, permiso de lectura | Usuarios según `USERPRINCIPALNAME ()` |
| `Analysis End Date` | Medida existente que se modifica | Lee `analysis_cutoff` |

Inventario: de 13 a **15 tablas**; siguen 89 medidas y 21 relaciones; de 0 a 2 roles.

## 2. Permisos de prueba

| Usuario | Estados |
|---|---|
| `gerente.usa@example.com` | SP |
| `gerente.europa@example.com` | RJ, MG |
| `gerente.canada@example.com` | PR |
| `invitado@example.com` | Ninguno (sin filas) |

```dax
security_user_state =
DATATABLE (
    "user_principal_name", STRING,
    "customer_state", STRING,
    {
        { "gerente.usa@example.com", "SP" },
        { "gerente.europa@example.com", "RJ" },
        { "gerente.europa@example.com", "MG" },
        { "gerente.canada@example.com", "PR" }
    }
)
```

Se reutilizan las cuentas de un proyecto de práctica anterior. No se crean cuentas ni se modifica ese proyecto.

## 3. Propagación de filtros

Todas las relaciones filtran en una sola dirección, de la dimensión a los hechos.

```text
dim_customer ──► fact_orders, fact_sales, fact_payments, fact_reviews
dim_order    ──► fact_orders, fact_sales, fact_payments, fact_reviews
dim_date     ──► los cuatro hechos
dim_product, dim_seller ──► fact_sales
```

- El filtro de `dim_customer` llega a los cuatro hechos.
- **`dim_order` necesita filtro propio:** no tiene relación con `dim_customer` y los hechos no la filtran de vuelta. Sin él, Order Lookup listaría todos los pedidos con su `customer_id` y estado.
- Order Details y Order Lookup quedan cubiertos por ambos filtros.
- No se filtran `dim_date`, `dim_product`, `dim_seller`, `Currency`, `Cohort Month`, `Month Offset` ni `analysis_cutoff`. No contienen datos de clientes. `dim_seller` sigue mostrando los vendedores.
- Comprobado: 0 filas sin cliente y 0 hechos con un cliente distinto al de su pedido.
- 39 compradores aparecen en más de un estado. Cada usuario calcula recompra y cohortes solo con las compras autorizadas.

## 4. Roles y expresiones DAX

### `RLS_Static_SP`

`dim_customer`
```dax
'`commercial` `gold` `dim_customer`'[customer_state] = "SP"
```

`dim_order`
```dax
dim_order[customer_id]
    IN CALCULATETABLE (
        VALUES ( '`commercial` `gold` `dim_customer`'[customer_id] ),
        '`commercial` `gold` `dim_customer`'[customer_state] = "SP"
    )
```

`security_user_state`
```dax
FALSE ()
```

### `RLS_Dynamic`

`dim_customer`
```dax
VAR CurrentUser = USERPRINCIPALNAME ()
RETURN
    '`commercial` `gold` `dim_customer`'[customer_state]
        IN CALCULATETABLE (
            VALUES ( security_user_state[customer_state] ),
            security_user_state[user_principal_name] = CurrentUser
        )
```

`dim_order`
```dax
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
    dim_order[customer_id] IN AllowedCustomers
```

`security_user_state`
```dax
security_user_state[user_principal_name] = USERPRINCIPALNAME ()
```

No usar `UserName` como nombre de variable: choca con la función `USERNAME` y la expresión falla.

## 5. Fecha de análisis global

### Problema
RLS no se puede anular con DAX. `Last Sales Date` solo vería las ventas autorizadas: `gerente.europa` y `gerente.canada` tienen su última venta el 2018-08-29 y su corte pasaría a 2018-07-31.

### Implementación

**Tabla nueva** (se calcula al refrescar, con todos los datos):
```dax
analysis_cutoff =
VAR LastSale = MAX ( '`commercial` `gold` `fact_sales`'[order_purchase_timestamp] )
VAR LastDay = DATE ( YEAR ( LastSale ), MONTH ( LastSale ), DAY ( LastSale ) )
RETURN
    ROW ( "analysis_end_date", IF ( LastDay = EOMONTH ( LastDay, 0 ), LastDay, EOMONTH ( LastDay, -1 ) ) )
```

**Medida `Analysis End Date`, antes:**
```dax
VAR LastSalesDate = [Last Sales Date]
RETURN
    IF (
        LastSalesDate = EOMONTH ( LastSalesDate, 0 ),
        LastSalesDate,
        EOMONTH ( LastSalesDate, -1 )
    )
```

**Después:**
```dax
CALCULATE (
    MAX ( analysis_cutoff[analysis_end_date] ),
    REMOVEFILTERS ( analysis_cutoff )
)
```

- Conserva la regla: último mes completo, y se actualiza en cada refresco.
- Ningún rol filtra `analysis_cutoff`, a propósito.
- `Last Sales Date` no se modifica; queda oculta y sin uso.
- `Cohort Month` ya calcula este corte con todos los datos, así que ambos siguen alineados.
- Medidas que dependen del corte (9): `Merchandise Value PY`, `Merchandise Value YoY %`, `Merchandise Value YoY % Latest Comparable`, `Rolling 3M Merchandise Value`, `Rolling 3M Merchandise Value PY`, `Rolling 3M Merchandise Value YoY %`, `Comparable Period Label`, `Cohort Retained Buyers`, `Customer Retention Rate`.

### Por qué no debilita la seguridad
- La tabla tiene **una fila y una columna**: una fecha de fin de mes. No contiene clientes, pedidos, estados ni importes.
- No tiene relaciones, así que no puede propagar ni quitar filtros.
- Los filtros de los roles no cambian.
- `REMOVEFILTERS` actúa sobre los filtros de la consulta, no sobre RLS.

**Única información que se comparte:** el último mes completo de todo el conjunto de datos (agosto de 2018). Hoy ya es visible para cualquiera que abra el reporte. Se guarda el fin de mes y no la última venta (2018-09-03), para no revelar la fecha exacta de una venta ajena.

## 6. Resultados esperados

Calculados sobre el modelo actual usando las expresiones como filtros de consulta y redefiniendo la medida dentro de la consulta. **No son todavía una prueba de los roles.**

### Volúmenes e importes (todo el periodo)

| Métrica | usa (= Static SP) | europa | canada | invitado |
|---|---|---|---|---|
| Pedidos, clientes y filas de `dim_order` | 41.746 | 24.487 | 5.045 | 0 |
| Ítems | 47.449 | 27.708 | 5.740 | 0 |
| Pagos | 43.622 | 25.629 | 5.262 | 0 |
| Reseñas | 41.690 | 24.390 | 5.038 | 0 |
| Mercancía BRL | 5,202,955.05 | 3,409,400.70 | 683,083.76 | 0 |
| Mercancía USD | 1,544,045.66 | 1,019,604.77 | 203,466.04 | 0 |
| Pagado BRL | 5,998,226.96 | 4,016,636.95 | 811,156.38 | 0 |

Sin seguridad: 99.441 pedidos y R$ 13,591,643.70.

### Medidas temporales (año 2018, BRL)

| Medida | usa | europa | canada | invitado |
|---|---|---|---|---|
| `Analysis End Date` | 2018-08-31 | 2018-08-31 | 2018-08-31 | 2018-08-31 |
| Mercancía ene–ago 2018 | 2,975,612.23 | 1,763,914.20 | 385,875.82 | en blanco |
| `Merchandise Value PY` | 1,125,213.14 | 786,051.51 | 162,239.87 | en blanco |
| `Merchandise Value YoY %` | +164.45% | +124.40% | +137.84% | en blanco |
| `Rolling 3M Merchandise Value` | 1,066,761.25 | 597,977.93 | 131,039.62 | en blanco |
| `Rolling 3M Merchandise Value YoY %` | +91.40% | +60.26% | +75.49% | en blanco |

`PY` coincide con la suma directa de ene–ago 2017 de los estados de cada usuario. Para `invitado`, `Comparable Period Label` seguirá mostrando el texto del periodo, sin datos.

### Regresión sin seguridad
Con la fecha global, las medidas dependientes dan los mismos resultados por año-mes y por cohorte: 7.644 comparaciones, 0 diferencias.

## 7. Pruebas de acceso

| Prueba | Cómo | Esperado |
|---|---|---|
| Individual | Ver como + `RLS_Dynamic` + usuario | Cifras de la sección 6 |
| Estático | Ver como `RLS_Static_SP` | Igual que `gerente.usa` |
| Múltiples estados | `gerente.europa`, matriz por estado | Solo RJ y MG |
| Denegación | `invitado` | Order Lookup sin pedidos; Order Details vacío |
| Cruce | Buscar un `order_id` de SP como `gerente.europa` | No aparece |
| Permisos | Consultar `security_user_state` | Solo filas propias; ninguna en el rol estático |
| Fecha global | `Analysis End Date` con cada usuario | 2018-08-31 |
| Dos roles (solo para demostrar) | `gerente.europa` en ambos | 66.233 pedidos: se suman |

## 8. Implementación (requiere aprobación)

1. Respaldo del proyecto y del modelo (`.bim`).
2. Script `report-tools/te-rls.csx` con `apply = false` por defecto; revisar la vista previa.
3. Crear `analysis_cutoff`, recalcular y comprobar 2018-08-31.
4. Cambiar `Analysis End Date` y repetir la regresión sin seguridad.
5. Crear `security_user_state` y los dos roles.
6. Guardar, mover una tabla en la vista Modelo, pulsar Ctrl+S y verificar los TMDL.
7. Probar con **Modelado → Ver como**.

No requiere recargar datos desde Databricks; las tablas calculadas solo necesitan recalcularse.

## 9. Power BI Service (fase posterior, con otra aprobación)

- Asignar los cuatro usuarios **solo** a `RLS_Dynamic`. `RLS_Static_SP` queda sin miembros: los roles se suman.
- RLS restringe a los usuarios con rol de **Lector**. Administradores, Miembros y Colaboradores ven todo.
- Dar a los consumidores solo permiso de lectura sobre el modelo.
- `invitado` debe estar en el rol para probar la denegación con reporte vacío.

## 10. Riesgos y límites

- Los roles y las dos tablas no se han creado; falta probarlos con **Ver como** y en el servicio.
- El nombre de usuario del servicio debe coincidir con el de la tabla.
- Cambiar permisos exige editar la tabla calculada y volver a publicar; para producción convendría una tabla en Gold.
- Los correos de prueba quedan escritos en el modelo.
- Cualquier tabla nueva con datos de clientes necesitará su propio filtro o relación.

## Fuentes

- [Row-level security (Microsoft Fabric)](https://learn.microsoft.com/en-us/fabric/security/service-admin-row-level-security): roles aditivos y alcance por rol de área de trabajo.
- [RLS guidance (Power BI)](https://learn.microsoft.com/en-us/power-bi/guidance/rls-guidance): DAX no puede anular RLS; una tabla resumen sin filtro queda visible para todos.
- [endjin: RLS y tablas calculadas](https://endjin.com/blog/powerbi-rls-dax-calculated-tables) (no oficial): las tablas calculadas se evalúan al refrescar, sin RLS.
