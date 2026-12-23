> Bitácora histórica del proyecto: describe el estado en la fecha indicada. El estado actual está en el [README](../README.md).

# Activity 2.08 — Best Practice Analyzer

Fecha: 2026-12-23 · Tabular Editor 2.29.0 · reglas de Microsoft (`BPARules.json`, 55.920 bytes, 71 reglas).

## Reproducción
- CLI sobre el modelo abierto, sin guardar: **375** incumplimientos en 24 reglas.
- Sobre una copia, con `te-metadata.csx` aplicado en memoria: **354** en 24 reglas (cifra de partida de la actividad).
- Con `te-metadata.csx` y `te-bpa-safe.csx` en la copia: **313** en 23 reglas (revisión posterior: `review_score` queda visible por usarse como eje y campo en visuales).
- El modelo abierto no se modificó.

## Resumen

| Grupo | Reglas | Incidencias |
|---|---|---|
| A. Metadatos seguros | 6 | 174 |
| B. Requiere validación funcional | 4 | 29 |
| C. Excepción justificada | 14 | 151 |

Severidad BPA: 3 alta, 2 media, 1 baja. "Riesgo" y "Prioridad" son una valoración propia.

## Inventario por regla

| Grupo | Regla | Categoría | Sev. | Objetos | Riesgo | Prioridad | Decisión |
|---|---|---|---|---|---|---|---|
| A | Do not summarize numeric columns | Formatting | 3 | 15 | Bajo | Media | Aplicar: SummarizeBy = None. Ningún visual agrega estas columnas. |
| A | Set IsAvailableInMdx to false on non-attribute columns | Performance | 2 | 43 | Bajo | Baja | No aplicar en bloque: ahorro no medido. Solo en las 10 columnas que se ocultan. |
| A | Hide fact table columns | Formatting | 2 | 10 | Bajo | Media | Aplicar en 9 columnas; review_score se excluye porque se usa como atributo en visuales. |
| A | Visible objects with no description | Maintenance | 1 | 100 | Bajo | Media | Parcial: describir las 8 tablas. Las columnas, solo si habrá usuarios que creen reportes. |
| A | Mark primary keys | Formatting | 1 | 4 | Bajo | Baja | No proponer: las relaciones ya exigen unicidad en el lado uno. |
| A | Add data category for columns | Formatting | 1 | 2 | Bajo | Baja | No proponer: el reporte no usa mapas. |
| B | Do not use floating point data types | Performance | 2 | 26 | Alto | Media | No aplicar ahora: cambia tipos y requiere refresco. Los importes son candidatos a Decimal en una fase de datos. |
| B | Model should have a date table | Performance | 2 | 1 | Medio | Alta | Validar: marcar dim_date por la columna date. Revisar YoY, PY, Rolling 3M y controles. |
| B | Date/calendar tables should be marked as a date table | Performance | 2 | 1 | Medio | Alta | Mismo cambio que la regla anterior. |
| B | Remove unnecessary measures | Maintenance | 2 | 1 | Medio | Baja | First Sales Date quedó sin referencias tras la 2.06. No eliminar sin aprobación. |
| C | Provide format string for measures | Formatting | 3 | 11 | - | - | Excepción: las 11 devuelven texto. |
| C | Whole numbers should be formatted with thousands separators and no decimals | Formatting | 2 | 58 | - | - | Excepción: la regla exige #,0 a toda medida sin $ ni %, incluidas textos, fechas, promedios e importes dinámicos. |
| C | Remove unnecessary columns | Maintenance | 2 | 16 | - | - | Excepción: columnas del contrato Gold y _Measures[MeasureHost]. La regla no mira el reporte (comprobado: ningún visual las usa). No eliminar. |
| C | Percentages should be formatted with thousands separators and 1 decimal | Formatting | 2 | 12 | - | - | Excepción: 2 decimales por decisión (p. ej. Exact Match Rate 99,42 %). |
| C | Inactive relationships that are never activated | DAX Expressions | 2 | 6 | - | - | Excepción: fechas de rol disponibles para análisis futuros. |
| C | Reduce usage of calculated tables | Performance | 2 | 5 | - | - | Excepción: dimensión de pedido y tablas auxiliares; la regla marca cualquier tabla calculada. |
| C | Remove redundant columns in related tables | Performance | 2 | 5 | - | - | Excepción: order_status y reconciliation_status de fact_orders se usan en DAX. |
| C | Use the TREATAS function instead of INTERSECT for virtual relationships | DAX Expressions | 2 | 3 | - | - | Falso positivo: INTERSECT compara conjuntos de compradores, no crea relaciones. |
| C | Hide foreign keys | Formatting | 2 | 3 | - | - | Falso positivo: compara solo el nombre de columna; marca claves del lado uno usadas en visuales. |
| C | Relationship columns should be of integer data type | Formatting | 1 | 14 | - | - | Excepción: las claves de origen son texto; exigiría claves sustitutas en Gold. |
| C | Provide format string for "Date" columns | Formatting | 1 | 8 | - | - | Excepción: exige mm/dd/yyyy, formato regional de EE. UU. |
| C | First letter of objects must be capitalized | Formatting | 1 | 5 | - | - | Excepción: renombrar dim_order rompería DAX y visuales. |
| C | Ensure tables have relationships | Maintenance | 1 | 4 | - | - | Excepción: tablas desconectadas por diseño. |
| C | Provide format string for "Month" columns | Formatting | 1 | 1 | - | - | Excepción: cambiaría el encabezado y el ancho de la matriz de cohortes. |

## Objetos afectados

### Do not summarize numeric columns (15)
- Column '`fact_orders'[expected_amount_brl]
- Column '`fact_orders'[expected_amount_usd]
- Column '`fact_orders'[order_count]
- Column '`fact_orders'[payment_difference_brl]
- Column '`fact_payments'[payment_value_brl]
- Column '`fact_payments'[payment_value_usd]
- Column '`fact_payments'[payment_count]
- Column '`fact_reviews'[review_count]
- Column '`fact_sales'[price_brl]
- Column '`fact_sales'[freight_value_brl]
- Column '`fact_sales'[item_total_brl]
- Column '`fact_sales'[item_count]
- Column '`fact_sales'[price_usd]
- Column '`fact_sales'[freight_value_usd]
- Column '`fact_sales'[item_total_usd]

### Set IsAvailableInMdx to false on non-attribute columns (43)
- Column '`dim_date'[date_key]
- Column '`dim_customer'[customer_id]
- Column '`dim_customer'[geo_key]
- Column '`dim_seller'[geo_key]
- Column '`fact_orders'[order_id]
- Column '`fact_orders'[customer_id]
- Column '`fact_orders'[order_status]
- Column '`fact_orders'[purchase_date_key]
- Column '`fact_orders'[approval_date_key]
- Column '`fact_orders'[carrier_date_key]
- Column '`fact_orders'[delivery_date_key]
- Column '`fact_orders'[estimated_delivery_date_key]
- Column '`fact_orders'[item_count]
- Column '`fact_orders'[product_amount_brl]
- Column '`fact_orders'[freight_amount_brl]
- Column '`fact_orders'[product_amount_usd]
- Column '`fact_orders'[freight_amount_usd]
- Column '`fact_orders'[payment_count]
- Column '`fact_orders'[paid_amount_brl]
- Column '`fact_orders'[payment_type_count]
- Column '`fact_orders'[reconciliation_status]
- Column '`fact_payments'[purchase_date_key]
- Column '`fact_payments'[order_id]
- Column '`fact_payments'[customer_id]
- Column '`fact_payments'[order_status]
- Column '`fact_reviews'[order_id]
- Column '`fact_reviews'[review_id]
- Column '`fact_reviews'[customer_id]
- Column '`fact_reviews'[order_status]
- Column '`fact_reviews'[purchase_date_key]
- Column '`fact_reviews'[review_creation_date_key]
- Column '`fact_reviews'[review_answer_date_key]
- Column '`fact_sales'[purchase_date_key]
- Column '`fact_sales'[order_id]
- Column '`fact_sales'[product_id]
- Column '`fact_sales'[seller_id]
- Column '`fact_sales'[customer_id]
- Column '`fact_sales'[order_status]
- Column '`fact_sales'[order_purchase_timestamp]
- Column '`fact_sales'[shipping_limit_date_key]
- Column 'dim_order'[customer_id]
- Column '_Measures'[MeasureHost]
- Column 'Cohort Month'[Cohort Month Start]

### Hide fact table columns (10)
- Column '`fact_orders'[payment_difference_brl]
- Column '`fact_payments'[payment_value_brl]
- Column '`fact_payments'[payment_value_usd]
- Column '`fact_reviews'[review_score]
- Column '`fact_sales'[price_brl]
- Column '`fact_sales'[freight_value_brl]
- Column '`fact_sales'[item_total_brl]
- Column '`fact_sales'[price_usd]
- Column '`fact_sales'[freight_value_usd]
- Column '`fact_sales'[item_total_usd]

### Visible objects with no description (100)
- Table (Import) '`dim_date'
- Table (Import) '`dim_customer'
- Table (Import) '`dim_seller'
- Table (Import) '`dim_product'
- Table (Import) '`fact_orders'
- Table (Import) '`fact_payments'
- Table (Import) '`fact_reviews'
- Table (Import) '`fact_sales'
- Column '`dim_date'[date]
- Column '`dim_date'[year]
- Column '`dim_date'[quarter]
- Column '`dim_date'[month_number]
- Column '`dim_date'[month_name]
- Column '`dim_date'[year_month]
- Column '`dim_date'[day_of_month]
- Column '`dim_date'[day_name]
- Column '`dim_date'[day_of_week]
- Column '`dim_date'[is_weekend]
- Column '`dim_customer'[customer_zip_code_prefix]
- Column '`dim_customer'[customer_state]
- Column '`dim_customer'[customer_unique_id]
- Column '`dim_customer'[customer_city]
- Column '`dim_customer'[customer_latitude]
- Column '`dim_customer'[customer_longitude]
- Column '`dim_customer'[geo_quality_status]
- Column '`dim_customer'[geolocation_status]
- Column '`dim_seller'[seller_zip_code_prefix]
- Column '`dim_seller'[seller_state]
- Column '`dim_seller'[seller_id]
- Column '`dim_seller'[seller_city]
- Column '`dim_seller'[seller_latitude]
- Column '`dim_seller'[seller_longitude]
- Column '`dim_seller'[geo_quality_status]
- Column '`dim_seller'[geolocation_status]
- Column '`dim_product'[product_category_name]
- Column '`dim_product'[product_id]
- Column '`dim_product'[product_name_length]
- Column '`dim_product'[product_description_length]
- Column '`dim_product'[product_photos_qty]
- Column '`dim_product'[product_weight_g]
- Column '`dim_product'[product_length_cm]
- Column '`dim_product'[product_height_cm]
- Column '`dim_product'[product_width_cm]
- Column '`dim_product'[product_category_name_english]
- Column '`dim_product'[translation_source]
- Column '`fact_orders'[order_purchase_timestamp]
- Column '`fact_orders'[order_approved_at]
- Column '`fact_orders'[order_delivered_carrier_date]
- Column '`fact_orders'[order_delivered_customer_date]
- Column '`fact_orders'[order_estimated_delivery_date]
- Column '`fact_orders'[dq_incomplete_delivery]
- Column '`fact_orders'[dq_invalid_sequence]
- Column '`fact_orders'[expected_amount_brl]
- Column '`fact_orders'[expected_amount_usd]
- Column '`fact_orders'[has_items]
- Column '`fact_orders'[has_payments]
- Column '`fact_orders'[order_count]
- Column '`fact_orders'[payment_difference_brl]
- Column '`fact_orders'[delivery_days]
- Column '`fact_orders'[delivery_delay_days]
- Column '`fact_orders'[is_late_delivery]
- Column '`fact_payments'[payment_sequential]
- Column '`fact_payments'[payment_type]
- Column '`fact_payments'[payment_installments]
- Column '`fact_payments'[payment_value_brl]
- Column '`fact_payments'[dq_zero_installments]
- Column '`fact_payments'[dq_undefined_payment_type]
- Column '`fact_payments'[is_zero_payment]
- Column '`fact_payments'[fx_rate]
- Column '`fact_payments'[fx_rate_date]
- Column '`fact_payments'[fx_is_carried_forward]
- Column '`fact_payments'[payment_value_usd]
- Column '`fact_payments'[payment_count]
- Column '`fact_reviews'[review_score]
- Column '`fact_reviews'[review_comment_title]
- Column '`fact_reviews'[review_comment_message]
- Column '`fact_reviews'[review_creation_date]
- Column '`fact_reviews'[review_answer_timestamp]
- Column '`fact_reviews'[dq_invalid_review_sequence]
- Column '`fact_reviews'[review_count]
- Column '`fact_reviews'[has_written_comment]
- Column '`fact_reviews'[review_score_group]
- Column '`fact_reviews'[review_response_days]
- Column '`fact_sales'[order_item_id]
- Column '`fact_sales'[shipping_limit_date]
- Column '`fact_sales'[price_brl]
- Column '`fact_sales'[freight_value_brl]
- Column '`fact_sales'[fx_rate]
- Column '`fact_sales'[fx_rate_date]
- Column '`fact_sales'[fx_is_carried_forward]
- Column '`fact_sales'[item_total_brl]
- Column '`fact_sales'[item_count]
- Column '`fact_sales'[price_usd]
- Column '`fact_sales'[freight_value_usd]
- Column '`fact_sales'[item_total_usd]
- Column '`fact_sales'[dq_shipping_limit_after_2018]
- Column 'dim_order'[order_id]
- Column 'dim_order'[order_status]
- Column 'dim_order'[reconciliation_status]
- Column 'Currency'[Currency]

### Mark primary keys (4)
- Column '`dim_customer'[customer_id]
- Column '`dim_seller'[seller_id]
- Column '`dim_product'[product_id]
- Column 'dim_order'[order_id]

### Add data category for columns (2)
- Column '`dim_customer'[customer_city]
- Column '`dim_seller'[seller_city]

### Do not use floating point data types (26)
- Column '`dim_customer'[customer_latitude]
- Column '`dim_customer'[customer_longitude]
- Column '`dim_seller'[seller_latitude]
- Column '`dim_seller'[seller_longitude]
- Column '`dim_product'[product_weight_g]
- Column '`dim_product'[product_length_cm]
- Column '`dim_product'[product_height_cm]
- Column '`dim_product'[product_width_cm]
- Column '`fact_orders'[product_amount_brl]
- Column '`fact_orders'[freight_amount_brl]
- Column '`fact_orders'[expected_amount_brl]
- Column '`fact_orders'[product_amount_usd]
- Column '`fact_orders'[freight_amount_usd]
- Column '`fact_orders'[expected_amount_usd]
- Column '`fact_orders'[paid_amount_brl]
- Column '`fact_orders'[payment_difference_brl]
- Column '`fact_payments'[payment_value_brl]
- Column '`fact_payments'[fx_rate]
- Column '`fact_payments'[payment_value_usd]
- Column '`fact_sales'[price_brl]
- Column '`fact_sales'[freight_value_brl]
- Column '`fact_sales'[fx_rate]
- Column '`fact_sales'[item_total_brl]
- Column '`fact_sales'[price_usd]
- Column '`fact_sales'[freight_value_usd]
- Column '`fact_sales'[item_total_usd]

### Model should have a date table (1)
- Model Model

### Date/calendar tables should be marked as a date table (1)
- Table (Import) '`dim_date'

### Remove unnecessary measures (1)
- Measure [First Sales Date]

### Provide format string for measures (11)
- Measure [Selected Currency]
- Measure [Comparable Period Label]
- Measure [Order Context Message]
- Measure [Order Detail ID]
- Measure [Order Detail Status]
- Measure [Order Detail Reconciliation]
- Measure [Order Detail Customer ID]
- Measure [Order Detail Customer City]
- Measure [Order Detail Customer State]
- Measure [Order Detail Customer ZIP]
- Measure [Order Detail Data Status]

### Whole numbers should be formatted with thousands separators and no decimals (58)
- Measure [Total Items]
- Measure [Orders with Items]
- Measure [Total Orders]
- Measure [Delivered Orders]
- Measure [Canceled Orders]
- Measure [Total Payment Records]
- Measure [Unique Buyers]
- Measure [Average Delivery Days]
- Measure [Average Delivery Delay Days]
- Measure [Total Reviews]
- Measure [Average Review Score]
- Measure [Positive Reviews]
- Measure [Matched Orders]
- Measure [Selected Currency]
- Measure [Merchandise Value]
- Measure [Freight Value]
- Measure [Total Item Value]
- Measure [Total Paid]
- Measure [Average Order Value]
- Measure [First Sales Date]
- Measure [Last Sales Date]
- Measure [Merchandise Value PY]
- Measure [Rolling 3M Merchandise Value]
- Measure [Rolling 3M Merchandise Value PY]
- Measure [Dynamic Sales Rank]
- Measure [Delivered Buyers]
- Measure [Repeat Buyers]
- Measure [Delivered Orders by Delivery Date]
- Measure [Average Review Score On-Time]
- Measure [Average Review Score Late]
- Measure [Review Score Impact]
- Measure [Analysis End Date]
- Measure [New Buyers]
- Measure [Returning Buyers]
- Measure [Purchase Frequency]
- Measure [Average Customer Value]
- Measure [Frequent Buyers]
- Measure [Cohort Buyers]
- Measure [Cohort Retained Buyers]
- Measure [Comparable Period Label]
- Measure [Order Context Is Valid]
- Measure [Order Context Message]
- Measure [Order Detail ID]
- Measure [Order Detail Status]
- Measure [Order Detail Reconciliation]
- Measure [Order Detail Customer ID]
- Measure [Order Detail Customer City]
- Measure [Order Detail Customer State]
- Measure [Order Detail Customer ZIP]
- Measure [Order Detail Purchased]
- Measure [Order Detail Approved]
- Measure [Order Detail Shipped]
- Measure [Order Detail Delivered]
- Measure [Order Detail Estimated]
- Measure [Order Detail Delivery Days]
- Measure [Order Detail Delay Days]
- Measure [Order Detail Review Score]
- Measure [Order Detail Data Status]

### Remove unnecessary columns (16)
- Column '`dim_customer'[geo_key]
- Column '`dim_seller'[geo_key]
- Column '`fact_orders'[item_count]
- Column '`fact_orders'[product_amount_brl]
- Column '`fact_orders'[freight_amount_brl]
- Column '`fact_orders'[product_amount_usd]
- Column '`fact_orders'[freight_amount_usd]
- Column '`fact_orders'[payment_count]
- Column '`fact_orders'[paid_amount_brl]
- Column '`fact_orders'[payment_type_count]
- Column '`fact_payments'[order_status]
- Column '`fact_reviews'[review_id]
- Column '`fact_reviews'[order_status]
- Column '`fact_sales'[order_status]
- Column 'dim_order'[customer_id]
- Column '_Measures'[MeasureHost]

### Percentages should be formatted with thousands separators and 1 decimal (12)
- Measure [Late Delivery Rate]
- Measure [On-Time Delivery Rate]
- Measure [Positive Review Rate]
- Measure [Negative Review Rate]
- Measure [Exact Match Rate]
- Measure [Merchandise Value YoY %]
- Measure [Rolling 3M Merchandise Value YoY %]
- Measure [Dynamic Sales Share %]
- Measure [Category Cumulative Sales Share %]
- Measure [Repeat Purchase Rate]
- Measure [Customer Retention Rate]
- Measure [Merchandise Value YoY % Latest Comparable]

### Inactive relationships that are never activated (6)
- Relationship '`fact_orders'[approval_date_key] --> '`dim_date'[date_key]
- Relationship '`fact_orders'[carrier_date_key] --> '`dim_date'[date_key]
- Relationship '`fact_orders'[estimated_delivery_date_key] --> '`dim_date'[date_key]
- Relationship '`fact_sales'[shipping_limit_date_key] --> '`dim_date'[date_key]
- Relationship '`fact_reviews'[review_creation_date_key] --> '`dim_date'[date_key]
- Relationship '`fact_reviews'[review_answer_date_key] --> '`dim_date'[date_key]

### Reduce usage of calculated tables (5)
- Calculated Table 'dim_order'
- Calculated Table '_Measures'
- Calculated Table 'Currency'
- Calculated Table 'Cohort Month'
- Calculated Table 'Month Offset'

### Remove redundant columns in related tables (5)
- Column '`fact_orders'[order_status]
- Column '`fact_orders'[reconciliation_status]
- Column '`fact_payments'[order_status]
- Column '`fact_reviews'[order_status]
- Column '`fact_sales'[order_status]

### Use the TREATAS function instead of INTERSECT for virtual relationships (3)
- Measure [Returning Buyers]
- Measure [Cohort Retained Buyers]
- Measure [Customer Retention Rate]

### Hide foreign keys (3)
- Column '`dim_seller'[seller_id]
- Column '`dim_product'[product_id]
- Column 'dim_order'[order_id]

### Relationship columns should be of integer data type (14)
- Column '`dim_customer'[customer_id]
- Column '`dim_seller'[seller_id]
- Column '`dim_product'[product_id]
- Column '`fact_orders'[order_id]
- Column '`fact_orders'[customer_id]
- Column '`fact_payments'[order_id]
- Column '`fact_payments'[customer_id]
- Column '`fact_reviews'[order_id]
- Column '`fact_reviews'[customer_id]
- Column '`fact_sales'[order_id]
- Column '`fact_sales'[product_id]
- Column '`fact_sales'[seller_id]
- Column '`fact_sales'[customer_id]
- Column 'dim_order'[order_id]

### Provide format string for "Date" columns (8)
- Column '`dim_date'[date]
- Column '`fact_orders'[order_delivered_carrier_date]
- Column '`fact_orders'[order_delivered_customer_date]
- Column '`fact_orders'[order_estimated_delivery_date]
- Column '`fact_payments'[fx_rate_date]
- Column '`fact_reviews'[review_creation_date]
- Column '`fact_sales'[shipping_limit_date]
- Column '`fact_sales'[fx_rate_date]

### First letter of objects must be capitalized (5)
- Calculated Table 'dim_order'
- Column 'dim_order'[order_id]
- Column 'dim_order'[customer_id]
- Column 'dim_order'[order_status]
- Column 'dim_order'[reconciliation_status]

### Ensure tables have relationships (4)
- Calculated Table '_Measures'
- Calculated Table 'Currency'
- Calculated Table 'Cohort Month'
- Calculated Table 'Month Offset'

### Provide format string for "Month" columns (1)
- Column 'Cohort Month'[Cohort Month Start]
