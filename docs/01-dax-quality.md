> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.06 — DAX antes y después

Modificadas: 12 · Nuevas: 25 · Eliminadas: 0

## Modificadas

### Late Delivery Rate
Antes:
```dax
VAR ValidDeliveries =
    FILTER (
        '`commercial` `gold` `fact_orders`',
        '`commercial` `gold` `fact_orders`'[order_status] = "delivered"
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_delivered_customer_date] )
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_estimated_delivery_date] )
    )
VAR LateDeliveries =
    COUNTROWS ( FILTER ( ValidDeliveries, '`commercial` `gold` `fact_orders`'[is_late_delivery] = TRUE () ) )
RETURN
    DIVIDE ( LateDeliveries, COUNTROWS ( ValidDeliveries ) )
```
Después:
```dax
VAR ValidDeliveries =
    FILTER (
        '`commercial` `gold` `fact_orders`',
        '`commercial` `gold` `fact_orders`'[order_status] = "delivered"
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_delivered_customer_date] )
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_estimated_delivery_date] )
    )
VAR Deliveries = COUNTROWS ( ValidDeliveries )
VAR LateDeliveries =
    COUNTROWS ( FILTER ( ValidDeliveries, '`commercial` `gold` `fact_orders`'[is_late_delivery] = TRUE () ) )
RETURN
    IF ( Deliveries > 0, DIVIDE ( LateDeliveries, Deliveries ) + 0 )
```

### On-Time Delivery Rate
Antes:
```dax
VAR ValidDeliveries =
    FILTER (
        '`commercial` `gold` `fact_orders`',
        '`commercial` `gold` `fact_orders`'[order_status] = "delivered"
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_delivered_customer_date] )
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_estimated_delivery_date] )
    )
VAR OnTimeDeliveries =
    COUNTROWS ( FILTER ( ValidDeliveries, '`commercial` `gold` `fact_orders`'[is_late_delivery] = FALSE () ) )
RETURN
    DIVIDE ( OnTimeDeliveries, COUNTROWS ( ValidDeliveries ) )
```
Después:
```dax
VAR ValidDeliveries =
    FILTER (
        '`commercial` `gold` `fact_orders`',
        '`commercial` `gold` `fact_orders`'[order_status] = "delivered"
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_delivered_customer_date] )
            && NOT ISBLANK ( '`commercial` `gold` `fact_orders`'[order_estimated_delivery_date] )
    )
VAR Deliveries = COUNTROWS ( ValidDeliveries )
VAR OnTimeDeliveries =
    COUNTROWS ( FILTER ( ValidDeliveries, '`commercial` `gold` `fact_orders`'[is_late_delivery] = FALSE () ) )
RETURN
    IF ( Deliveries > 0, DIVIDE ( OnTimeDeliveries, Deliveries ) + 0 )
```

### Positive Review Rate
Antes:
```dax
DIVIDE ( [Positive Reviews], [Total Reviews] )
```
Después:
```dax
VAR Reviews = [Total Reviews]
RETURN
    IF ( Reviews > 0, DIVIDE ( [Positive Reviews], Reviews ) + 0 )
```

### Negative Review Rate
Antes:
```dax
VAR NegativeReviews =
    CALCULATE (
        [Total Reviews],
        KEEPFILTERS ( '`commercial` `gold` `fact_reviews`'[review_score_group] = "negative" )
    )
RETURN
    DIVIDE ( NegativeReviews, [Total Reviews] )
```
Después:
```dax
VAR Reviews = [Total Reviews]
VAR NegativeReviews =
    CALCULATE (
        [Total Reviews],
        KEEPFILTERS ( '`commercial` `gold` `fact_reviews`'[review_score_group] = "negative" )
    )
RETURN
    IF ( Reviews > 0, DIVIDE ( NegativeReviews, Reviews ) + 0 )
```

### Exact Match Rate
Antes:
```dax
VAR ComparableOrders =
    CALCULATE (
        [Total Orders],
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_items] = TRUE () ),
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_payments] = TRUE () )
    )
RETURN
    DIVIDE ( [Matched Orders], ComparableOrders )
```
Después:
```dax
VAR ComparableOrders =
    CALCULATE (
        [Total Orders],
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_items] = TRUE () ),
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_payments] = TRUE () )
    )
RETURN
    IF ( ComparableOrders > 0, DIVIDE ( [Matched Orders], ComparableOrders ) + 0 )
```

### Merchandise Value PY
Antes:
```dax
VAR AnalysisEndDate = [Analysis End Date]
RETURN
    CALCULATE (
        CALCULATE (
            [Merchandise Value],
            SAMEPERIODLASTYEAR ( '`commercial` `gold` `dim_date`'[date] )
        ),
        KEEPFILTERS ( '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate )
    )
```
Después:
```dax
VAR AnalysisEndDate = [Analysis End Date]
VAR FirstComparableDate = DATE ( 2018, 1, 1 )  -- base de comparación desde enero 2017
RETURN
    CALCULATE (
        CALCULATE (
            [Merchandise Value],
            SAMEPERIODLASTYEAR ( '`commercial` `gold` `dim_date`'[date] )
        ),
        KEEPFILTERS (
            '`commercial` `gold` `dim_date`'[date] >= FirstComparableDate
                && '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
        )
    )
```

### Merchandise Value YoY %
Antes:
```dax
VAR FirstComparableDate = EDATE ( [First Sales Date], 12 )
VAR AnalysisEndDate = [Analysis End Date]
VAR CurrentValue =
    CALCULATE (
        [Merchandise Value],
        KEEPFILTERS (
            '`commercial` `gold` `dim_date`'[date] >= FirstComparableDate
                && '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
        )
    )
VAR PriorValue =
    CALCULATE (
        [Merchandise Value PY],
        KEEPFILTERS (
            '`commercial` `gold` `dim_date`'[date] >= FirstComparableDate
                && '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
        )
    )
RETURN
    IF (
        NOT ISBLANK ( CurrentValue ) && NOT ISBLANK ( PriorValue ),
        DIVIDE ( CurrentValue - PriorValue, PriorValue )
    )
```
Después:
```dax
VAR AnalysisEndDate = [Analysis End Date]
VAR ShownDates =
    FILTER (
        VALUES ( '`commercial` `gold` `dim_date`'[date] ),
        '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate
    )
VAR MinDay = MINX ( ShownDates, '`commercial` `gold` `dim_date`'[date] )
VAR MaxDay = MAXX ( ShownDates, '`commercial` `gold` `dim_date`'[date] )
-- Un solo año natural y base desde enero 2017; nunca un total multianual.
VAR IsComparable = MinDay >= DATE ( 2018, 1, 1 ) && YEAR ( MinDay ) = YEAR ( MaxDay )
RETURN
    IF (
        IsComparable,
        VAR CurrentValue =
            CALCULATE (
                [Merchandise Value],
                KEEPFILTERS ( '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate )
            )
        VAR PriorValue = [Merchandise Value PY]
        RETURN
            IF (
                NOT ISBLANK ( CurrentValue ) && NOT ISBLANK ( PriorValue ),
                DIVIDE ( CurrentValue - PriorValue, PriorValue )
            )
    )
```

### Rolling 3M Merchandise Value PY
Antes:
```dax
VAR AnalysisEndDate = [Analysis End Date]
VAR FirstVisibleDate = MIN ( '`commercial` `gold` `dim_date`'[date] )
VAR AnchorDate = MIN ( MAX ( '`commercial` `gold` `dim_date`'[date] ), AnalysisEndDate )
RETURN
    IF (
        FirstVisibleDate <= AnalysisEndDate,
        CALCULATE (
            [Merchandise Value],
            DATESINPERIOD ( '`commercial` `gold` `dim_date`'[date], EDATE ( AnchorDate, -12 ), -3, MONTH )
        )
    )
```
Después:
```dax
VAR AnalysisEndDate = [Analysis End Date]
VAR FirstVisibleDate = MIN ( '`commercial` `gold` `dim_date`'[date] )
VAR AnchorDate = MIN ( MAX ( '`commercial` `gold` `dim_date`'[date] ), AnalysisEndDate )
VAR PriorWindowStart = EDATE ( AnchorDate, -15 ) + 1
RETURN
    IF (
        FirstVisibleDate <= AnalysisEndDate && PriorWindowStart >= DATE ( 2017, 1, 1 ),
        CALCULATE (
            [Merchandise Value],
            DATESINPERIOD ( '`commercial` `gold` `dim_date`'[date], EDATE ( AnchorDate, -12 ), -3, MONTH )
        )
    )
```

### Rolling 3M Merchandise Value YoY %
Antes:
```dax
VAR FirstSalesDate = [First Sales Date]
VAR AnalysisEndDate = [Analysis End Date]
VAR AnchorDate = MIN ( MAX ( '`commercial` `gold` `dim_date`'[date] ), AnalysisEndDate )
VAR PriorWindowStart = EDATE ( AnchorDate, -15 ) + 1
VAR CurrentValue = [Rolling 3M Merchandise Value]
VAR PriorValue = [Rolling 3M Merchandise Value PY]
RETURN
    IF (
        PriorWindowStart >= FirstSalesDate
            && NOT ISBLANK ( CurrentValue )
            && NOT ISBLANK ( PriorValue ),
        DIVIDE ( CurrentValue - PriorValue, PriorValue )
    )
```
Después:
```dax
VAR CurrentValue = [Rolling 3M Merchandise Value]
VAR PriorValue = [Rolling 3M Merchandise Value PY]  -- en blanco si la base empieza antes de 2017
RETURN
    IF (
        NOT ISBLANK ( CurrentValue ) && NOT ISBLANK ( PriorValue ),
        DIVIDE ( CurrentValue - PriorValue, PriorValue )
    )
```

### Dynamic Sales Rank
> **Revertida en la Activity 2.07:** la versión vigente es la de "Antes". Ver `02-performance-benchmark.md`.

Antes:
```dax
VAR CurrentSales = [Merchandise Value]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( CurrentSales ), BLANK (),
        ISINSCOPE ( '`commercial` `gold` `dim_product`'[product_id] ),
            VAR ProductsInCategory =
                CALCULATETABLE (
                    VALUES ( '`commercial` `gold` `dim_product`'[product_id] ),
                    ALLSELECTED ( '`commercial` `gold` `dim_product`' ),
                    VALUES ( '`commercial` `gold` `dim_product`'[product_category_name_english] )
                )
            RETURN
                RANKX ( ProductsInCategory, [Merchandise Value], CurrentSales, DESC, SKIP ),
        ISINSCOPE ( '`commercial` `gold` `dim_product`'[product_category_name_english] ),
            RANKX (
                ALLSELECTED ( '`commercial` `gold` `dim_product`'[product_category_name_english] ),
                [Merchandise Value], CurrentSales, DESC, SKIP
            ),
        BLANK ()
    )
```
Después:
```dax
VAR CurrentSales = [Merchandise Value]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( CurrentSales ), BLANK (),
        ISINSCOPE ( '`commercial` `gold` `dim_product`'[product_id] ),
            VAR ProductsInCategory =
                CALCULATETABLE (
                    VALUES ( '`commercial` `gold` `dim_product`'[product_id] ),
                    ALLSELECTED ( '`commercial` `gold` `dim_product`' ),
                    VALUES ( '`commercial` `gold` `dim_product`'[product_category_name_english] )
                )
            RETURN
                -- La moneda se resuelve una vez, no en cada producto iterado.
                IF (
                    [Selected Currency] = "USD",
                    RANKX ( ProductsInCategory, [Merchandise Value USD], CurrentSales, DESC, SKIP ),
                    RANKX ( ProductsInCategory, [Merchandise Value BRL], CurrentSales, DESC, SKIP )
                ),
        ISINSCOPE ( '`commercial` `gold` `dim_product`'[product_category_name_english] ),
            RANKX (
                ALLSELECTED ( '`commercial` `gold` `dim_product`'[product_category_name_english] ),
                [Merchandise Value], CurrentSales, DESC, SKIP
            ),
        BLANK ()
    )
```

### Repeat Purchase Rate
Antes:
```dax
DIVIDE ( [Repeat Buyers], [Delivered Buyers] )
```
Después:
```dax
VAR Buyers = [Delivered Buyers]
RETURN
    IF ( Buyers > 0, DIVIDE ( [Repeat Buyers], Buyers ) + 0 )
```

### Paid Amount Comparable BRL
Antes:
```dax
VAR ComparableOrders =
    CALCULATETABLE (
        VALUES ( '`commercial` `gold` `fact_orders`'[order_id] ),
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_items] = TRUE () ),
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_payments] = TRUE () )
    )
RETURN
    CALCULATE ( [Total Paid BRL], TREATAS ( ComparableOrders, '`commercial` `gold` `fact_payments`'[order_id] ) )
```
Después:
```dax
VAR ComparableOrders =
    CALCULATETABLE (
        VALUES ( '`commercial` `gold` `fact_orders`'[order_id] ),
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_items] = TRUE () ),
        KEEPFILTERS ( '`commercial` `gold` `fact_orders`'[has_payments] = TRUE () )
    )
RETURN
    CALCULATE (
        [Total Paid BRL],
        REMOVEFILTERS ( '`commercial` `gold` `fact_payments`'[payment_type] ),
        TREATAS ( ComparableOrders, '`commercial` `gold` `fact_payments`'[order_id] )
    )
```

## Nuevas

### Merchandise Value YoY % Latest Comparable
```dax
VAR AnalysisEndDate = [Analysis End Date]
VAR LatestDate =
    MAXX (
        FILTER ( VALUES ( '`commercial` `gold` `dim_date`'[date] ), '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate ),
        '`commercial` `gold` `dim_date`'[date]
    )
VAR LatestYear = YEAR ( LatestDate )
RETURN
    IF (
        NOT ISBLANK ( LatestDate ),
        CALCULATE ( [Merchandise Value YoY %], KEEPFILTERS ( '`commercial` `gold` `dim_date`'[year] = LatestYear ) )
    )
```

### Comparable Period Label
```dax
VAR AnalysisEndDate = [Analysis End Date]
VAR ShownDates =
    FILTER ( VALUES ( '`commercial` `gold` `dim_date`'[date] ), '`commercial` `gold` `dim_date`'[date] <= AnalysisEndDate )
VAR LatestYear = YEAR ( MAXX ( ShownDates, '`commercial` `gold` `dim_date`'[date] ) )
VAR LatestDates = FILTER ( ShownDates, YEAR ( '`commercial` `gold` `dim_date`'[date] ) = LatestYear )
VAR MinDay = MINX ( LatestDates, '`commercial` `gold` `dim_date`'[date] )
VAR MaxDay = MAXX ( LatestDates, '`commercial` `gold` `dim_date`'[date] )
RETURN
    IF (
        NOT ISBLANK ( MaxDay ) && MinDay >= DATE ( 2018, 1, 1 ),
        FORMAT ( MinDay, "d mmm", "en-US" ) & " - " & FORMAT ( MaxDay, "d mmm yyyy", "en-US" ) & " vs "
            & FORMAT ( EDATE ( MinDay, -12 ), "d mmm", "en-US" ) & " - " & FORMAT ( EDATE ( MaxDay, -12 ), "d mmm yyyy", "en-US" ),
        "No comparable period"
    )
```

### Order Context Is Valid
```dax
IF ( CALCULATE ( COUNTROWS ( VALUES ( dim_order[order_id] ) ), ALLSELECTED ( dim_order ) ) = 1, 1, 0 )
```

### Order Context Message
```dax
IF ( [Order Context Is Valid] = 0, "Select a single order" )
```

### Order Detail ID
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( dim_order[order_id] ) )
```

### Order Detail Status
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( dim_order[order_status] ) )
```

### Order Detail Reconciliation
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( dim_order[reconciliation_status] ) )
```

### Order Detail Customer ID
```dax
IF ( [Order Context Is Valid], CALCULATE ( SELECTEDVALUE ( '`commercial` `gold` `dim_customer`'[customer_unique_id] ), '`commercial` `gold` `fact_orders`' ) )
```

### Order Detail Customer City
```dax
IF ( [Order Context Is Valid], CALCULATE ( SELECTEDVALUE ( '`commercial` `gold` `dim_customer`'[customer_city] ), '`commercial` `gold` `fact_orders`' ) )
```

### Order Detail Customer State
```dax
IF ( [Order Context Is Valid], CALCULATE ( SELECTEDVALUE ( '`commercial` `gold` `dim_customer`'[customer_state] ), '`commercial` `gold` `fact_orders`' ) )
```

### Order Detail Customer ZIP
```dax
IF ( [Order Context Is Valid], CALCULATE ( SELECTEDVALUE ( '`commercial` `gold` `dim_customer`'[customer_zip_code_prefix] ), '`commercial` `gold` `fact_orders`' ) )
```

### Order Detail Purchased
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( '`commercial` `gold` `fact_orders`'[order_purchase_timestamp] ) )
```

### Order Detail Approved
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( '`commercial` `gold` `fact_orders`'[order_approved_at] ) )
```

### Order Detail Shipped
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( '`commercial` `gold` `fact_orders`'[order_delivered_carrier_date] ) )
```

### Order Detail Delivered
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( '`commercial` `gold` `fact_orders`'[order_delivered_customer_date] ) )
```

### Order Detail Estimated
```dax
IF ( [Order Context Is Valid], SELECTEDVALUE ( '`commercial` `gold` `fact_orders`'[order_estimated_delivery_date] ) )
```

### Order Detail Delivery Days
```dax
IF ( [Order Context Is Valid], [Average Delivery Days] )
```

### Order Detail Delay Days
```dax
IF ( [Order Context Is Valid], [Average Delivery Delay Days] )
```

### Order Detail Merchandise BRL
```dax
IF ( [Order Context Is Valid], [Merchandise Value BRL] )
```

### Order Detail Freight BRL
```dax
IF ( [Order Context Is Valid], [Freight Value BRL] )
```

### Order Detail Item Total BRL
```dax
IF ( [Order Context Is Valid], [Total Item Value BRL] )
```

### Order Detail Paid BRL
```dax
IF ( [Order Context Is Valid], [Total Paid BRL] )
```

### Order Detail Net Gap BRL
```dax
IF ( [Order Context Is Valid], [Net Reconciliation Gap BRL] )
```

### Order Detail Review Score
```dax
IF ( [Order Context Is Valid], [Average Review Score] )
```

### Order Detail Data Status
```dax
IF (
    [Order Context Is Valid] = 1,
    VAR Missing =
        IF ( ISEMPTY ( '`commercial` `gold` `fact_sales`' ), "No items · " )
            & IF ( ISEMPTY ( '`commercial` `gold` `fact_payments`' ), "No payments · " )
            & IF ( ISEMPTY ( '`commercial` `gold` `fact_reviews`' ), "No review · " )
    RETURN IF ( Missing = "", "Complete", LEFT ( Missing, LEN ( Missing ) - 3 ) )
)
```

## Cambios PBIR aplicados después (no se añadió `Order Context Message` a las páginas)

### Sales Mix
- `sm_kpi_yoy`: usar `Merchandise Value YoY % Latest Comparable`, quitar el filtro `sm_kpi_yoy_window` y usar `Comparable Period Label` como contexto.
- `sm_matrix_product`: el filtro `sm_matrix_window` (>= 2018-01-01) puede quedarse o quitarse; si se quita, el YoY queda en blanco con varios años. Ajustar el subtítulo según la decisión.

### Executive Overview
- Tendencia con `Merchandise Value PY`: la línea PY ya no existe para 2016-2017.
- Matriz anual: el YoY de 2017 y el total quedan en blanco. Quitar la regla gris y el subtítulo "Grey YoY = partial comparison base".

### Order Details y Order Lookup (prefijos od_ / ol_)
- `*_kpi_merchandise|freight|paid|gap|days|review`: usar `Order Detail Merchandise BRL`, `Freight BRL`, `Paid BRL`, `Net Gap BRL`, `Delivery Days`, `Review Score`; quitar los filtros `od_one_*`.
- `*_table_overview`: `Order Detail ID`, `Status`, `Reconciliation`, `Data Status`.
- `*_table_customer`: `Order Detail Customer ID|City|State|ZIP`; quitar `Total Orders` y las columnas directas.
- `*_table_lifecycle`: `Order Detail Purchased|Approved|Shipped|Delivered|Estimated|Delivery Days|Delay Days`.
- `*_table_items`: `Order Detail Merchandise BRL`, `Freight BRL`, `Item Total BRL` (sin medidas base).
- `*_table_payments`: `Order Detail Paid BRL`.
- `*_table_reviews`: añadir filtro visual `Order Context Is Valid = 1` (o la columna `Order Detail Review Score`).
- Las tarjetas y tablas formadas solo por medidas devuelven una fila en blanco sin pedido; mostrar `Order Context Message` en la página.

## Limitaciones
- Base de comparación fija desde enero de 2017 (`DATE(2018,1,1)` en PY y YoY; `DATE(2017,1,1)` en Rolling 3M PY). 2016 solo tiene 329 pedidos en tres meses sueltos.
- `Merchandise Value YoY %` queda en blanco si la selección abarca más de un año natural.
- `Merchandise Value PY` con varios años seleccionados solo suma la base de las fechas desde 2018.
- `Dynamic Sales Rank`: el benchmark de la Activity 2.07 no muestra mejora (mediana combinada 5406 ms original, 5284,5 ms optimizada, con rangos solapados). Se restauró la original; quedan 11 medidas modificadas.
