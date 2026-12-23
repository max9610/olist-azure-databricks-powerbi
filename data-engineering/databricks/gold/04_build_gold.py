# Databricks notebook source
# MAGIC %md
# MAGIC # Gold Layer — Commercial Analytics
# MAGIC
# MAGIC ## 01. Dimensional Model Design
# MAGIC
# MAGIC ### Dimensions
# MAGIC - dim_date: one record per calendar date.
# MAGIC - dim_customer: one record per customer_id.
# MAGIC - dim_product: one record per product_id.
# MAGIC - dim_seller: one record per seller_id.
# MAGIC - dim_geolocation: one record per ZIP and state.
# MAGIC - dim_exchange_rate: one record per date and currency pair.
# MAGIC
# MAGIC ### Fact Tables
# MAGIC - fact_sales: one record per order item.
# MAGIC - fact_orders: one record per order.
# MAGIC - fact_payments: one record per payment transaction.
# MAGIC - fact_reviews: one record per review and order.
# MAGIC
# MAGIC ### Modeling Principles
# MAGIC - Preserve transactional granularity.
# MAGIC - Avoid direct fact-to-fact joins that multiply records.
# MAGIC - Apply documented business rules.
# MAGIC - Support Power BI analytical requirements.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 02. Date Dimension
# MAGIC
# MAGIC ### 02.1. Calendar Generation
# MAGIC
# MAGIC Determine the business date range from Silver tables.
# MAGIC Generate a continuous calendar covering complete years
# MAGIC and create analytical date attributes.

# COMMAND ----------

from pyspark.sql import functions as F
from datetime import date

# Define business date sources
date_sources = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ],
    "order_items": [
        "shipping_limit_date"
    ],
    "order_reviews": [
        "review_creation_date",
        "review_answer_timestamp"
    ]
}

# Determine business date boundaries
date_ranges = []

for table, columns in date_sources.items():

    df_dates = spark.table(
        f"commercial.silver.{table}"
    ).select(
        F.explode(
            F.array(*[F.to_date(c) for c in columns])
        ).alias("business_date")
    )

    bounds = df_dates.agg(
        F.min("business_date").alias("min_date"),
        F.max("business_date").alias("max_date")
    ).first()

    date_ranges.append(bounds)

min_date = min(
    row["min_date"] for row in date_ranges
    if row["min_date"] is not None
)

max_date = max(
    row["max_date"] for row in date_ranges
    if row["max_date"] is not None
)

# Extend calendar to complete years
calendar_start = date(min_date.year, 1, 1)
calendar_end = date(max_date.year, 12, 31)

print("First business date:", min_date)
print("Last business date:", max_date)
print("Calendar start:", calendar_start)
print("Calendar end:", calendar_end)

# Generate continuous calendar
gold_dim_date = spark.range(1).select(
    F.explode(
        F.sequence(
            F.lit(calendar_start),
            F.lit(calendar_end),
            F.expr("INTERVAL 1 DAY")
        )
    ).alias("date")
)

# Generate analytical date attributes
gold_dim_date = (
    gold_dim_date
    .withColumn("date_key", F.date_format("date", "yyyyMMdd").cast("int"))
    .withColumn("year", F.year("date"))
    .withColumn("quarter", F.quarter("date"))
    .withColumn("month_number", F.month("date"))
    .withColumn("month_name", F.date_format("date", "MMMM"))
    .withColumn("year_month", F.date_format("date", "yyyy-MM"))
    .withColumn("year_month_key", F.date_format("date", "yyyyMM").cast("int"))
    .withColumn("day_of_month", F.dayofmonth("date"))
    .withColumn("day_name", F.date_format("date", "EEEE"))
    .withColumn("day_of_week", F.expr("weekday(date) + 1"))
    .withColumn("is_weekend", F.dayofweek("date").isin(1, 7))
)

print("Total calendar dates:", gold_dim_date.count())

display(gold_dim_date.orderBy("date").limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ### 02.2. Date Coverage Validation and Persistence
# MAGIC
# MAGIC Analyze date ranges across Silver source columns.
# MAGIC Identify dates beyond the historical commercial period.
# MAGIC
# MAGIC Validate calendar continuity and date key uniqueness
# MAGIC before persisting the Gold date dimension.

# COMMAND ----------

# Analyze individual source date ranges
date_profile = []

for table, columns in date_sources.items():

    source_df = spark.table(f"commercial.silver.{table}")

    for column in columns:

        date_col = F.to_date(F.col(column))

        stats = source_df.agg(
            F.min(date_col).alias("min_date"),
            F.max(date_col).alias("max_date"),

            F.count(F.when(
                date_col > F.lit(date(2018, 12, 31)), 1
            )).alias("dates_after_2018")
        ).first()

        date_profile.append(
            (
                table,
                column,
                stats["min_date"],
                stats["max_date"],
                stats["dates_after_2018"]
            )
        )

df_date_profile = spark.createDataFrame(
    date_profile,
    ["source_table", "date_column", "min_date",
     "max_date", "dates_after_2018"]
)

display(df_date_profile)

# Validate calendar integrity
expected_days = (calendar_end - calendar_start).days + 1

calendar_stats = gold_dim_date.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("date").alias("unique_dates"),
    F.countDistinct("date_key").alias("unique_keys"),
    F.min("date").alias("first_date"),
    F.max("date").alias("last_date")
).first()

assert calendar_stats["total_rows"] == expected_days
assert calendar_stats["unique_dates"] == expected_days
assert calendar_stats["unique_keys"] == expected_days
assert calendar_stats["first_date"] == calendar_start
assert calendar_stats["last_date"] == calendar_end

# Persist Gold Delta table
table_name = "commercial.gold.dim_date"

gold_dim_date.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_dim_date = spark.table(table_name)

assert saved_dim_date.count() == expected_days

print("Table:", table_name)
print("Total records:", saved_dim_date.count())
print("Total columns:", len(saved_dim_date.columns))
print("Validation: PASSED")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 03. Product Dimension
# MAGIC
# MAGIC ### 03.1. Category Enrichment and Persistence
# MAGIC
# MAGIC Enrich product records with English category names.
# MAGIC Assign unknown categories where source classification
# MAGIC is missing.
# MAGIC
# MAGIC Preserve one record per product_id and validate
# MAGIC referential integrity before persistence.

# COMMAND ----------

from pyspark.sql import functions as F

# Load Silver tables
products = spark.table("commercial.silver.products")

categories = spark.table(
    "commercial.silver.product_category_name_translation"
)

# Enrich products with category translations
gold_dim_product = products.join(
    categories,
    on="product_category_name",
    how="left"
)

# Identify missing source categories
missing_category = (
    F.col("product_category_name").isNull() |
    (F.col("product_category_name") == "")
)

# Assign analytical category labels
gold_dim_product = (
    gold_dim_product
    .withColumn(
        "product_category_name_english",
        F.when(
            missing_category,
            F.lit("unknown")
        ).otherwise(F.col("product_category_name_english"))
    )
    .withColumn(
        "translation_source",
        F.when(
            missing_category,
            F.lit("unclassified")
        ).otherwise(F.col("translation_source"))
    )
)

# Validate dimension integrity
df_product_dim_quality = gold_dim_product.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct("product_id").alias("unique_keys"),

    F.count(F.when(
        F.col("product_id").isNull() |
        (F.col("product_id") == ""), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        missing_category, 1
    )).alias("unknown_categories"),

    F.count(F.when(
        F.col("product_category_name_english").isNull(), 1
    )).alias("unmapped_categories")
)

display(df_product_dim_quality)

# Validate referential integrity
orphan_items = spark.table(
    "commercial.silver.order_items"
).join(
    gold_dim_product.select("product_id"),
    on="product_id",
    how="left_anti"
).count()

# Enforce quality gates
stats = df_product_dim_quality.first()

assert stats["total_rows"] == products.count()
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_keys"] == 0
assert stats["unmapped_categories"] == 0
assert orphan_items == 0

# Persist Gold dimension
table_name = "commercial.gold.dim_product"

gold_dim_product.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_dim_product = spark.table(table_name)

assert saved_dim_product.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_dim_product.count())
print("Total columns:", len(saved_dim_product.columns))
print("Orphan items:", orphan_items)
print("Validation: PASSED")

display(saved_dim_product.limit(5))


# COMMAND ----------

# MAGIC %md
# MAGIC ## 04. Geolocation Dimension
# MAGIC
# MAGIC ### 04.1. Geographical Consolidation and Persistence
# MAGIC
# MAGIC Consolidate geographical observations at ZIP and state
# MAGIC granularity.
# MAGIC
# MAGIC Calculate representative coordinates using approximate
# MAGIC medians and preserve geographical quality indicators.
# MAGIC
# MAGIC Use a preliminary geographical bounding box to screen
# MAGIC potential coordinate outliers.

# COMMAND ----------

# Load Silver geographical observations
geo = spark.table(
    "commercial.silver.geolocation"
).select(
    F.col("geolocation_zip_code_prefix").alias("zip_code_prefix"),
    F.col("geolocation_state").alias("state"),
    F.col("geolocation_city").alias("city"),
    F.col("geolocation_lat").alias("latitude"),
    F.col("geolocation_lng").alias("longitude")
)

# Apply preliminary geographical screening
geo = geo.withColumn(
    "within_screening_bounds",
    F.col("latitude").between(-35, 7) &
    F.col("longitude").between(-75, -25)
)

# Consolidate geographical observations
gold_dim_geolocation = (
    geo.groupBy("zip_code_prefix", "state")
    .agg(
        F.count("*").alias("source_observations"),

        F.countDistinct("city").alias("city_name_count"),

        F.count(F.when(
            F.col("within_screening_bounds"), 1
        )).alias("plausible_observations"),

        F.percentile_approx(
            F.when(
                F.col("within_screening_bounds"),
                F.col("latitude")
            ), 0.5, 10000
        ).alias("representative_latitude"),

        F.percentile_approx(
            F.when(
                F.col("within_screening_bounds"),
                F.col("longitude")
            ), 0.5, 10000
        ).alias("representative_longitude")
    )
)

# Create geographical key and quality attributes
gold_dim_geolocation = (
    gold_dim_geolocation
    .withColumn(
        "geo_key",
        F.concat_ws("|", "zip_code_prefix", "state")
    )
    .withColumn(
        "outside_screening_observations",
        F.col("source_observations") -
        F.col("plausible_observations")
    )
    .withColumn(
        "geo_quality_status",
        F.when(
            F.col("plausible_observations") == 0,
            "no_plausible_coordinates"
        )
        .when(
            F.col("outside_screening_observations") > 0,
            "contains_outliers"
        )
        .otherwise("within_screening_bounds")
    )
)

# Validate dimension quality
df_geo_dim_quality = gold_dim_geolocation.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct("geo_key").alias("unique_keys"),

    F.sum("source_observations")
        .alias("total_source_observations"),

    F.sum("outside_screening_observations")
        .alias("total_outside_screening"),

    F.count(F.when(
        F.col("plausible_observations") == 0, 1
    )).alias("locations_without_coordinates"),

    F.count(F.when(
        F.col("city_name_count") > 1, 1
    )).alias("locations_with_multiple_city_names")
)

display(df_geo_dim_quality)

# Enforce quality gates
stats = df_geo_dim_quality.first()

assert stats["total_rows"] == stats["unique_keys"]
assert stats["total_source_observations"] == geo.count()

assert stats["total_rows"] == geo.select(
    "zip_code_prefix", "state"
).distinct().count()

# Persist Gold dimension
table_name = "commercial.gold.dim_geolocation"

gold_dim_geolocation.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_dim_geolocation = spark.table(table_name)

assert saved_dim_geolocation.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_dim_geolocation.count())
print("Total columns:", len(saved_dim_geolocation.columns))
print("Validation: PASSED")

display(saved_dim_geolocation.limit(10))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 05. Customer Dimension
# MAGIC
# MAGIC ### 05.1. Geographical Enrichment and Persistence
# MAGIC
# MAGIC Enrich customer records with representative geographical
# MAGIC coordinates using ZIP and state matching.
# MAGIC
# MAGIC Preserve buyer identity, customer granularity and
# MAGIC records without geographical matches.

# COMMAND ----------

# Load Silver customers
customers = spark.table("commercial.silver.customers")

# Prepare geographical lookup
customer_geo_lookup = spark.table(
    "commercial.gold.dim_geolocation"
).select(
    F.col("zip_code_prefix").alias("customer_zip_code_prefix"),
    F.col("state").alias("customer_state"),
    F.col("geo_key"),
    F.col("representative_latitude").alias("customer_latitude"),
    F.col("representative_longitude").alias("customer_longitude"),
    F.col("geo_quality_status")
)

# Enrich customer records
gold_dim_customer = customers.join(
    customer_geo_lookup,
    on=["customer_zip_code_prefix", "customer_state"],
    how="left"
)

# Classify geographical coverage
gold_dim_customer = gold_dim_customer.withColumn(
    "geolocation_status",
    F.when(
        F.col("geo_key").isNull(),
        "unmatched"
    )
    .when(
        F.col("customer_latitude").isNull() |
        F.col("customer_longitude").isNull(),
        "matched_without_coordinates"
    )
    .otherwise("matched_with_coordinates")
)

# Validate customer dimension
df_customer_dim_quality = gold_dim_customer.agg(
    F.count("*").alias("total_rows"),

    F.countDistinct("customer_id").alias("unique_keys"),

    F.countDistinct("customer_unique_id").alias("unique_buyers"),

    F.count(F.when(
        F.col("customer_id").isNull() |
        (F.col("customer_id") == ""), 1
    )).alias("invalid_keys"),

    F.count(F.when(
        F.col("geolocation_status") == "unmatched", 1
    )).alias("unmatched_records"),

    F.count(F.when(
        F.col("geolocation_status") == "matched_without_coordinates", 1
    )).alias("matched_without_coordinates"),

    F.count(F.when(
        F.col("geolocation_status") == "matched_with_coordinates", 1
    )).alias("matched_with_coordinates")
)

display(df_customer_dim_quality)

# Validate order references
orphan_orders = spark.table(
    "commercial.silver.orders"
).join(
    gold_dim_customer.select("customer_id"),
    on="customer_id",
    how="left_anti"
).count()

# Enforce quality gates
stats = df_customer_dim_quality.first()

assert stats["total_rows"] == customers.count()
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_keys"] == 0
assert orphan_orders == 0

assert stats["unique_buyers"] == customers.select(
    "customer_unique_id"
).distinct().count()

# Persist Gold dimension
table_name = "commercial.gold.dim_customer"

gold_dim_customer.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(table_name)

# Verify persistence
saved_dim_customer = spark.table(table_name)

assert saved_dim_customer.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_dim_customer.count())
print("Total columns:", len(saved_dim_customer.columns))
print("Orphan orders:", orphan_orders)
print("Validation: PASSED")

display(saved_dim_customer.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 06. Seller Dimension
# MAGIC ### 06.1. Geographical Enrichment and Persistence

# COMMAND ----------

# Load source tables
sellers = spark.table("commercial.silver.sellers")

seller_geo_lookup = spark.table(
    "commercial.gold.dim_geolocation"
).select(
    F.col("zip_code_prefix").alias("seller_zip_code_prefix"),
    F.col("state").alias("seller_state"),
    F.col("geo_key"),
    F.col("representative_latitude").alias("seller_latitude"),
    F.col("representative_longitude").alias("seller_longitude"),
    F.col("geo_quality_status")
)

# Enrich sellers with geographical information
gold_dim_seller = sellers.join(
    seller_geo_lookup,
    on=["seller_zip_code_prefix", "seller_state"],
    how="left"
).withColumn(
    "geolocation_status",
    F.when(F.col("geo_key").isNull(), "unmatched")
    .when(
        F.col("seller_latitude").isNull() |
        F.col("seller_longitude").isNull(),
        "matched_without_coordinates"
    )
    .otherwise("matched_with_coordinates")
)

# Validate dimension quality
df_seller_dim_quality = gold_dim_seller.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("seller_id").alias("unique_keys"),
    F.count(F.when(
        F.col("seller_id").isNull() | (F.col("seller_id") == ""), 1
    )).alias("invalid_keys"),
    F.count(F.when(
        F.col("geolocation_status") == "unmatched", 1
    )).alias("unmatched_records"),
    F.count(F.when(
        F.col("geolocation_status") == "matched_without_coordinates", 1
    )).alias("matched_without_coordinates"),
    F.count(F.when(
        F.col("geolocation_status") == "matched_with_coordinates", 1
    )).alias("matched_with_coordinates")
)

display(df_seller_dim_quality)

# Validate referential integrity
orphan_items = spark.table("commercial.silver.order_items").join(
    gold_dim_seller.select("seller_id"),
    on="seller_id",
    how="left_anti"
).count()

stats = df_seller_dim_quality.first()

assert stats["total_rows"] == sellers.count()
assert stats["total_rows"] == stats["unique_keys"]
assert stats["invalid_keys"] == 0
assert orphan_items == 0

# Persist and verify Gold table
table_name = "commercial.gold.dim_seller"

gold_dim_seller.write.format("delta").mode("overwrite").saveAsTable(table_name)

saved_dim_seller = spark.table(table_name)

assert saved_dim_seller.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_dim_seller.count())
print("Total columns:", len(saved_dim_seller.columns))
print("Orphan items:", orphan_items)
print("Validation: PASSED")

display(saved_dim_seller.limit(5))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 07. Exchange Rate Dimension
# MAGIC ### 07.1. Daily Exchange Rates and Forward Filling
# MAGIC
# MAGIC Generate a continuous daily BRL/USD exchange rate dimension using
# MAGIC the latest available historical rate for non-publication dates.
# MAGIC Preserve rate provenance and prevent future-rate leakage.

# COMMAND ----------

from pyspark.sql import functions as F
from pyspark.sql.window import Window

# Load published exchange rates
rates = spark.table("commercial.silver.exchange_rates").select(
    "date",
    F.col("rate").alias("published_rate"),
    F.col("date").alias("published_rate_date")
)

# Generate continuous daily calendar
fx_calendar = spark.sql("""
    SELECT explode(
        sequence(
            DATE '2015-12-31',
            DATE '2018-12-31',
            INTERVAL 1 DAY
        )
    ) AS date
""")

daily_rates = fx_calendar.join(
    rates,
    on="date",
    how="left"
)

# Define historical window
fx_window = Window.orderBy("date").rowsBetween(
    Window.unboundedPreceding,
    Window.currentRow
)

# Apply forward filling
daily_rates = (
    daily_rates
    .withColumn(
        "rate",
        F.last("published_rate", ignorenulls=True).over(fx_window)
    )
    .withColumn(
        "rate_date",
        F.last("published_rate_date", ignorenulls=True).over(fx_window)
    )
    .filter(F.col("date") >= F.lit("2016-01-01").cast("date"))
    .withColumn("date_key", F.date_format("date", "yyyyMMdd").cast("int"))
    .withColumn("base", F.lit("BRL"))
    .withColumn("quote", F.lit("USD"))
    .withColumn("days_since_rate", F.datediff("date", "rate_date"))
    .withColumn("is_carried_forward", F.col("date") > F.col("rate_date"))
)

# Validate exchange rate quality
df_fx_quality = daily_rates.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("date").alias("unique_dates"),
    F.count("published_rate").alias("published_rates"),
    F.count(F.when(
        F.col("is_carried_forward"), 1
    )).alias("carried_forward_rates"),
    F.count(F.when(
        F.col("rate").isNull() | (F.col("rate") <= 0), 1
    )).alias("invalid_rates"),
    F.count(F.when(
        F.col("rate_date").isNull() |
        (F.col("rate_date") > F.col("date")), 1
    )).alias("invalid_rate_dates"),
    F.count(F.when(
        F.col("published_rate").isNotNull() &
        ~F.col("rate").eqNullSafe(F.col("published_rate")), 1
    )).alias("modified_published_rates"),
    F.max("days_since_rate").alias("maximum_rate_age")
)

display(df_fx_quality)

# Prepare final dimension
gold_dim_exchange_rate = daily_rates.select(
    "date_key",
    "date",
    "base",
    "quote",
    "rate",
    "rate_date",
    "days_since_rate",
    "is_carried_forward"
)

# Validate purchase-date coverage
orders_without_rate = spark.table("commercial.silver.orders").select(
    F.to_date("order_purchase_timestamp").alias("date")
).join(
    gold_dim_exchange_rate.select("date"),
    on="date",
    how="left_anti"
).count()

stats = df_fx_quality.first()

assert stats["total_rows"] == 1096, "Unexpected calendar size"
assert stats["unique_dates"] == stats["total_rows"], "Duplicate dates"
assert stats["invalid_rates"] == 0, "Invalid exchange rates"
assert stats["invalid_rate_dates"] == 0, "Invalid rate dates"
assert stats["modified_published_rates"] == 0, "Published rates modified"
assert stats["published_rates"] == rates.filter(
    F.col("date") >= F.lit("2016-01-01").cast("date")
).count(), "Published rates missing"
assert orders_without_rate == 0, "Orders without exchange rate"

# Persist and verify Gold dimension
table_name = "commercial.gold.dim_exchange_rate"

(
    gold_dim_exchange_rate.write
    .format("delta")
    .mode("overwrite")
    .saveAsTable(table_name)
)

saved_dim_exchange_rate = spark.table(table_name)

assert saved_dim_exchange_rate.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_dim_exchange_rate.count())
print("Total columns:", len(saved_dim_exchange_rate.columns))
print("Orders without exchange rate:", orders_without_rate)
print("Validation: PASSED")

display(
    saved_dim_exchange_rate.orderBy("date").limit(15)
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 08. Fact Sales
# MAGIC ### 08.1. Fact Construction and Currency Conversion
# MAGIC
# MAGIC **Granularity:** One row per order item.
# MAGIC
# MAGIC **Logical primary key:** order_id + order_item_id.
# MAGIC
# MAGIC **Purpose:** Build an analytical sales fact table that integrates
# MAGIC order attributes, dimensional keys, freight costs and historical
# MAGIC BRL/USD exchange rates.
# MAGIC
# MAGIC All order statuses are preserved. Item amounts do not necessarily
# MAGIC represent completed sales or collected payments.
# MAGIC
# MAGIC Currency conversion uses the exchange rate associated with the
# MAGIC order purchase date.

# COMMAND ----------

from pyspark.sql import functions as F

# Block 1: Load source tables
sales_items = spark.table("commercial.silver.order_items")

sales_orders = spark.table("commercial.silver.orders").select(
    "order_id",
    "customer_id",
    "order_status",
    "order_purchase_timestamp"
)

sales_fx = spark.table("commercial.gold.dim_exchange_rate").select(
    F.col("date_key").alias("purchase_date_key"),
    F.col("rate").alias("fx_rate"),
    F.col("rate_date").alias("fx_rate_date"),
    F.col("is_carried_forward").alias("fx_is_carried_forward")
)

# Block 2: Integrate order information and dimensional keys
gold_fact_sales = (
    sales_items
    .join(sales_orders, on="order_id", how="left")
    .withColumn(
        "purchase_date_key",
        F.date_format("order_purchase_timestamp", "yyyyMMdd").cast("int")
    )
    .withColumn(
        "shipping_limit_date_key",
        F.date_format("shipping_limit_date", "yyyyMMdd").cast("int")
    )
    .join(sales_fx, on="purchase_date_key", how="left")
)

# Block 3: Calculate BRL amounts and item count
gold_fact_sales = (
    gold_fact_sales
    .withColumnRenamed("price", "price_brl")
    .withColumnRenamed("freight_value", "freight_value_brl")
    .withColumn(
        "item_total_brl",
        F.col("price_brl") + F.col("freight_value_brl")
    )
    .withColumn("item_count", F.lit(1))
)

# Block 4: Convert monetary amounts to USD
gold_fact_sales = (
    gold_fact_sales
    .withColumn(
        "price_usd",
        (F.col("price_brl") * F.col("fx_rate")).cast("decimal(20,4)")
    )
    .withColumn(
        "freight_value_usd",
        (F.col("freight_value_brl") * F.col("fx_rate")).cast("decimal(20,4)")
    )
    .withColumn(
        "item_total_usd",
        F.col("price_usd") + F.col("freight_value_usd")
    )
)

# Block 5: Flag unusual shipping dates and inspect results
gold_fact_sales = gold_fact_sales.withColumn(
    "dq_shipping_limit_after_2018",
    F.to_date("shipping_limit_date") >
    F.lit("2018-12-31").cast("date")
)

gold_fact_sales.printSchema()

print("Source records:", sales_items.count())
print("Fact records:", gold_fact_sales.count())
print("Total columns:", len(gold_fact_sales.columns))

display(gold_fact_sales.limit(10))


# COMMAND ----------

# MAGIC %md
# MAGIC ### 08.2. Fact Sales Validation and Persistence
# MAGIC
# MAGIC Validate composite key uniqueness, dimensional referential integrity,
# MAGIC historical exchange rate coverage and monetary reconciliation
# MAGIC between Silver and Gold before persisting the sales fact table.

# COMMAND ----------

# Block 1: Validate fact table quality
df_sales_quality = gold_fact_sales.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("order_id", "order_item_id").alias("unique_keys"),
    F.countDistinct("order_id").alias("unique_orders"),
    F.count(F.when(
        F.col("order_id").isNull() |
        (F.col("order_id") == "") |
        F.col("order_item_id").isNull() |
        (F.col("order_item_id") <= 0), 1
    )).alias("invalid_keys"),
    F.count(F.when(
        F.col("fx_rate").isNull() |
        (F.col("fx_rate") <= 0) |
        F.col("fx_rate_date").isNull() |
        (F.col("fx_rate_date") > F.to_date("order_purchase_timestamp")), 1
    )).alias("invalid_exchange_rates"),
    F.count(F.when(
        F.col("price_brl").isNull() |
        F.col("freight_value_brl").isNull() |
        (F.col("price_brl") <= 0) |
        (F.col("freight_value_brl") < 0), 1
    )).alias("invalid_brl_amounts"),
    F.count(F.when(
        F.col("price_usd").isNull() |
        F.col("freight_value_usd").isNull() |
        F.col("item_total_usd").isNull(), 1
    )).alias("invalid_usd_amounts"),
    F.count(F.when(
        F.col("dq_shipping_limit_after_2018"), 1
    )).alias("shipping_dates_after_2018"),
    F.sum("item_count").alias("total_items"),
    F.sum("price_brl").alias("total_price_brl"),
    F.sum("freight_value_brl").alias("total_freight_brl"),
    F.sum("item_total_brl").alias("total_amount_brl"),
    F.sum("price_usd").alias("total_price_usd"),
    F.sum("freight_value_usd").alias("total_freight_usd"),
    F.sum("item_total_usd").alias("total_amount_usd")
)

display(df_sales_quality)

# Block 2: Validate source monetary totals
source_sales_stats = sales_items.agg(
    F.count("*").alias("total_rows"),
    F.sum("price").alias("total_price_brl"),
    F.sum("freight_value").alias("total_freight_brl")
).first()

stats = df_sales_quality.first()

# Block 3: Validate dimensional relationships
references = [
    ("order_id", "commercial.silver.orders", "order_id"),
    ("customer_id", "commercial.gold.dim_customer", "customer_id"),
    ("product_id", "commercial.gold.dim_product", "product_id"),
    ("seller_id", "commercial.gold.dim_seller", "seller_id"),
    ("purchase_date_key", "commercial.gold.dim_date", "date_key"),
    ("shipping_limit_date_key", "commercial.gold.dim_date", "date_key")
]

orphan_checks = []

for fact_key, reference_table, reference_key in references:

    reference_df = spark.table(reference_table).select(
        F.col(reference_key).alias(fact_key)
    )

    orphan_rows = gold_fact_sales.join(
        reference_df,
        on=fact_key,
        how="left_anti"
    ).count()

    orphan_checks.append((fact_key, orphan_rows))

df_sales_orphans = spark.createDataFrame(
    orphan_checks,
    ["foreign_key", "orphan_rows"]
)

display(df_sales_orphans)

# Block 4: Apply data quality gates
assert stats["total_rows"] == source_sales_stats["total_rows"], \
    "Source and fact row counts differ"

assert stats["total_rows"] == stats["unique_keys"], \
    "Duplicate composite keys detected"

assert stats["invalid_keys"] == 0, "Invalid primary keys"
assert stats["invalid_exchange_rates"] == 0, "Invalid exchange rates"
assert stats["invalid_brl_amounts"] == 0, "Invalid BRL amounts"
assert stats["invalid_usd_amounts"] == 0, "Invalid USD amounts"
assert stats["total_items"] == stats["total_rows"], "Invalid item count"

assert stats["total_price_brl"] == source_sales_stats["total_price_brl"], \
    "Price reconciliation failed"

assert stats["total_freight_brl"] == source_sales_stats["total_freight_brl"], \
    "Freight reconciliation failed"

assert stats["total_amount_brl"] == (
    stats["total_price_brl"] + stats["total_freight_brl"]
), "BRL total reconciliation failed"

assert stats["total_amount_usd"] == (
    stats["total_price_usd"] + stats["total_freight_usd"]
), "USD total reconciliation failed"

assert all(count == 0 for key, count in orphan_checks), \
    "Referential integrity validation failed"

# Block 5: Persist and verify fact table
table_name = "commercial.gold.fact_sales"

(
    gold_fact_sales.write
    .format("delta")
    .mode("overwrite")
    .saveAsTable(table_name)
)

saved_fact_sales = spark.table(table_name)

assert saved_fact_sales.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_fact_sales.count())
print("Total columns:", len(saved_fact_sales.columns))
print("Validation: PASSED")


# COMMAND ----------

# MAGIC %md
# MAGIC ## 09. Fact Orders
# MAGIC ### 09.1. Order-Level Aggregation and Operational Metrics
# MAGIC
# MAGIC **Granularity:** One row per order.
# MAGIC
# MAGIC **Logical primary key:** order_id.
# MAGIC
# MAGIC Aggregate sales and payments independently before joining them
# MAGIC to the order records to prevent join fan-out.
# MAGIC
# MAGIC Preserve missing monetary information, reconciliation exceptions
# MAGIC and delivery quality flags.

# COMMAND ----------

from pyspark.sql import functions as F

# Block 1: Load orders and generate date keys
orders_base = spark.table("commercial.silver.orders")

date_columns = [
    ("order_purchase_timestamp", "purchase_date_key"),
    ("order_approved_at", "approval_date_key"),
    ("order_delivered_carrier_date", "carrier_date_key"),
    ("order_delivered_customer_date", "delivery_date_key"),
    ("order_estimated_delivery_date", "estimated_delivery_date_key")
]

for timestamp_column, key_column in date_columns:
    orders_base = orders_base.withColumn(
        key_column,
        F.date_format(timestamp_column, "yyyyMMdd").cast("int")
    )

# Block 2: Aggregate sales and payments independently
sales_by_order = spark.table("commercial.gold.fact_sales").groupBy(
    "order_id"
).agg(
    F.sum("item_count").alias("item_count"),
    F.sum("price_brl").alias("product_amount_brl"),
    F.sum("freight_value_brl").alias("freight_amount_brl"),
    F.sum("item_total_brl").alias("expected_amount_brl"),
    F.sum("price_usd").alias("product_amount_usd"),
    F.sum("freight_value_usd").alias("freight_amount_usd"),
    F.sum("item_total_usd").alias("expected_amount_usd")
)

payments_by_order = spark.table(
    "commercial.silver.order_payments"
).groupBy("order_id").agg(
    F.count("*").alias("payment_count"),
    F.sum("payment_value").alias("paid_amount_brl"),
    F.countDistinct("payment_type").alias("payment_type_count")
)

# Block 3: Integrate order-level information
gold_fact_orders = (
    orders_base
    .join(sales_by_order, on="order_id", how="left")
    .join(payments_by_order, on="order_id", how="left")
    .withColumn("item_count", F.coalesce("item_count", F.lit(0)))
    .withColumn("payment_count", F.coalesce("payment_count", F.lit(0)))
    .withColumn("payment_type_count", F.coalesce("payment_type_count", F.lit(0)))
    .withColumn("has_items", F.col("item_count") > 0)
    .withColumn("has_payments", F.col("payment_count") > 0)
    .withColumn("order_count", F.lit(1))
)

# Block 4: Calculate monetary reconciliation
gold_fact_orders = (
    gold_fact_orders
    .withColumn(
        "payment_difference_brl",
        F.col("paid_amount_brl") - F.col("expected_amount_brl")
    )
    .withColumn(
        "reconciliation_status",
        F.when(
            ~F.col("has_items") & ~F.col("has_payments"),
            "missing_items_and_payments"
        )
        .when(~F.col("has_items"), "missing_items")
        .when(~F.col("has_payments"), "missing_payments")
        .when(F.col("payment_difference_brl") == 0, "matched")
        .when(F.col("payment_difference_brl") > 0, "payment_above_items")
        .when(F.col("payment_difference_brl") < 0, "payment_below_items")
        .otherwise("unreconciled")
    )
)

# Block 5: Calculate operational delivery metrics
valid_delivery = (
    (F.col("order_status") == "delivered") &
    F.col("order_purchase_timestamp").isNotNull() &
    F.col("order_delivered_customer_date").isNotNull() &
    (
        F.col("order_delivered_customer_date") >=
        F.col("order_purchase_timestamp")
    )
)

gold_fact_orders = (
    gold_fact_orders
    .withColumn(
        "delivery_days",
        F.when(
            valid_delivery,
            F.datediff(
                "order_delivered_customer_date",
                "order_purchase_timestamp"
            )
        )
    )
    .withColumn(
        "delivery_delay_days",
        F.when(
            valid_delivery &
            F.col("order_estimated_delivery_date").isNotNull(),
            F.datediff(
                "order_delivered_customer_date",
                "order_estimated_delivery_date"
            )
        )
    )
    .withColumn(
        "is_late_delivery",
        F.when(
            F.col("delivery_delay_days").isNotNull(),
            F.col("delivery_delay_days") > 0
        )
    )
)

# Block 6: Inspect results
gold_fact_orders.printSchema()

print("Source records:", orders_base.count())
print("Fact records:", gold_fact_orders.count())
print("Total columns:", len(gold_fact_orders.columns))

display(
    gold_fact_orders.groupBy("reconciliation_status").agg(
        F.count("*").alias("total_orders"),
        F.sum("expected_amount_brl").alias("expected_amount"),
        F.sum("paid_amount_brl").alias("paid_amount"),
        F.sum("payment_difference_brl").alias("net_difference")
    ).orderBy(F.desc("total_orders"))
)

# COMMAND ----------

# MAGIC %md
# MAGIC ### 09.2. Fact Orders Validation and Persistence
# MAGIC
# MAGIC Validate order-level granularity, dimensional relationships,
# MAGIC monetary reconciliation, payment coverage and operational metrics.
# MAGIC
# MAGIC Preserve nullable lifecycle dates and documented reconciliation
# MAGIC exceptions before persisting the fact table.

# COMMAND ----------

# Block 1: Calculate fact quality metrics
df_orders_quality = gold_fact_orders.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("order_id").alias("unique_keys"),
    F.count(F.when(
        F.col("order_id").isNull() |
        (F.col("order_id") == "") |
        F.col("customer_id").isNull() |
        F.col("purchase_date_key").isNull(), 1
    )).alias("invalid_required_keys"),
    F.count(F.when(~F.col("has_items"), 1)).alias("orders_without_items"),
    F.count(F.when(~F.col("has_payments"), 1)).alias("orders_without_payments"),
    F.count(F.when(
        F.col("reconciliation_status").isNull() |
        (F.col("reconciliation_status") == "unreconciled"), 1
    )).alias("unreconciled_orders"),
    F.count(F.when(
        (F.col("has_items") != F.col("expected_amount_brl").isNotNull()) |
        (F.col("has_payments") != F.col("paid_amount_brl").isNotNull()), 1
    )).alias("inconsistent_amount_presence"),
    F.count(F.when(
        (F.col("delivery_days") < 0) |
        (
            (F.col("order_status") != "delivered") &
            F.col("delivery_days").isNotNull()
        ) |
        ~F.col("is_late_delivery").eqNullSafe(
            F.col("delivery_delay_days") > 0
        ), 1
    )).alias("invalid_delivery_metrics"),
    F.count("delivery_days").alias("orders_with_delivery_metrics"),
    F.count(F.when(F.col("is_late_delivery"), 1)).alias("late_deliveries"),
    F.count(F.when(F.col("dq_incomplete_delivery"), 1)).alias("incomplete_deliveries"),
    F.count(F.when(F.col("dq_invalid_sequence"), 1)).alias("invalid_sequences"),
    F.sum("order_count").alias("total_orders"),
    F.sum("item_count").alias("total_items"),
    F.sum("payment_count").alias("total_payments"),
    F.sum("product_amount_brl").alias("total_product_brl"),
    F.sum("freight_amount_brl").alias("total_freight_brl"),
    F.sum("expected_amount_brl").alias("total_expected_brl"),
    F.sum("product_amount_usd").alias("total_product_usd"),
    F.sum("freight_amount_usd").alias("total_freight_usd"),
    F.sum("expected_amount_usd").alias("total_expected_usd"),
    F.sum("paid_amount_brl").alias("total_paid_brl")
)

display(df_orders_quality)

# Block 2: Calculate source control totals
sales_control = spark.table("commercial.gold.fact_sales").agg(
    F.countDistinct("order_id").alias("orders_with_items"),
    F.sum("item_count").alias("total_items"),
    F.sum("price_brl").alias("total_product_brl"),
    F.sum("freight_value_brl").alias("total_freight_brl"),
    F.sum("item_total_brl").alias("total_expected_brl"),
    F.sum("price_usd").alias("total_product_usd"),
    F.sum("freight_value_usd").alias("total_freight_usd"),
    F.sum("item_total_usd").alias("total_expected_usd")
).first()

payments_control = spark.table("commercial.silver.order_payments").agg(
    F.countDistinct("order_id").alias("orders_with_payments"),
    F.count("*").alias("total_payments"),
    F.sum("payment_value").alias("total_paid_brl")
).first()

stats = df_orders_quality.first()

# Block 3: Validate dimensional relationships
order_references = [
    ("customer_id", "commercial.gold.dim_customer", "customer_id"),
    ("purchase_date_key", "commercial.gold.dim_date", "date_key"),
    ("approval_date_key", "commercial.gold.dim_date", "date_key"),
    ("carrier_date_key", "commercial.gold.dim_date", "date_key"),
    ("delivery_date_key", "commercial.gold.dim_date", "date_key"),
    ("estimated_delivery_date_key", "commercial.gold.dim_date", "date_key")
]

order_orphan_checks = []

for fact_key, reference_table, reference_key in order_references:

    reference_df = spark.table(reference_table).select(
        F.col(reference_key).alias(fact_key)
    )

    orphan_rows = (
        gold_fact_orders
        .select(fact_key)
        .filter(F.col(fact_key).isNotNull())
        .join(reference_df, on=fact_key, how="left_anti")
        .count()
    )

    order_orphan_checks.append((fact_key, orphan_rows))

display(
    spark.createDataFrame(
        order_orphan_checks,
        ["foreign_key", "orphan_rows"]
    )
)

# Block 4: Apply data quality gates
assert stats["total_rows"] == orders_base.count(), "Order count mismatch"
assert stats["total_rows"] == stats["unique_keys"], "Duplicate order IDs"
assert stats["total_orders"] == stats["total_rows"], "Invalid order count"

assert stats["invalid_required_keys"] == 0, "Invalid required keys"
assert stats["unreconciled_orders"] == 0, "Unclassified reconciliation exceptions"
assert stats["inconsistent_amount_presence"] == 0, "Inconsistent monetary presence"
assert stats["invalid_delivery_metrics"] == 0, "Invalid delivery metrics"

assert stats["orders_without_items"] == (
    stats["total_rows"] - sales_control["orders_with_items"]
), "Item coverage mismatch"

assert stats["orders_without_payments"] == (
    stats["total_rows"] - payments_control["orders_with_payments"]
), "Payment coverage mismatch"

sales_metrics = [
    "total_items",
    "total_product_brl",
    "total_freight_brl",
    "total_expected_brl",
    "total_product_usd",
    "total_freight_usd",
    "total_expected_usd"
]

for metric in sales_metrics:
    assert stats[metric] == sales_control[metric], \
        f"Sales reconciliation failed: {metric}"

assert stats["total_payments"] == payments_control["total_payments"]
assert stats["total_paid_brl"] == payments_control["total_paid_brl"]

assert all(count == 0 for key, count in order_orphan_checks), \
    "Referential integrity validation failed"

# Block 5: Persist and verify Gold fact table
table_name = "commercial.gold.fact_orders"

(
    gold_fact_orders.write
    .format("delta")
    .mode("overwrite")
    .saveAsTable(table_name)
)

saved_fact_orders = spark.table(table_name)

assert saved_fact_orders.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_fact_orders.count())
print("Total columns:", len(saved_fact_orders.columns))
print("Validation: PASSED")


# COMMAND ----------

# MAGIC %md
# MAGIC ## 10. Fact Payments
# MAGIC ### 10.1. Payment Enrichment, Validation and Persistence
# MAGIC
# MAGIC **Granularity:** One row per payment record.
# MAGIC
# MAGIC **Logical primary key:** order_id + payment_sequential.
# MAGIC
# MAGIC Enrich payment records with customer and purchase date keys,
# MAGIC order status and historical exchange rates.
# MAGIC
# MAGIC Preserve zero-value payments and existing data quality flags.
# MAGIC USD conversion uses the order purchase date as a reference,
# MAGIC because actual payment transaction timestamps are unavailable.

# COMMAND ----------

from pyspark.sql import functions as F

# Block 1: Load source tables
payment_source = spark.table("commercial.silver.order_payments")

payment_orders = spark.table("commercial.gold.fact_orders").select(
    "order_id",
    "customer_id",
    "order_status",
    "purchase_date_key"
)

payment_fx = spark.table("commercial.gold.dim_exchange_rate").select(
    F.col("date_key").alias("purchase_date_key"),
    F.col("rate").alias("fx_rate"),
    F.col("rate_date").alias("fx_rate_date"),
    F.col("is_carried_forward").alias("fx_is_carried_forward")
)

# Block 2: Enrich payments and convert currency
gold_fact_payments = (
    payment_source
    .join(payment_orders, on="order_id", how="left")
    .join(payment_fx, on="purchase_date_key", how="left")
    .withColumnRenamed("payment_value", "payment_value_brl")
    .withColumn(
        "payment_value_usd",
        (F.col("payment_value_brl") * F.col("fx_rate")).cast("decimal(20,4)")
    )
    .withColumn("payment_count", F.lit(1))
)

# Block 3: Calculate quality metrics
df_payment_quality = gold_fact_payments.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("order_id", "payment_sequential").alias("unique_keys"),
    F.countDistinct("order_id").alias("unique_orders"),
    F.count(F.when(
        F.col("order_id").isNull() |
        F.col("payment_sequential").isNull() |
        (F.col("payment_sequential") <= 0) |
        F.col("customer_id").isNull() |
        F.col("purchase_date_key").isNull(), 1
    )).alias("invalid_keys"),
    F.count(F.when(
        F.col("fx_rate").isNull() |
        (F.col("fx_rate") <= 0) |
        F.col("fx_rate_date").isNull() |
        (
            F.col("fx_rate_date") >
            F.to_date(F.col("purchase_date_key").cast("string"), "yyyyMMdd")
        ), 1
    )).alias("invalid_exchange_rates"),
    F.count(F.when(
        F.col("payment_value_brl").isNull() |
        (F.col("payment_value_brl") < 0) |
        F.col("payment_value_usd").isNull(), 1
    )).alias("invalid_payment_values"),
    F.count(F.when(
        F.col("payment_value_brl") == 0, 1
    )).alias("zero_payments"),
    F.count(F.when(
        F.col("payment_installments") == 0, 1
    )).alias("zero_installments"),
    F.count(F.when(
        F.col("payment_type") == "not_defined", 1
    )).alias("undefined_payment_types"),
    F.sum("payment_count").alias("total_payments"),
    F.sum("payment_value_brl").alias("total_paid_brl"),
    F.sum("payment_value_usd").alias("total_paid_usd")
)

display(df_payment_quality)

# Block 4: Reconcile with Silver and Fact Orders
payment_control = payment_source.agg(
    F.count("*").alias("total_rows"),
    F.sum("payment_value").alias("total_paid_brl")
).first()

stats = df_payment_quality.first()

payments_by_order_check = gold_fact_payments.groupBy("order_id").agg(
    F.sum("payment_value_brl").alias("fact_payment_total"),
    F.count("*").alias("fact_payment_count")
)

payment_order_mismatches = (
    spark.table("commercial.gold.fact_orders")
    .select("order_id", "paid_amount_brl", "payment_count")
    .join(payments_by_order_check, on="order_id", how="left")
    .filter(
        ~F.col("paid_amount_brl").eqNullSafe(F.col("fact_payment_total")) |
        (
            F.col("payment_count") !=
            F.coalesce("fact_payment_count", F.lit(0))
        )
    )
    .count()
)

orphan_payments = gold_fact_payments.join(
    payment_orders.select("order_id"),
    on="order_id",
    how="left_anti"
).count()

# Block 5: Validate and persist
assert stats["total_rows"] == payment_control["total_rows"], "Row count mismatch"
assert stats["total_rows"] == stats["unique_keys"], "Duplicate payment keys"
assert stats["invalid_keys"] == 0, "Invalid payment keys"
assert stats["invalid_exchange_rates"] == 0, "Invalid exchange rates"
assert stats["invalid_payment_values"] == 0, "Invalid payment values"
assert stats["total_payments"] == stats["total_rows"], "Invalid payment count"
assert stats["total_paid_brl"] == payment_control["total_paid_brl"], "Silver mismatch"
assert payment_order_mismatches == 0, "Fact Orders reconciliation failed"
assert orphan_payments == 0, "Orphan payments detected"

table_name = "commercial.gold.fact_payments"

(
    gold_fact_payments.write
    .format("delta")
    .mode("overwrite")
    .saveAsTable(table_name)
)

saved_fact_payments = spark.table(table_name)

assert saved_fact_payments.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_fact_payments.count())
print("Total columns:", len(saved_fact_payments.columns))
print("Order reconciliation mismatches:", payment_order_mismatches)
print("Orphan payments:", orphan_payments)
print("Validation: PASSED")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 11. Fact Reviews
# MAGIC ### 11.1. Customer Review Enrichment and Persistence
# MAGIC
# MAGIC **Granularity:** One row per review and order combination.
# MAGIC
# MAGIC **Logical primary key:** review_id + order_id.
# MAGIC
# MAGIC Enrich reviews with customer and date keys, classify review scores,
# MAGIC calculate review response duration and validate source integrity.

# COMMAND ----------

from pyspark.sql import functions as F

# Block 1: Load source tables
review_source = spark.table("commercial.silver.order_reviews")

review_orders = spark.table("commercial.gold.fact_orders").select(
    "order_id",
    "customer_id",
    "order_status",
    "purchase_date_key"
)

# Block 2: Enrich reviews and calculate metrics
gold_fact_reviews = (
    review_source
    .join(review_orders, on="order_id", how="left")
    .withColumn(
        "review_creation_date_key",
        F.date_format("review_creation_date", "yyyyMMdd").cast("int")
    )
    .withColumn(
        "review_answer_date_key",
        F.date_format("review_answer_timestamp", "yyyyMMdd").cast("int")
    )
    .withColumn("review_count", F.lit(1))
    .withColumn(
        "has_written_comment",
        F.col("review_comment_message").isNotNull()
    )
    .withColumn(
        "review_score_group",
        F.when(F.col("review_score").between(1, 2), "negative")
        .when(F.col("review_score") == 3, "neutral")
        .when(F.col("review_score").between(4, 5), "positive")
        .otherwise("unknown")
    )
    .withColumn(
        "review_response_days",
        F.when(
            F.col("review_answer_timestamp") >= F.col("review_creation_date"),
            F.datediff("review_answer_timestamp", "review_creation_date")
        )
    )
)

# Block 3: Calculate quality metrics
df_review_quality = gold_fact_reviews.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("review_id", "order_id").alias("unique_keys"),
    F.countDistinct("order_id").alias("reviewed_orders"),
    F.count(F.when(
        F.col("review_id").isNull() |
        F.col("order_id").isNull() |
        F.col("customer_id").isNull() |
        F.col("purchase_date_key").isNull(), 1
    )).alias("invalid_keys"),
    F.count(F.when(
        F.col("review_score").isNull() |
        ~F.col("review_score").between(1, 5), 1
    )).alias("invalid_scores"),
    F.count(F.when(
        F.col("review_response_days").isNull() |
        (F.col("review_response_days") < 0), 1
    )).alias("invalid_response_days"),
    F.count(F.when(
        F.col("has_written_comment"), 1
    )).alias("written_comments"),
    F.sum("review_count").alias("total_reviews"),
    F.sum("review_score").alias("total_score"),
    F.avg("review_score").alias("average_score")
)

display(df_review_quality)

# Block 4: Validate source totals and foreign keys
source_review_control = review_source.agg(
    F.count("*").alias("total_rows"),
    F.countDistinct("order_id").alias("reviewed_orders"),
    F.count("review_comment_message").alias("written_comments"),
    F.sum("review_score").alias("total_score")
).first()

stats = df_review_quality.first()

review_references = [
    ("order_id", "commercial.gold.fact_orders", "order_id"),
    ("customer_id", "commercial.gold.dim_customer", "customer_id"),
    ("purchase_date_key", "commercial.gold.dim_date", "date_key"),
    ("review_creation_date_key", "commercial.gold.dim_date", "date_key"),
    ("review_answer_date_key", "commercial.gold.dim_date", "date_key")
]

review_orphan_checks = []

for fact_key, reference_table, reference_key in review_references:

    reference_df = spark.table(reference_table).select(
        F.col(reference_key).alias(fact_key)
    )

    orphan_rows = gold_fact_reviews.join(
        reference_df,
        on=fact_key,
        how="left_anti"
    ).count()

    review_orphan_checks.append((fact_key, orphan_rows))

display(
    spark.createDataFrame(
        review_orphan_checks,
        ["foreign_key", "orphan_rows"]
    )
)

# Block 5: Validate and persist
assert stats["total_rows"] == source_review_control["total_rows"]
assert stats["total_rows"] == stats["unique_keys"]
assert stats["reviewed_orders"] == source_review_control["reviewed_orders"]
assert stats["invalid_keys"] == 0, "Invalid review keys"
assert stats["invalid_scores"] == 0, "Invalid review scores"
assert stats["invalid_response_days"] == 0, "Invalid review response dates"
assert stats["written_comments"] == source_review_control["written_comments"]
assert stats["total_score"] == source_review_control["total_score"]
assert stats["total_reviews"] == stats["total_rows"]
assert all(count == 0 for key, count in review_orphan_checks)

table_name = "commercial.gold.fact_reviews"

(
    gold_fact_reviews.write
    .format("delta")
    .mode("overwrite")
    .saveAsTable(table_name)
)

saved_fact_reviews = spark.table(table_name)

assert saved_fact_reviews.count() == stats["total_rows"]

print("Table:", table_name)
print("Total records:", saved_fact_reviews.count())
print("Total columns:", len(saved_fact_reviews.columns))
print("Validation: PASSED")

display(
    saved_fact_reviews.groupBy("review_score_group").agg(
        F.count("*").alias("total_reviews"),
        F.avg("review_score").alias("average_score")
    )
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 12. Gold Layer Final Audit
# MAGIC ### 12.1. Table Inventory and Primary Key Validation
# MAGIC
# MAGIC Validate all persisted Gold tables against their expected
# MAGIC record counts, column counts, logical primary keys and granularity.

# COMMAND ----------

from pyspark.sql import functions as F

# Block 1: Define expected Gold table contracts
gold_contracts = [
    ("dim_date", 1827, 12, ["date_key"]),
    ("dim_product", 32951, 11, ["product_id"]),
    ("dim_geolocation", 19023, 10, ["geo_key"]),
    ("dim_customer", 99441, 10, ["customer_id"]),
    ("dim_seller", 3095, 9, ["seller_id"]),
    ("dim_exchange_rate", 1096, 8, ["date_key"]),
    ("fact_sales", 112650, 21, ["order_id", "order_item_id"]),
    ("fact_orders", 99441, 33, ["order_id"]),
    ("fact_payments", 103886, 16, ["order_id", "payment_sequential"]),
    ("fact_reviews", 99224, 17, ["review_id", "order_id"])
]

audit_results = []

# Block 2: Audit persisted tables
for table, expected_rows, expected_columns, key_columns in gold_contracts:

    df = spark.table(f"commercial.gold.{table}")

    invalid_key = F.lit(False)

    for key in key_columns:
        invalid_key = (
            invalid_key |
            F.col(key).isNull() |
            (F.trim(F.col(key).cast("string")) == "")
        )

    metrics = df.agg(
        F.count("*").alias("actual_rows"),
        F.countDistinct(*key_columns).alias("unique_keys"),
        F.count(F.when(invalid_key, 1)).alias("invalid_keys")
    ).first()

    actual_columns = len(df.columns)

    status = "PASS" if (
        metrics["actual_rows"] == expected_rows and
        actual_columns == expected_columns and
        metrics["unique_keys"] == expected_rows and
        metrics["invalid_keys"] == 0
    ) else "FAIL"

    audit_results.append((
        table,
        expected_rows,
        metrics["actual_rows"],
        expected_columns,
        actual_columns,
        metrics["unique_keys"],
        metrics["invalid_keys"],
        status
    ))

# Block 3: Generate final inventory
df_gold_audit = spark.createDataFrame(
    audit_results,
    [
        "table_name",
        "expected_rows",
        "actual_rows",
        "expected_columns",
        "actual_columns",
        "unique_keys",
        "invalid_keys",
        "validation_status"
    ]
)

display(df_gold_audit)

# Block 4: Validate final results
assert all(row[-1] == "PASS" for row in audit_results), \
    "Gold table inventory audit failed"

print("Tables validated:", len(audit_results))
print("Total Gold records:", df_gold_audit.agg(F.sum("actual_rows")).first()[0])
print("Inventory validation: PASSED")

# COMMAND ----------

# MAGIC %md
# MAGIC ### 12.2. Referential Integrity and Cross-Fact Reconciliation
# MAGIC
# MAGIC Validate foreign key relationships across persisted Gold tables,
# MAGIC distinguish optional null keys from orphan records, and reconcile
# MAGIC sales and payment amounts at the order level without join fan-out.

# COMMAND ----------

# Block 1: Define relationship contracts
gold_relationships = [
    ("dim_customer", "geo_key", "dim_geolocation", "geo_key", True),
    ("dim_seller", "geo_key", "dim_geolocation", "geo_key", True),
    ("dim_exchange_rate", "date_key", "dim_date", "date_key", False),

    ("fact_sales", "order_id", "fact_orders", "order_id", False),
    ("fact_sales", "customer_id", "dim_customer", "customer_id", False),
    ("fact_sales", "product_id", "dim_product", "product_id", False),
    ("fact_sales", "seller_id", "dim_seller", "seller_id", False),
    ("fact_sales", "purchase_date_key", "dim_date", "date_key", False),
    ("fact_sales", "shipping_limit_date_key", "dim_date", "date_key", False),
    ("fact_sales", "purchase_date_key", "dim_exchange_rate", "date_key", False),

    ("fact_orders", "customer_id", "dim_customer", "customer_id", False),
    ("fact_orders", "purchase_date_key", "dim_date", "date_key", False),
    ("fact_orders", "approval_date_key", "dim_date", "date_key", True),
    ("fact_orders", "carrier_date_key", "dim_date", "date_key", True),
    ("fact_orders", "delivery_date_key", "dim_date", "date_key", True),
    ("fact_orders", "estimated_delivery_date_key", "dim_date", "date_key", False),

    ("fact_payments", "order_id", "fact_orders", "order_id", False),
    ("fact_payments", "customer_id", "dim_customer", "customer_id", False),
    ("fact_payments", "purchase_date_key", "dim_date", "date_key", False),
    ("fact_payments", "purchase_date_key", "dim_exchange_rate", "date_key", False),

    ("fact_reviews", "order_id", "fact_orders", "order_id", False),
    ("fact_reviews", "customer_id", "dim_customer", "customer_id", False),
    ("fact_reviews", "purchase_date_key", "dim_date", "date_key", False),
    ("fact_reviews", "review_creation_date_key", "dim_date", "date_key", False),
    ("fact_reviews", "review_answer_date_key", "dim_date", "date_key", False)
]

relationship_results = []

# Block 2: Audit foreign key integrity
for source, source_key, target, target_key, nullable in gold_relationships:

    source_keys = spark.table(f"commercial.gold.{source}").select(
        F.col(source_key).alias("link_key")
    )

    target_keys = spark.table(f"commercial.gold.{target}").select(
        F.col(target_key).alias("link_key")
    )

    metrics = source_keys.join(
        target_keys,
        on="link_key",
        how="left_anti"
    ).agg(
        F.count(F.when(
            F.col("link_key").isNotNull(), 1
        )).alias("orphan_rows"),
        F.count(F.when(
            F.col("link_key").isNull(), 1
        )).alias("null_keys")
    ).first()

    status = "PASS" if (
        metrics["orphan_rows"] == 0 and
        (nullable or metrics["null_keys"] == 0)
    ) else "FAIL"

    relationship_results.append((
        source,
        source_key,
        target,
        nullable,
        metrics["orphan_rows"],
        metrics["null_keys"],
        status
    ))

df_relationship_audit = spark.createDataFrame(
    relationship_results,
    [
        "source_table",
        "foreign_key",
        "reference_table",
        "null_allowed",
        "orphan_rows",
        "null_keys",
        "validation_status"
    ]
)

display(df_relationship_audit)

# Block 3: Aggregate persisted fact tables
audit_sales = spark.table("commercial.gold.fact_sales").groupBy(
    "order_id"
).agg(
    F.sum("item_count").alias("sales_item_count"),
    F.sum("item_total_brl").alias("sales_total_brl"),
    F.sum("item_total_usd").alias("sales_total_usd")
)

audit_payments = spark.table("commercial.gold.fact_payments").groupBy(
    "order_id"
).agg(
    F.count("*").alias("payment_record_count"),
    F.sum("payment_value_brl").alias("payments_total_brl")
)

audit_orders = (
    spark.table("commercial.gold.fact_orders")
    .join(audit_sales, on="order_id", how="left")
    .join(audit_payments, on="order_id", how="left")
)

# Block 4: Reconcile monetary amounts and counts
df_cross_fact_audit = audit_orders.agg(
    F.count(F.when(
        ~F.col("item_count").eqNullSafe(
            F.coalesce("sales_item_count", F.lit(0))
        ), 1
    )).alias("item_count_mismatches"),

    F.count(F.when(
        ~F.col("expected_amount_brl").eqNullSafe(
            F.col("sales_total_brl")
        ), 1
    )).alias("sales_brl_mismatches"),

    F.count(F.when(
        ~F.col("expected_amount_usd").eqNullSafe(
            F.col("sales_total_usd")
        ), 1
    )).alias("sales_usd_mismatches"),

    F.count(F.when(
        ~F.col("payment_count").eqNullSafe(
            F.coalesce("payment_record_count", F.lit(0))
        ), 1
    )).alias("payment_count_mismatches"),

    F.count(F.when(
        ~F.col("paid_amount_brl").eqNullSafe(
            F.col("payments_total_brl")
        ), 1
    )).alias("payment_brl_mismatches")
)

display(df_cross_fact_audit)

# Block 5: Final validation
cross_fact_stats = df_cross_fact_audit.first()

assert all(row[-1] == "PASS" for row in relationship_results), \
    "Gold relationship audit failed"

assert all(value == 0 for value in cross_fact_stats), \
    "Cross-fact reconciliation failed"

print("Relationships validated:", len(relationship_results))
print("Cross-fact reconciliation checks:", len(cross_fact_stats))
print("Referential integrity: PASSED")
print("Cross-fact reconciliation: PASSED")
print("GOLD LAYER VALIDATION: PASSED")

# COMMAND ----------

# MAGIC %md
# MAGIC ## 13. Gold Layer Completion Summary
# MAGIC
# MAGIC **Status:** COMPLETED AND VALIDATED
# MAGIC
# MAGIC **Completion date:** 2026-12-21
# MAGIC
# MAGIC ### Final Deliverables
# MAGIC
# MAGIC - 6 dimension tables.
# MAGIC - 4 fact tables.
# MAGIC - 572,634 persisted Gold records.
# MAGIC - 10 table inventory validations passed.
# MAGIC - 25 referential integrity checks passed.
# MAGIC - 5 cross-fact reconciliation checks passed.
# MAGIC - Zero orphan records across audited relationships.
# MAGIC
# MAGIC ### Documented Data Quality Exceptions
# MAGIC
# MAGIC - 775 orders without item records.
# MAGIC - 1 order without payment records.
# MAGIC - 576 orders with monetary reconciliation differences.
# MAGIC - 610 products without an original category.
# MAGIC - 278 customer records and 42 sellers without geographical matches.
# MAGIC - 4 shipping limit dates beyond 2018.
# MAGIC - 329 daily exchange rates carried forward from historical observations.
# MAGIC
# MAGIC These exceptions were preserved and documented rather than
# MAGIC removed or artificially corrected.
# MAGIC
# MAGIC ### Business and Modeling Decisions
# MAGIC
# MAGIC - Preserve all order statuses.
# MAGIC - Maintain distinct fact table granularities.
# MAGIC - Aggregate before joining to prevent fan-out.
# MAGIC - Preserve unknown monetary amounts as NULL.
# MAGIC - Use historical purchase-date exchange rates for USD conversion.
# MAGIC - Use score-based review classifications.
# MAGIC - Avoid direct fact-to-fact relationships in the Power BI semantic model.
# MAGIC
# MAGIC ### Next Phase
# MAGIC
# MAGIC Connect the Gold layer to Power BI, implement the semantic model,
# MAGIC develop DAX measures and build the commercial analytics dashboard.

# COMMAND ----------

