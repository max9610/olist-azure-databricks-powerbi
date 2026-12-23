# Gold layer contract

Columns that the semantic model reads from `commercial.gold`.
Generated from the model definition (TMDL). It is **not** pipeline code.

## `dim_customer`

| Column | Model data type |
|---|---|
| `customer_zip_code_prefix` | string |
| `customer_state` | string |
| `customer_id` | string |
| `customer_unique_id` | string |
| `customer_city` | string |
| `geo_key` | string |
| `customer_latitude` | double |
| `customer_longitude` | double |
| `geo_quality_status` | string |
| `geolocation_status` | string |

## `dim_date`

| Column | Model data type |
|---|---|
| `date` | dateTime |
| `date_key` | int64 |
| `year` | int64 |
| `quarter` | int64 |
| `month_number` | int64 |
| `month_name` | string |
| `year_month` | string |
| `year_month_key` | int64 |
| `day_of_month` | int64 |
| `day_name` | string |
| `day_of_week` | int64 |
| `is_weekend` | boolean |

## `dim_product`

| Column | Model data type |
|---|---|
| `product_category_name` | string |
| `product_id` | string |
| `product_name_length` | int64 |
| `product_description_length` | int64 |
| `product_photos_qty` | int64 |
| `product_weight_g` | double |
| `product_length_cm` | double |
| `product_height_cm` | double |
| `product_width_cm` | double |
| `product_category_name_english` | string |
| `translation_source` | string |

## `dim_seller`

| Column | Model data type |
|---|---|
| `seller_zip_code_prefix` | string |
| `seller_state` | string |
| `seller_id` | string |
| `seller_city` | string |
| `geo_key` | string |
| `seller_latitude` | double |
| `seller_longitude` | double |
| `geo_quality_status` | string |
| `geolocation_status` | string |

## `fact_orders`

| Column | Model data type |
|---|---|
| `order_id` | string |
| `customer_id` | string |
| `order_status` | string |
| `order_purchase_timestamp` | dateTime |
| `order_approved_at` | dateTime |
| `order_delivered_carrier_date` | dateTime |
| `order_delivered_customer_date` | dateTime |
| `order_estimated_delivery_date` | dateTime |
| `dq_incomplete_delivery` | boolean |
| `dq_invalid_sequence` | boolean |
| `purchase_date_key` | int64 |
| `approval_date_key` | int64 |
| `carrier_date_key` | int64 |
| `delivery_date_key` | int64 |
| `estimated_delivery_date_key` | int64 |
| `item_count` | int64 |
| `product_amount_brl` | double |
| `freight_amount_brl` | double |
| `expected_amount_brl` | double |
| `product_amount_usd` | double |
| `freight_amount_usd` | double |
| `expected_amount_usd` | double |
| `payment_count` | int64 |
| `paid_amount_brl` | double |
| `payment_type_count` | int64 |
| `has_items` | boolean |
| `has_payments` | boolean |
| `order_count` | int64 |
| `payment_difference_brl` | double |
| `reconciliation_status` | string |
| `delivery_days` | int64 |
| `delivery_delay_days` | int64 |
| `is_late_delivery` | boolean |

## `fact_payments`

| Column | Model data type |
|---|---|
| `purchase_date_key` | int64 |
| `order_id` | string |
| `payment_sequential` | int64 |
| `payment_type` | string |
| `payment_installments` | int64 |
| `payment_value_brl` | double |
| `dq_zero_installments` | boolean |
| `dq_undefined_payment_type` | boolean |
| `is_zero_payment` | boolean |
| `customer_id` | string |
| `order_status` | string |
| `fx_rate` | double |
| `fx_rate_date` | dateTime |
| `fx_is_carried_forward` | boolean |
| `payment_value_usd` | double |
| `payment_count` | int64 |

## `fact_reviews`

| Column | Model data type |
|---|---|
| `order_id` | string |
| `review_id` | string |
| `review_score` | int64 |
| `review_comment_title` | string |
| `review_comment_message` | string |
| `review_creation_date` | dateTime |
| `review_answer_timestamp` | dateTime |
| `dq_invalid_review_sequence` | boolean |
| `customer_id` | string |
| `order_status` | string |
| `purchase_date_key` | int64 |
| `review_creation_date_key` | int64 |
| `review_answer_date_key` | int64 |
| `review_count` | int64 |
| `has_written_comment` | boolean |
| `review_score_group` | string |
| `review_response_days` | int64 |

## `fact_sales`

| Column | Model data type |
|---|---|
| `purchase_date_key` | int64 |
| `order_id` | string |
| `order_item_id` | int64 |
| `product_id` | string |
| `seller_id` | string |
| `shipping_limit_date` | dateTime |
| `price_brl` | double |
| `freight_value_brl` | double |
| `customer_id` | string |
| `order_status` | string |
| `order_purchase_timestamp` | dateTime |
| `shipping_limit_date_key` | int64 |
| `fx_rate` | double |
| `fx_rate_date` | dateTime |
| `fx_is_carried_forward` | boolean |
| `item_total_brl` | double |
| `item_count` | int64 |
| `price_usd` | double |
| `freight_value_usd` | double |
| `item_total_usd` | double |
| `dq_shipping_limit_after_2018` | boolean |
