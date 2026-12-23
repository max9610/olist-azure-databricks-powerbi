# Databricks notebook source
# MAGIC %md
# MAGIC # Silver Layer — Data Transformation
# MAGIC
# MAGIC ## 01. Source Data Extraction
# MAGIC
# MAGIC Read raw Bronze datasets and prepare them for
# MAGIC cleaning, validation and Delta Lake storage.

# COMMAND ----------

from pyspark.sql import functions as F

bronze_path = "/Volumes/commercial/bronze/raw_files"

# Read source datasets
raw_orders = (
    spark.read
    .option("header", True)
    .csv(f"{bronze_path}/olist/olist_orders_dataset.csv")
)

raw_customers = (
    spark.read
    .option("header", True)
    .csv(f"{bronze_path}/olist/olist_customers_dataset.csv")
)

print("Orders:", raw_orders.count())
print("Customers:", raw_customers.count())

# COMMAND ----------

# MAGIC %md
# MAGIC ## 02. Orders — Data Type Standardization
# MAGIC
# MAGIC Convert lifecycle timestamps into temporal data types
# MAGIC and standardize order status values.

# COMMAND ----------

# Define timestamp columns
date_columns = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date"
]

# Standardize order identifiers and status
silver_orders = (
    raw_orders
    .withColumn("order_id", F.trim(F.col("order_id")))
    .withColumn("customer_id", F.trim(F.col("customer_id")))
    .withColumn("order_status", F.lower(F.trim(F.col("order_status"))))
)

# Convert string columns to timestamps
for column in date_columns:

    silver_orders = silver_orders.withColumn(
        column,
        F.expr(f"try_cast(`{column}` AS TIMESTAMP_NTZ)")
    )

# Inspect transformed schema
silver_orders.printSchema()

display(silver_orders.limit(5))


# COMMAND ----------

# MAGIC %md
# MAGIC ### 02.1. Orders — Transformation Quality Checks
# MAGIC
# MAGIC Validate row counts and detect new null values
# MAGIC introduced during timestamp conversion.
# MAGIC

# COMMAND ----------

# Count rows before and after transformation
bronze_count = raw_orders.count()
silver_count = silver_orders.count()

assert bronze_count == silver_count

print("Bronze rows:", bronze_count)
print("Silver rows:", silver_count)

# Compare null counts before and after conversion
validation = []

for column in date_columns:

    before = raw_orders.filter(F.col(column).isNull()).count()
    after = silver_orders.filter(F.col(column).isNull()).count()

    validation.append((
        column,
        before,
        after,
        after - before
    ))

# Display validation report
df_orders_validation = spark.createDataFrame(
    validation,
    ["column", "bronze_nulls", "silver_nulls", "new_nulls"]
)

display(df_orders_validation)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 02.2. Orders — Business Data Quality Rules
# MAGIC
# MAGIC Identify incomplete delivered orders and inconsistent
# MAGIC chronological sequences without deleting source records.

# COMMAND ----------

# Identify missing lifecycle dates in delivered orders
incomplete_delivery = (
    (F.col("order_status") == "delivered") &
    (
        F.col("order_approved_at").isNull() |
        F.col("order_delivered_carrier_date").isNull() |
        F.col("order_delivered_customer_date").isNull()
    )
)

# Identify inconsistent chronological sequences
invalid_sequence = (
    (F.col("order_approved_at") < F.col("order_purchase_timestamp")) |
    (F.col("order_delivered_carrier_date") < F.col("order_purchase_timestamp")) |
    (F.col("order_delivered_customer_date") < F.col("order_purchase_timestamp")) |
    (F.col("order_delivered_customer_date") < F.col("order_delivered_carrier_date"))
)

# Add data quality flags
silver_orders = (
    silver_orders
    .withColumn(
        "dq_incomplete_delivery",
        F.coalesce(incomplete_delivery, F.lit(False))
    )
    .withColumn(
        "dq_invalid_sequence",
        F.coalesce(invalid_sequence, F.lit(False))
    )
)

# Summarize quality issues
display(
    silver_orders.agg(
        F.count("*").alias("total_orders"),
        F.count(F.when(F.col("dq_incomplete_delivery"), 1))
         .alias("incomplete_deliveries"),
        F.count(F.when(F.col("dq_invalid_sequence"), 1))
         .alias("invalid_sequences")
    )
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 02.3. Orders — Delta Table Persistence
# MAGIC
# MAGIC Validate primary key integrity and record counts before
# MAGIC persisting the transformed orders dataset as a managed
# MAGIC Delta table in the Silver layer.
# MAGIC
# MAGIC Data quality flags are retained for downstream analysis.
# MAGIC

# COMMAND ----------

# Validate record count and primary key integrity
expected_rows = raw_orders.count()

stats = silver_orders.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("order_id").alias("unique_keys"),
    F.count(
        F.when(
            F.col("order_id").isNull() |
            (F.col("order_id") == ""),
            1
        )
    ).alias("invalid_keys")
).first()

assert stats["total_rows"] == expected_rows
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_keys"] == 0

# Persist the Silver Delta table
table_name = "commercial.silver.orders"

silver_orders.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify the persisted table
saved_orders = spark.table(table_name)

saved_count = saved_orders.count()

assert saved_count == expected_rows

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_orders.columns))
print("Validation: PASSED")

display(saved_orders.limit(5))


# COMMAND ----------

# MAGIC %md
# MAGIC ## 03. Customers — Data Standardization
# MAGIC
# MAGIC - Standardize customer identifiers.
# MAGIC - Normalize ZIP code prefixes to five digits.
# MAGIC - Standardize city and state names.
# MAGIC - Preserve customer identity and source granularity.

# COMMAND ----------

# Standardize customer identifiers and geographical fields
silver_customers = (
    raw_customers
    .withColumn("customer_id", F.trim(F.col("customer_id")))
    .withColumn("customer_unique_id", F.trim(F.col("customer_unique_id")))
    .withColumn("customer_city", F.lower(F.trim(F.col("customer_city"))))
    .withColumn("customer_state", F.upper(F.trim(F.col("customer_state"))))
    .withColumn("customer_zip_code_prefix", F.trim(F.col("customer_zip_code_prefix")))
)

# Standardize ZIP code prefixes
silver_customers = silver_customers.withColumn(
    "customer_zip_code_prefix",
    F.when(
        F.col("customer_zip_code_prefix").rlike("^[0-9]{1,5}$"),
        F.lpad(F.col("customer_zip_code_prefix"), 5, "0")
    ).otherwise(F.col("customer_zip_code_prefix"))
)

# Inspect transformed data
silver_customers.printSchema()

display(silver_customers.limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 03.1. Customers — Identity and Granularity Analysis
# MAGIC
# MAGIC Analyze the difference between order-level customer
# MAGIC identifiers and unique buyer identifiers.
# MAGIC
# MAGIC Identify returning buyers while preserving the
# MAGIC original dataset granularity.

# COMMAND ----------

# Compare customer identifier cardinality
df_customer_identity = silver_customers.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("customer_id").alias("unique_customer_ids"),
    F.countDistinct("customer_unique_id").alias("unique_buyers")
)

display(df_customer_identity)

# Identify buyers associated with multiple customer IDs
df_repeat_customers = (
    silver_customers
    .filter(
        F.col("customer_unique_id").isNotNull() &
        (F.col("customer_unique_id") != "")
    )
    .groupBy("customer_unique_id")
    .agg(
        F.countDistinct("customer_id").alias("customer_ids")
    )
    .filter(F.col("customer_ids") > 1)
    .orderBy(F.desc("customer_ids"))
)

display(df_repeat_customers.limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 03.2. Customers — Data Quality Validation
# MAGIC
# MAGIC - Validate record count and primary key integrity.
# MAGIC - Identify missing buyer identifiers.
# MAGIC - Validate geographical field formats.
# MAGIC - Verify referential integrity with the Silver orders table.
# MAGIC - Quantify returning buyers.

# COMMAND ----------

# Validate customer data quality
df_customer_validation = silver_customers.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("customer_id").alias("unique_keys"),

    F.count(F.when(
        F.col("customer_id").isNull() |
        (F.col("customer_id") == ""), 1
    )).alias("invalid_customer_ids"),

    F.count(F.when(
        F.col("customer_unique_id").isNull() |
        (F.col("customer_unique_id") == ""), 1
    )).alias("invalid_buyer_ids"),

    F.count(F.when(
        F.col("customer_zip_code_prefix").isNull() |
        ~F.col("customer_zip_code_prefix").rlike("^[0-9]{5}$"), 1
    )).alias("invalid_zip_codes"),

    F.count(F.when(
        F.col("customer_city").isNull() |
        (F.col("customer_city") == ""), 1
    )).alias("invalid_cities"),

    F.count(F.when(
        F.col("customer_state").isNull() |
        ~F.col("customer_state").rlike("^[A-Z]{2}$"), 1
    )).alias("invalid_state_formats")
)

display(df_customer_validation)

# Validate referential integrity
saved_orders = spark.table("commercial.silver.orders")

orphan_orders = saved_orders.join(
    silver_customers.select("customer_id"),
    on="customer_id",
    how="left_anti"
).count()

# Quantify returning buyers
repeat_buyer_count = df_repeat_customers.count()

print("Orphan orders:", orphan_orders)
print("Returning buyers:", repeat_buyer_count)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 03.3. Customers — Delta Table Persistence
# MAGIC
# MAGIC Validate data quality and referential integrity before
# MAGIC persisting customers as a managed Delta table.

# COMMAND ----------

# Validate data quality before persistence
stats = df_customer_validation.first()

assert stats["total_rows"] == raw_customers.count()
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_customer_ids"] == 0
assert stats["invalid_buyer_ids"] == 0
assert stats["invalid_zip_codes"] == 0
assert stats["invalid_cities"] == 0
assert stats["invalid_state_formats"] == 0
assert orphan_orders == 0

# Persist the Silver Delta table
table_name = "commercial.silver.customers"

silver_customers.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify the persisted table
saved_customers = spark.table(table_name)

saved_count = saved_customers.count()

assert saved_count == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_customers.columns))
print("Validation: PASSED")

display(saved_customers.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Session Summary — Orders and Customers
# MAGIC
# MAGIC ### Completed Delta Tables
# MAGIC - commercial.silver.orders
# MAGIC - commercial.silver.customers
# MAGIC
# MAGIC ### Key Findings
# MAGIC - 99,441 orders.
# MAGIC - 23 incomplete delivery records.
# MAGIC - 189 invalid chronological sequences.
# MAGIC - 96,096 unique buyers.
# MAGIC - Zero orphan orders after transformation.
# MAGIC
# MAGIC ### Data Engineering Decisions
# MAGIC - Preserve source granularity.
# MAGIC - Retain data quality flags.
# MAGIC - Enforce quality gates before persistence.
# MAGIC - Use full snapshot Delta writes.
# MAGIC
# MAGIC ### Next Steps
# MAGIC - Transform order_items.
# MAGIC - Transform order_payments.
# MAGIC - Validate transactional and monetary data.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 04. Order Items — Data Transformation
# MAGIC
# MAGIC ### 04.1. Source Data Extraction
# MAGIC
# MAGIC Load order-level item records from the Bronze layer
# MAGIC and inspect their original structure before applying
# MAGIC data type standardization.

# COMMAND ----------

from pyspark.sql import functions as F

# Define Bronze source path
bronze_path = "/Volumes/commercial/bronze/raw_files"

# Extract order items
raw_order_items = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .csv(f"{bronze_path}/olist/olist_order_items_dataset.csv")
)

# Inspect source data
raw_order_items.printSchema()

print("Total records:", raw_order_items.count())
print("Total columns:", len(raw_order_items.columns))

display(raw_order_items.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 04.2. Order Items — Data Type Standardization
# MAGIC
# MAGIC - Standardize order, product and seller identifiers.
# MAGIC - Convert item sequences to integers.
# MAGIC - Convert shipping deadlines to timestamp_ntz.
# MAGIC - Convert monetary values to fixed-precision decimals.

# COMMAND ----------

# Standardize identifiers
silver_order_items = (
    raw_order_items
    .withColumn("order_id", F.trim(F.col("order_id")))
    .withColumn("product_id", F.trim(F.col("product_id")))
    .withColumn("seller_id", F.trim(F.col("seller_id")))
)

# Define target data types
column_types = {
    "order_item_id": "INT",
    "shipping_limit_date": "TIMESTAMP_NTZ",
    "price": "DECIMAL(18,2)",
    "freight_value": "DECIMAL(18,2)"
}

# Apply safe data type conversions
for column, data_type in column_types.items():
    silver_order_items = silver_order_items.withColumn(
        column,
        F.expr(f"try_cast(trim(`{column}`) AS {data_type})")
    )

# Inspect transformed data
silver_order_items.printSchema()

display(silver_order_items.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 04.3. Order Items — Conversion Quality Checks
# MAGIC
# MAGIC - Verify record count preservation.
# MAGIC - Detect null values introduced by type conversions.
# MAGIC - Validate original monetary formats before accepting
# MAGIC   two-decimal precision.

# COMMAND ----------

# Validate record count
bronze_count = raw_order_items.count()
silver_count = silver_order_items.count()

assert bronze_count == silver_count

print("Bronze records:", bronze_count)
print("Silver records:", silver_count)

# Compare null counts before and after conversion
validation = []

for column in column_types.keys():

    before = raw_order_items.filter(
        F.col(column).isNull()
    ).count()

    after = silver_order_items.filter(
        F.col(column).isNull()
    ).count()

    validation.append(
        (column, before, after, after - before)
    )

df_item_conversion = spark.createDataFrame(
    validation,
    ["column", "bronze_nulls", "silver_nulls", "new_nulls"]
)

display(df_item_conversion)

# Validate original monetary formats
money_pattern = r"^[+-]?[0-9]+(\.[0-9]{1,2})?$"

df_money_validation = raw_order_items.agg(

    F.count(F.when(
        F.col("price").isNotNull() &
        ~F.trim(F.col("price")).rlike(money_pattern), 1
    )).alias("invalid_price_formats"),

    F.count(F.when(
        F.col("freight_value").isNotNull() &
        ~F.trim(F.col("freight_value")).rlike(money_pattern), 1
    )).alias("invalid_freight_formats")

)

display(df_money_validation)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 04.4. Order Items — Integrity and Business Rules
# MAGIC
# MAGIC - Validate composite primary key uniqueness.
# MAGIC - Detect invalid identifiers and missing shipping dates.
# MAGIC - Identify invalid monetary values.
# MAGIC - Verify referential integrity with orders, products
# MAGIC   and sellers.
# MAGIC   

# COMMAND ----------

# Validate composite keys and business rules
df_item_quality = silver_order_items.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct(
        "order_id", "order_item_id"
    ).alias("unique_composite_keys"),

    F.count(F.when(
        F.col("order_id").isNull() |
        (F.col("order_id") == "") |
        F.col("order_item_id").isNull() |
        (F.col("order_item_id") <= 0), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        F.col("shipping_limit_date").isNull(), 1
    )).alias("missing_shipping_dates"),

    F.count(F.when(
        F.col("price").isNull() |
        (F.col("price") < 0), 1
    )).alias("invalid_prices"),

    F.count(F.when(
        F.col("freight_value").isNull() |
        (F.col("freight_value") < 0), 1
    )).alias("invalid_freight"),

    F.count(F.when(
        F.col("price") == 0, 1
    )).alias("zero_prices"),

    F.count(F.when(
        F.col("freight_value") == 0, 1
    )).alias("zero_freight")
)

display(df_item_quality)

# Prepare parent table keys
parent_keys = {
    "order_id": spark.table(
        "commercial.silver.orders"
    ).select("order_id"),

    "product_id": spark.read.option("header", True)
        .csv(f"{bronze_path}/olist/olist_products_dataset.csv")
        .select(F.trim(F.col("product_id")).alias("product_id")),

    "seller_id": spark.read.option("header", True)
        .csv(f"{bronze_path}/olist/olist_sellers_dataset.csv")
        .select(F.trim(F.col("seller_id")).alias("seller_id"))
}

# Validate referential integrity
item_orphans = {}

for key, parent_df in parent_keys.items():

    orphan_count = silver_order_items.join(
        parent_df,
        on=key,
        how="left_anti"
    ).count()

    item_orphans[key] = orphan_count

display(spark.createDataFrame(
    list(item_orphans.items()),
    ["foreign_key", "orphan_rows"]
))


# COMMAND ----------

# MAGIC %md
# MAGIC ### 04.5. Order Items — Delta Table Persistence
# MAGIC
# MAGIC Enforce data quality gates before persisting the dataset
# MAGIC as a managed Delta table.
# MAGIC
# MAGIC Preserve zero-valued freight records and validate
# MAGIC the persisted record count.
# MAGIC

# COMMAND ----------

# Retrieve validation results
stats = df_item_quality.first()
money_stats = df_money_validation.first()

# Enforce structural and business quality gates
assert stats["total_rows"] == bronze_count
assert stats["total_rows"] == stats["unique_composite_keys"]
assert stats["invalid_keys"] == 0
assert stats["missing_shipping_dates"] == 0
assert stats["invalid_prices"] == 0
assert stats["invalid_freight"] == 0

# Enforce conversion and monetary quality gates
assert df_item_conversion.filter(
    F.col("new_nulls") != 0
).count() == 0

assert money_stats["invalid_price_formats"] == 0
assert money_stats["invalid_freight_formats"] == 0

# Enforce referential integrity
assert all(count == 0 for count in item_orphans.values())

# Persist the Delta table
table_name = "commercial.silver.order_items"

silver_order_items.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_order_items = spark.table(table_name)

saved_count = saved_order_items.count()

assert saved_count == bronze_count

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_order_items.columns))
print("Validation: PASSED")

display(saved_order_items.limit(5))


# COMMAND ----------

# MAGIC %md
# MAGIC ## 05. Order Payments — Data Transformation
# MAGIC
# MAGIC ### 05.1. Extraction and Data Type Standardization
# MAGIC
# MAGIC Extract payment transactions, standardize identifiers
# MAGIC and payment methods, and convert numerical fields
# MAGIC to their appropriate data types.

# COMMAND ----------

# Extract payment transactions
raw_order_payments = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .csv(f"{bronze_path}/olist/olist_order_payments_dataset.csv")
)

# Standardize identifiers and payment methods
silver_order_payments = (
    raw_order_payments
    .withColumn("order_id", F.trim(F.col("order_id")))
    .withColumn("payment_type", F.lower(F.trim(F.col("payment_type"))))
)

# Define target data types
payment_column_types = {
    "payment_sequential": "INT",
    "payment_installments": "INT",
    "payment_value": "DECIMAL(18,2)"
}

# Apply data type conversions
for column, data_type in payment_column_types.items():
    silver_order_payments = silver_order_payments.withColumn(
        column,
        F.expr(f"try_cast(trim(`{column}`) AS {data_type})")
    )

# Inspect transformed data
silver_order_payments.printSchema()

print("Bronze records:", raw_order_payments.count())
print("Silver records:", silver_order_payments.count())

display(silver_order_payments.limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 05.2. Payments — Quality and Business Validation
# MAGIC
# MAGIC Validate composite keys, payment methods, installments,
# MAGIC monetary values and referential integrity.
# MAGIC
# MAGIC Analyze payment distribution and identify exceptions.

# COMMAND ----------

# Validate structural and business rules
df_payment_quality = silver_order_payments.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct(
        "order_id", "payment_sequential"
    ).alias("unique_composite_keys"),

    F.count(F.when(
        F.col("order_id").isNull() |
        (F.col("order_id") == "") |
        F.col("payment_sequential").isNull() |
        (F.col("payment_sequential") <= 0), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        F.col("payment_type").isNull() |
        (F.col("payment_type") == ""), 1
    )).alias("invalid_payment_types"),

    F.count(F.when(
        F.col("payment_installments").isNull() |
        (F.col("payment_installments") < 0), 1
    )).alias("invalid_installments"),

    F.count(F.when(
        F.col("payment_value").isNull() |
        (F.col("payment_value") < 0), 1
    )).alias("invalid_payment_values")
)

display(df_payment_quality)

# Validate original monetary format
payment_format_errors = raw_order_payments.filter(
    F.col("payment_value").isNotNull() &
    ~F.trim(F.col("payment_value")).rlike(
        r"^[+-]?[0-9]+(\.[0-9]{1,2})?$"
    )
).count()

# Validate referential integrity
orphan_payments = silver_order_payments.join(
    spark.table("commercial.silver.orders").select("order_id"),
    on="order_id",
    how="left_anti"
).count()

print("Invalid monetary formats:", payment_format_errors)
print("Orphan payments:", orphan_payments)

# Analyze payment methods
df_payment_distribution = (
    silver_order_payments
    .groupBy("payment_type")
    .agg(
        F.count("*").alias("payment_records"),
        F.sum("payment_value").alias("total_payment_value"),
        F.count(F.when(
            F.col("payment_value") == 0, 1
        )).alias("zero_payments"),
        F.count(F.when(
            F.col("payment_installments") == 0, 1
        )).alias("zero_installments")
    )
    .orderBy(F.desc("total_payment_value"))
)

display(df_payment_distribution)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 05.3. Payment Exceptions and Delta Persistence
# MAGIC
# MAGIC Preserve payment exceptions through explicit indicators.
# MAGIC Enforce quality gates and persist the validated
# MAGIC payment dataset as a managed Delta table.

# COMMAND ----------

# Enforce quality gates
stats = df_payment_quality.first()

assert stats["total_rows"] == raw_order_payments.count()
assert stats["total_rows"] == stats["unique_composite_keys"]

quality_checks = [
    "invalid_keys",
    "invalid_payment_types",
    "invalid_installments",
    "invalid_payment_values"
]

assert all(stats[check] == 0 for check in quality_checks)
assert payment_format_errors == 0
assert orphan_payments == 0

# Preserve payment exceptions
silver_order_payments = (
    silver_order_payments
    .withColumn(
        "dq_zero_installments",
        F.col("payment_installments") == 0
    )
    .withColumn(
        "dq_undefined_payment_type",
        F.col("payment_type") == "not_defined"
    )
    .withColumn(
        "is_zero_payment",
        F.col("payment_value") == 0
    )
)

# Persist the Delta table
table_name = "commercial.silver.order_payments"

silver_order_payments.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_order_payments = spark.table(table_name)

saved_count = saved_order_payments.count()

assert saved_count == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_order_payments.columns))
print("Validation: PASSED")

display(saved_order_payments.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 06. Cross-Table Monetary Reconciliation
# MAGIC
# MAGIC ### 06.1. Order-Level Reconciliation
# MAGIC
# MAGIC Aggregate order items and payment transactions
# MAGIC to a common order-level granularity.
# MAGIC
# MAGIC Compare expected order amounts against recorded payments
# MAGIC while preserving orders with missing items or payments.

# COMMAND ----------

# Aggregate items at order level
items_by_order = (
    spark.table("commercial.silver.order_items")
    .groupBy("order_id")
    .agg(
        F.count("*").alias("item_count"),
        F.sum("price").alias("product_amount"),
        F.sum("freight_value").alias("freight_amount")
    )
    .withColumn(
        "expected_total",
        F.col("product_amount") + F.col("freight_amount")
    )
)

# Aggregate payments at order level
payments_by_order = (
    spark.table("commercial.silver.order_payments")
    .groupBy("order_id")
    .agg(
        F.count("*").alias("payment_count"),
        F.sum("payment_value").alias("paid_total")
    )
)

# Reconcile both datasets using orders as the base
df_order_reconciliation = (
    spark.table("commercial.silver.orders")
    .select("order_id", "order_status")
    .join(items_by_order, on="order_id", how="left")
    .join(payments_by_order, on="order_id", how="left")
    .withColumn(
        "payment_difference",
        F.col("paid_total") - F.col("expected_total")
    )
    .withColumn(
        "reconciliation_status",
        F.when(
            F.col("item_count").isNull() &
            F.col("payment_count").isNull(),
            "missing_items_and_payments"
        )
        .when(F.col("item_count").isNull(), "missing_items")
        .when(F.col("payment_count").isNull(), "missing_payments")
        .when(F.col("payment_difference") == 0, "matched")
        .when(F.col("payment_difference") > 0, "payment_above_items")
        .otherwise("payment_below_items")
    )
)

# Summarize reconciliation results
df_reconciliation_summary = (
    df_order_reconciliation
    .groupBy("reconciliation_status")
    .agg(
        F.count("*").alias("total_orders"),
        F.sum("expected_total").alias("expected_amount"),
        F.sum("paid_total").alias("paid_amount"),
        F.sum("payment_difference").alias("net_difference"),
        F.sum(F.abs(F.col("payment_difference")))
            .alias("absolute_difference")
    )
    .orderBy(F.desc("total_orders"))
)

display(df_reconciliation_summary)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 06.2. Reconciliation Exception Analysis
# MAGIC
# MAGIC Analyze reconciliation exceptions by order status
# MAGIC and classify monetary differences by magnitude.
# MAGIC
# MAGIC Preserve discrepancies for further business review.

# COMMAND ----------

# Identify reconciliation exceptions
df_reconciliation_exceptions = df_order_reconciliation.filter(
    F.col("reconciliation_status") != "matched"
)

# Analyze exceptions by order status
df_exception_status = (
    df_reconciliation_exceptions
    .groupBy("reconciliation_status", "order_status")
    .agg(
        F.count("*").alias("total_orders"),
        F.sum("expected_total").alias("expected_amount"),
        F.sum("paid_total").alias("paid_amount"),
        F.sum("payment_difference").alias("net_difference")
    )
    .orderBy(
        "reconciliation_status",
        F.desc("total_orders")
    )
)

display(df_exception_status)

# Classify differences by magnitude
df_difference_bands = (
    df_reconciliation_exceptions
    .filter(
        F.col("reconciliation_status").isin(
            "payment_above_items",
            "payment_below_items"
        )
    )
    .withColumn(
        "absolute_difference",
        F.abs(F.col("payment_difference"))
    )
    .withColumn(
        "difference_band",
        F.when(
            F.col("absolute_difference") <= F.lit("0.01").cast("decimal(18,2)"),
            "Up to 0.01"
        )
        .when(F.col("absolute_difference") <= 1, "0.01 to 1.00")
        .when(F.col("absolute_difference") <= 10, "1.00 to 10.00")
        .otherwise("Above 10.00")
    )
    .groupBy("reconciliation_status", "difference_band")
    .agg(
        F.count("*").alias("total_orders"),
        F.sum("absolute_difference").alias("total_difference")
    )
    .orderBy(
        "reconciliation_status",
        F.desc("total_orders")
    )
)

display(df_difference_bands)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 07. Order Reviews — Data Transformation
# MAGIC
# MAGIC ### 07.1. Extraction and Data Type Standardization
# MAGIC
# MAGIC Load customer reviews using multiline CSV parsing.
# MAGIC Standardize identifiers, review scores and timestamps
# MAGIC while preserving original customer comments.

# COMMAND ----------

# Extract reviews with multiline text support
raw_order_reviews = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .option("multiLine", True)
    .option("escape", '"')
    .csv(f"{bronze_path}/olist/olist_order_reviews_dataset.csv")
)

# Standardize identifiers
silver_order_reviews = (
    raw_order_reviews
    .withColumn("review_id", F.trim(F.col("review_id")))
    .withColumn("order_id", F.trim(F.col("order_id")))
)

# Define target data types
review_column_types = {
    "review_score": "INT",
    "review_creation_date": "TIMESTAMP_NTZ",
    "review_answer_timestamp": "TIMESTAMP_NTZ"
}

# Apply conversions
for column, data_type in review_column_types.items():
    silver_order_reviews = silver_order_reviews.withColumn(
        column,
        F.expr(f"try_cast(trim(`{column}`) AS {data_type})")
    )

# Inspect transformed data
silver_order_reviews.printSchema()

print("Bronze records:", raw_order_reviews.count())
print("Silver records:", silver_order_reviews.count())

display(silver_order_reviews.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 07.2. Review Quality Validation and Persistence
# MAGIC
# MAGIC Validate composite keys, review score ranges,
# MAGIC timestamp consistency and referential integrity.
# MAGIC
# MAGIC Preserve optional comments and chronological exceptions.
# MAGIC Persist the validated dataset as a managed Delta table.
# MAGIC

# COMMAND ----------

# Flag chronological inconsistencies
silver_order_reviews = silver_order_reviews.withColumn(
    "dq_invalid_review_sequence",
    F.coalesce(
        F.col("review_answer_timestamp") <
        F.col("review_creation_date"),
        F.lit(False)
    )
)

# Validate review quality
df_review_quality = silver_order_reviews.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct(
        "review_id", "order_id"
    ).alias("unique_composite_keys"),

    F.countDistinct("order_id").alias("reviewed_orders"),

    F.count(F.when(
        F.col("review_id").isNull() |
        (F.col("review_id") == "") |
        F.col("order_id").isNull() |
        (F.col("order_id") == ""), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        F.col("review_score").isNull() |
        ~F.col("review_score").between(1, 5), 1
    )).alias("invalid_scores"),

    F.count(F.when(
        F.col("review_creation_date").isNull() |
        F.col("review_answer_timestamp").isNull(), 1
    )).alias("missing_dates"),

    F.count(F.when(
        F.col("dq_invalid_review_sequence"), 1
    )).alias("invalid_sequences"),

    F.count("review_comment_message").alias("written_comments")
)

display(df_review_quality)

# Validate referential integrity
orphan_reviews = silver_order_reviews.join(
    spark.table("commercial.silver.orders").select("order_id"),
    on="order_id",
    how="left_anti"
).count()

print("Orphan reviews:", orphan_reviews)

# Enforce quality gates
stats = df_review_quality.first()

assert stats["total_rows"] == raw_order_reviews.count()
assert stats["total_rows"] == stats["unique_composite_keys"]

assert all(
    stats[check] == 0
    for check in [
        "invalid_keys",
        "invalid_scores",
        "missing_dates"
    ]
)

assert orphan_reviews == 0

# Persist Delta table
table_name = "commercial.silver.order_reviews"

silver_order_reviews.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_order_reviews = spark.table(table_name)
saved_count = saved_order_reviews.count()

assert saved_count == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_order_reviews.columns))
print("Validation: PASSED")

# Analyze review score distribution
display(
    saved_order_reviews
    .groupBy("review_score")
    .count()
    .orderBy("review_score")
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 08. Products — Data Transformation
# MAGIC
# MAGIC ### 08.1. Extraction and Data Standardization
# MAGIC
# MAGIC Standardize product identifiers and categories.
# MAGIC Correct source column naming errors.
# MAGIC Convert descriptive metrics and physical measurements
# MAGIC while preserving missing product attributes.

# COMMAND ----------

# Extract product records
raw_products = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .csv(f"{bronze_path}/olist/olist_products_dataset.csv")
)

# Standardize column names and identifiers
silver_products = (
    raw_products
    .withColumnRenamed("product_name_lenght", "product_name_length")
    .withColumnRenamed(
        "product_description_lenght",
        "product_description_length"
    )
    .withColumn("product_id", F.trim(F.col("product_id")))
    .withColumn(
        "product_category_name",
        F.lower(F.trim(F.col("product_category_name")))
    )
)

# Define integer columns
integer_columns = [
    "product_name_length",
    "product_description_length",
    "product_photos_qty"
]

# Normalize integer-like values before conversion
for column in integer_columns:

    silver_products = silver_products.withColumn(
        column,
        F.regexp_replace(F.trim(F.col(column)), r"\.0+$", "")
    )

    silver_products = silver_products.withColumn(
        column,
        F.expr(f"try_cast(`{column}` AS INT)")
    )

# Convert physical product measurements
measurement_columns = [
    "product_weight_g",
    "product_length_cm",
    "product_height_cm",
    "product_width_cm"
]

for column in measurement_columns:

    silver_products = silver_products.withColumn(
        column,
        F.expr(f"try_cast(trim(`{column}`) AS DECIMAL(18,2))")
    )

# Inspect transformed data
silver_products.printSchema()

print("Bronze records:", raw_products.count())
print("Silver records:", silver_products.count())

display(silver_products.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 08.2. Product Quality Validation and Persistence
# MAGIC
# MAGIC Validate primary keys, numerical conversions,
# MAGIC missing attributes and referential integrity.
# MAGIC
# MAGIC Preserve missing product categories for subsequent
# MAGIC category translation and enrichment.

# COMMAND ----------

# Map transformed columns to their original names
source_names = {c: c for c in integer_columns + measurement_columns}

source_names.update({
    "product_name_length": "product_name_lenght",
    "product_description_length": "product_description_lenght"
})

# Validate original numerical formats
validation = []

for target, source in source_names.items():

    pattern = (
        r"^[+-]?[0-9]+(\.0+)?$"
        if target in integer_columns
        else r"^[+-]?[0-9]+(\.[0-9]{1,2})?$"
    )

    before = raw_products.filter(
        F.col(source).isNull()
    ).count()

    after = silver_products.filter(
        F.col(target).isNull()
    ).count()

    invalid_formats = raw_products.filter(
        F.col(source).isNotNull() &
        ~F.trim(F.col(source)).rlike(pattern)
    ).count()

    validation.append(
        (target, before, after, after - before, invalid_formats)
    )

df_product_conversion = spark.createDataFrame(
    validation,
    ["column", "bronze_nulls", "silver_nulls",
     "new_nulls", "invalid_formats"]
)

display(df_product_conversion)

# Validate primary key and missing categories
df_product_quality = silver_products.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("product_id").alias("unique_keys"),

    F.count(F.when(
        F.col("product_id").isNull() |
        (F.col("product_id") == ""), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        F.col("product_category_name").isNull() |
        (F.col("product_category_name") == ""), 1
    )).alias("missing_categories")
)

display(df_product_quality)

# Validate order item references
orphan_items = spark.table(
    "commercial.silver.order_items"
).join(
    silver_products.select("product_id"),
    on="product_id",
    how="left_anti"
).count()

# Enforce quality gates
stats = df_product_quality.first()

assert stats["total_rows"] == raw_products.count()
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_keys"] == 0
assert orphan_items == 0

assert all(
    row[3] == 0 and row[4] == 0
    for row in validation
)

# Persist Delta table
table_name = "commercial.silver.products"

silver_products.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_products = spark.table(table_name)
saved_count = saved_products.count()

assert saved_count == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_products.columns))
print("Orphan items:", orphan_items)
print("Validation: PASSED")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 09. Sellers — Data Transformation
# MAGIC
# MAGIC ### 09.1. Standardization, Validation and Persistence
# MAGIC
# MAGIC Standardize seller identifiers and geographical attributes.
# MAGIC Validate primary keys, ZIP code formats and referential
# MAGIC integrity before persisting the Silver Delta table.

# COMMAND ----------

from pyspark.sql import functions as F

bronze_path = "/Volumes/commercial/bronze/raw_files"

# Extract seller records
raw_sellers = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .csv(f"{bronze_path}/olist/olist_sellers_dataset.csv")
)

# Standardize seller data
silver_sellers = (
    raw_sellers
    .withColumn("seller_id", F.trim(F.col("seller_id")))
    .withColumn("seller_city", F.lower(F.trim(F.col("seller_city"))))
    .withColumn("seller_state", F.upper(F.trim(F.col("seller_state"))))
    .withColumn("seller_zip_code_prefix", F.trim(F.col("seller_zip_code_prefix")))
)

silver_sellers = silver_sellers.withColumn(
    "seller_zip_code_prefix",
    F.when(
        F.col("seller_zip_code_prefix").rlike("^[0-9]{1,5}$"),
        F.lpad(F.col("seller_zip_code_prefix"), 5, "0")
    ).otherwise(F.col("seller_zip_code_prefix"))
)

# Validate seller quality
df_seller_quality = silver_sellers.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("seller_id").alias("unique_keys"),

    F.count(F.when(
        F.col("seller_id").isNull() |
        (F.col("seller_id") == ""), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        F.col("seller_zip_code_prefix").isNull() |
        ~F.col("seller_zip_code_prefix").rlike("^[0-9]{5}$"), 1
    )).alias("invalid_zip_codes"),

    F.count(F.when(
        F.col("seller_city").isNull() |
        (F.col("seller_city") == ""), 1
    )).alias("invalid_cities"),

    F.count(F.when(
        F.col("seller_state").isNull() |
        ~F.col("seller_state").rlike("^[A-Z]{2}$"), 1
    )).alias("invalid_state_formats")
)

display(df_seller_quality)

# Validate referential integrity
orphan_seller_items = spark.table(
    "commercial.silver.order_items"
).join(
    silver_sellers.select("seller_id"),
    on="seller_id",
    how="left_anti"
).count()

# Enforce quality gates
stats = df_seller_quality.first()

assert stats["total_rows"] == raw_sellers.count()
assert stats["total_rows"] == stats["unique_keys"]

assert all(
    stats[check] == 0
    for check in [
        "invalid_keys",
        "invalid_zip_codes",
        "invalid_cities",
        "invalid_state_formats"
    ]
)

assert orphan_seller_items == 0

# Persist Delta table
table_name = "commercial.silver.sellers"

silver_sellers.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_sellers = spark.table(table_name)
saved_count = saved_sellers.count()

assert saved_count == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_sellers.columns))
print("Orphan items:", orphan_seller_items)
print("Validation: PASSED")

display(saved_sellers.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 10. Product Category Translation
# MAGIC
# MAGIC ### 10.1. Standardization and Category Enrichment
# MAGIC
# MAGIC Standardize original category translations.
# MAGIC Identify missing translations and apply documented
# MAGIC manual mappings while preserving translation provenance.

# COMMAND ----------

# Extract original category translations
raw_category_translation = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .csv(f"{bronze_path}/olist/product_category_name_translation.csv")
)

# Standardize original translations
silver_category_translation = (
    raw_category_translation
    .withColumn(
        "product_category_name",
        F.lower(F.trim(F.col("product_category_name")))
    )
    .withColumn(
        "product_category_name_english",
        F.lower(F.trim(F.col("product_category_name_english")))
    )
    .withColumn("translation_source", F.lit("original"))
)

# Identify categories without translation
product_categories = (
    spark.table("commercial.silver.products")
    .filter(
        F.col("product_category_name").isNotNull() &
        (F.col("product_category_name") != "")
    )
    .select("product_category_name")
)

missing_categories = (
    product_categories
    .join(
        silver_category_translation.select("product_category_name"),
        on="product_category_name",
        how="left_anti"
    )
    .groupBy("product_category_name")
    .count()
    .withColumnRenamed("count", "affected_products")
)

display(missing_categories)

# Define manual translation mappings
manual_translations = [
    ("pc_gamer", "gaming_pc"),
    (
        "portateis_cozinha_e_preparadores_de_alimentos",
        "portable_kitchen_and_food_preparation_appliances"
    )
]

df_manual_translations = (
    spark.createDataFrame(
        manual_translations,
        ["product_category_name", "product_category_name_english"]
    )
    .join(
        missing_categories.select("product_category_name"),
        on="product_category_name",
        how="inner"
    )
    .withColumn("translation_source", F.lit("manual"))
)

# Append missing translations
silver_category_translation = silver_category_translation.unionByName(
    df_manual_translations
)

# Validate enriched category dictionary
stats = silver_category_translation.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("product_category_name").alias("unique_keys"),

    F.count(F.when(
        F.col("product_category_name").isNull() |
        (F.col("product_category_name") == "") |
        F.col("product_category_name_english").isNull() |
        (F.col("product_category_name_english") == ""), 1
    )).alias("invalid_translations")
).first()

remaining_untranslated = product_categories.join(
    silver_category_translation.select("product_category_name"),
    on="product_category_name",
    how="left_anti"
).count()

manual_count = df_manual_translations.count()

assert stats["total_rows"] == raw_category_translation.count() + manual_count
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_translations"] == 0
assert remaining_untranslated == 0

# Persist Delta table
table_name = "commercial.silver.product_category_name_translation"

silver_category_translation.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_categories = spark.table(table_name)

assert saved_categories.count() == stats["total_rows"]

print("Table:", table_name)
print("Total categories:", saved_categories.count())
print("Manual translations:", manual_count)
print("Remaining untranslated products:", remaining_untranslated)
print("Validation: PASSED")

display(df_manual_translations)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 11. Exchange Rates — Data Transformation
# MAGIC
# MAGIC ### 11.1. Standardization, Validation and Persistence
# MAGIC
# MAGIC Standardize historical BRL/USD exchange rates.
# MAGIC Preserve decimal precision and validate currency pairs,
# MAGIC date coverage and composite key integrity.

# COMMAND ----------

# Define JSON source
fx_path = f"{bronze_path}/fx/brl_usd_2016_2018.json"

# Detect JSON structure
json_prefix = dbutils.fs.head(fx_path, 1024).lstrip("\ufeff \t\r\n")
is_multiline = json_prefix.startswith("[")

# Extract exchange rates with explicit schema
raw_exchange_rates = (
    spark.read
    .option("multiLine", is_multiline)
    .schema("date STRING, base STRING, quote STRING, rate STRING")
    .json(fx_path)
)

# Standardize exchange rates
silver_exchange_rates = (
    raw_exchange_rates
    .withColumn("date", F.expr("try_cast(`date` AS DATE)"))
    .withColumn("base", F.upper(F.trim(F.col("base"))))
    .withColumn("quote", F.upper(F.trim(F.col("quote"))))
    .withColumn("rate", F.expr("try_cast(`rate` AS DECIMAL(18,8))"))
)

# Validate source precision
invalid_rate_formats = raw_exchange_rates.filter(
    F.col("rate").isNotNull() &
    ~F.trim(F.col("rate")).rlike(r"^[0-9]+(\.[0-9]{1,8})?$")
).count()

# Validate exchange rate quality
df_exchange_quality = silver_exchange_rates.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct(
        "date", "base", "quote"
    ).alias("unique_composite_keys"),

    F.count(F.when(
        F.col("date").isNull(), 1
    )).alias("invalid_dates"),

    F.count(F.when(
        F.col("base").isNull() |
        F.col("quote").isNull() |
        (F.col("base") != "BRL") |
        (F.col("quote") != "USD"), 1
    )).alias("invalid_currency_pairs"),

    F.count(F.when(
        F.col("rate").isNull() |
        (F.col("rate") <= 0), 1
    )).alias("invalid_rates"),

    F.min("date").alias("first_date"),
    F.max("date").alias("last_date"),
    F.min("rate").alias("minimum_rate"),
    F.max("rate").alias("maximum_rate")
)

display(df_exchange_quality)

# Enforce quality gates
stats = df_exchange_quality.first()

assert stats["total_rows"] == raw_exchange_rates.count()
assert stats["total_rows"] == stats["unique_composite_keys"]
assert stats["invalid_dates"] == 0
assert stats["invalid_currency_pairs"] == 0
assert stats["invalid_rates"] == 0
assert invalid_rate_formats == 0

# Persist Delta table
table_name = "commercial.silver.exchange_rates"

silver_exchange_rates.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_exchange_rates = spark.table(table_name)

assert saved_exchange_rates.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_exchange_rates.count())
print("Total columns:", len(saved_exchange_rates.columns))
print("Validation: PASSED")

display(saved_exchange_rates.orderBy("date").limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 12. Geolocation — Data Transformation
# MAGIC
# MAGIC ### 12.1. Deduplication and Granularity Analysis
# MAGIC
# MAGIC Remove exact duplicate records and standardize
# MAGIC geographical attributes.
# MAGIC
# MAGIC Validate coordinates and analyze ZIP code, city
# MAGIC and state cardinality before defining geographical grain.
# MAGIC

# COMMAND ----------

# Extract geolocation records
raw_geolocation = (
    spark.read
    .option("header", True)
    .option("inferSchema", False)
    .csv(f"{bronze_path}/olist/olist_geolocation_dataset.csv")
)

# Remove exact duplicate records
unique_geolocation = raw_geolocation.dropDuplicates()

raw_geo_count = raw_geolocation.count()
unique_geo_count = unique_geolocation.count()

print("Bronze records:", raw_geo_count)
print("Unique records:", unique_geo_count)
print("Exact duplicates removed:", raw_geo_count - unique_geo_count)

# Standardize geographical attributes
geo_points = (
    unique_geolocation
    .withColumn(
        "geolocation_zip_code_prefix",
        F.trim(F.col("geolocation_zip_code_prefix"))
    )
    .withColumn(
        "geolocation_city",
        F.lower(F.trim(F.col("geolocation_city")))
    )
    .withColumn(
        "geolocation_state",
        F.upper(F.trim(F.col("geolocation_state")))
    )
    .withColumn(
        "geolocation_lat",
        F.expr("try_cast(geolocation_lat AS DOUBLE)")
    )
    .withColumn(
        "geolocation_lng",
        F.expr("try_cast(geolocation_lng AS DOUBLE)")
    )
)

geo_points = geo_points.withColumn(
    "geolocation_zip_code_prefix",
    F.when(
        F.col("geolocation_zip_code_prefix").rlike("^[0-9]{1,5}$"),
        F.lpad(F.col("geolocation_zip_code_prefix"), 5, "0")
    ).otherwise(F.col("geolocation_zip_code_prefix"))
)

# Remove duplicates introduced by normalization
geo_points = geo_points.dropDuplicates()

# Validate geographical attributes
df_geo_quality = geo_points.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct(
        "geolocation_zip_code_prefix"
    ).alias("unique_zip_codes"),

    F.countDistinct(
        "geolocation_zip_code_prefix",
        "geolocation_state"
    ).alias("unique_zip_state_keys"),

    F.count(F.when(
        F.col("geolocation_zip_code_prefix").isNull() |
        ~F.col("geolocation_zip_code_prefix").rlike("^[0-9]{5}$"), 1
    )).alias("invalid_zip_codes"),

    F.count(F.when(
        F.col("geolocation_lat").isNull() |
        F.isnan("geolocation_lat") |
        ~F.col("geolocation_lat").between(-90, 90), 1
    )).alias("invalid_latitudes"),

    F.count(F.when(
        F.col("geolocation_lng").isNull() |
        F.isnan("geolocation_lng") |
        ~F.col("geolocation_lng").between(-180, 180), 1
    )).alias("invalid_longitudes")
)

display(df_geo_quality)

# Analyze geographical granularity by ZIP code
df_zip_profile = (
    geo_points
    .groupBy("geolocation_zip_code_prefix")
    .agg(
        F.count("*").alias("coordinate_records"),
        F.countDistinct("geolocation_city").alias("unique_cities"),
        F.countDistinct("geolocation_state").alias("unique_states")
    )
)

# Quantify ambiguous ZIP codes
display(
    df_zip_profile.agg(
        F.count("*").alias("total_zip_codes"),

        F.count(F.when(
            F.col("unique_cities") > 1, 1
        )).alias("zip_codes_with_multiple_cities"),

        F.count(F.when(
            F.col("unique_states") > 1, 1
        )).alias("zip_codes_with_multiple_states")
    )
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 12.2. Geolocation Persistence and Coverage Analysis
# MAGIC
# MAGIC Preserve distinct geographical observations in Silver.
# MAGIC
# MAGIC Validate geographical attributes and analyze customer
# MAGIC and seller coverage using composite ZIP and state keys.
# MAGIC
# MAGIC Defer geographical dimension aggregation to Gold.

# COMMAND ----------

# Enforce geolocation quality gates
geo_stats = df_geo_quality.first()

assert geo_stats["invalid_zip_codes"] == 0
assert geo_stats["invalid_latitudes"] == 0
assert geo_stats["invalid_longitudes"] == 0

assert geo_stats["total_rows"] == geo_points.dropDuplicates().count()

# Validate state formats
invalid_state_formats = geo_points.filter(
    F.col("geolocation_state").isNull() |
    ~F.col("geolocation_state").rlike("^[A-Z]{2}$")
).count()

assert invalid_state_formats == 0

# Persist geographical observations
table_name = "commercial.silver.geolocation"

geo_points.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_geolocation = spark.table(table_name)

saved_count = saved_geolocation.count()

assert saved_count == geo_stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_count)
print("Total columns:", len(saved_geolocation.columns))
print("Validation: PASSED")

# Prepare distinct geographical keys
geo_keys = saved_geolocation.select(
    "geolocation_zip_code_prefix",
    "geolocation_state"
).distinct()

# Analyze customer and seller coverage
entities = {
    "customers": "customer",
    "sellers": "seller"
}

coverage = []

for entity, prefix in entities.items():

    entity_locations = spark.table(
        f"commercial.silver.{entity}"
    ).select(
        F.col(f"{prefix}_zip_code_prefix")
            .alias("geolocation_zip_code_prefix"),

        F.col(f"{prefix}_state")
            .alias("geolocation_state")
    )

    total_records = entity_locations.count()

    unmatched = entity_locations.join(
        geo_keys,
        on=[
            "geolocation_zip_code_prefix",
            "geolocation_state"
        ],
        how="left_anti"
    ).count()

    matched = total_records - unmatched

    coverage.append(
        (
            entity,
            total_records,
            matched,
            unmatched,
            round(matched / total_records * 100, 2)
        )
    )

df_geo_coverage = spark.createDataFrame(
    coverage,
    ["entity", "total_records", "matched_records",
     "unmatched_records", "coverage_pct"]
)

display(df_geo_coverage)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 13. Silver Layer — Final Validation
# MAGIC
# MAGIC Validate all persisted Silver tables against their
# MAGIC expected record counts, column counts and Delta format.
# MAGIC
# MAGIC Perform cross-table referential integrity checks
# MAGIC before proceeding to the Gold layer.
# MAGIC

# COMMAND ----------

# Define expected Silver inventory
expected_inventory = {
    "orders": (99441, 10),
    "customers": (99441, 5),
    "order_items": (112650, 7),
    "order_payments": (103886, 8),
    "order_reviews": (99224, 8),
    "products": (32951, 9),
    "sellers": (3095, 4),
    "geolocation": (738332, 5),
    "product_category_name_translation": (73, 3),
    "exchange_rates": (768, 4)
}

# Validate persisted table inventory
inventory = []

for table, (expected_rows, expected_columns) in expected_inventory.items():

    full_name = f"commercial.silver.{table}"

    df = spark.table(full_name)

    actual_rows = df.count()
    actual_columns = len(df.columns)

    table_format = spark.sql(
        f"DESCRIBE DETAIL {full_name}"
    ).select("format").first()["format"]

    status = "PASSED" if (
        actual_rows == expected_rows and
        actual_columns == expected_columns and
        table_format == "delta"
    ) else "FAILED"

    inventory.append(
        (
            table,
            expected_rows,
            actual_rows,
            expected_columns,
            actual_columns,
            table_format,
            status
        )
    )

df_silver_inventory = spark.createDataFrame(
    inventory,
    ["table", "expected_rows", "actual_rows",
     "expected_columns", "actual_columns", "format", "status"]
)

display(df_silver_inventory)

# Define core table relationships
relationships = [
    ("orders", "customer_id", "customers"),
    ("order_items", "order_id", "orders"),
    ("order_items", "product_id", "products"),
    ("order_items", "seller_id", "sellers"),
    ("order_payments", "order_id", "orders"),
    ("order_reviews", "order_id", "orders"),
    (
        "products",
        "product_category_name",
        "product_category_name_translation"
    )
]

# Validate Silver referential integrity
relationship_results = []

for child, key, parent in relationships:

    child_df = spark.table(f"commercial.silver.{child}")
    parent_df = spark.table(f"commercial.silver.{parent}")

    if key == "product_category_name":
        child_df = child_df.filter(
            F.col(key).isNotNull() &
            (F.col(key) != "")
        )

    orphan_count = child_df.join(
        parent_df.select(key),
        on=key,
        how="left_anti"
    ).count()

    relationship_results.append(
        (child, key, parent, orphan_count)
    )

df_silver_relationships = spark.createDataFrame(
    relationship_results,
    ["child_table", "foreign_key", "parent_table", "orphan_rows"]
)

display(df_silver_relationships)

# Final quality gates
assert all(row[-1] == "PASSED" for row in inventory)
assert all(row[-1] == 0 for row in relationship_results)

print("Total tables validated:", len(inventory))
print("Total records:", sum(row[2] for row in inventory))
print("Relationships validated:", len(relationship_results))
print("SILVER LAYER: COMPLETED")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 14. Silver Layer — Completion Summary
# MAGIC
# MAGIC Status: COMPLETED
# MAGIC
# MAGIC ### Deliverables
# MAGIC - 10 validated and persisted Delta tables.
# MAGIC - 1,289,861 records across Silver tables.
# MAGIC - 7 validated core table relationships.
# MAGIC
# MAGIC ### Key Engineering Decisions
# MAGIC - Preserve transactional granularity.
# MAGIC - Retain documented data quality exceptions.
# MAGIC - Use fixed-precision decimals for monetary values.
# MAGIC - Remove exact geographical duplicates.
# MAGIC - Preserve translation provenance.
# MAGIC - Maintain historical exchange rates.
# MAGIC
# MAGIC ### Next Phase
# MAGIC Gold Layer — Dimensional Modeling, Business Rules
# MAGIC and Analytical Data Preparation.