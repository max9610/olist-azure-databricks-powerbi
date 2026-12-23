# Databricks notebook source
# Define Bronze source path
bronze_path = "/Volumes/commercial/bronze/raw_files"

# Read orders CSV into a Spark DataFrame
df_orders = (
    spark.read
    .option("header", "true")
    .option("inferSchema", "false")
    .csv(f"{bronze_path}/olist/olist_orders_dataset.csv")
)

# Inspect data structure
df_orders.printSchema()

# Count records
print("Total records:", df_orders.count())

# Preview data
display(df_orders.limit(5))

# COMMAND ----------

from pyspark.sql import functions as F

# Validate order-level granularity
df_orders_quality = df_orders.agg(

    F.count("*").alias("total_rows"),

    F.countDistinct("order_id").alias("unique_orders"),

    F.count("order_id").alias("non_null_order_ids"),

    F.count(
        F.when(F.col("order_id").isNull(), 1)
    ).alias("null_order_ids"),

    (
        F.count("order_id") - F.countDistinct("order_id")
    ).alias("duplicate_order_ids")
)

display(df_orders_quality)

# COMMAND ----------

# Discover CSV files
csv_files = dbutils.fs.ls(f"{bronze_path}/olist")

# Initialize DataFrame dictionary
dataframes = {}

# Load each CSV dynamically
for file in csv_files:

    if file.name.endswith(".csv"):

        table_name = (
            file.name
            .removesuffix(".csv")
            .removeprefix("olist_")
            .removesuffix("_dataset")
        )

        dataframes[table_name] = (
            spark.read
            .option("header", "true")
            .option("inferSchema", "false")
            .option("escape", '"')
            .option("multiLine", table_name == "order_reviews")
            .csv(file.path)
        )

        print(f"Loaded: {table_name}")

# COMMAND ----------

# Define JSON source
fx_path = f"{bronze_path}/fx/brl_usd_2016_2018.json"

# Detect JSON structure
preview = dbutils.fs.head(fx_path, 256).lstrip("\ufeff \n\r\t")

# Read exchange rate data
dataframes["exchange_rates"] = (
    spark.read
    .option("multiLine", preview.startswith("["))
    .json(fx_path)
)

print("Loaded: exchange_rates")

# COMMAND ----------

# Create dataset inventory
inventory = []

for name, df in dataframes.items():

    inventory.append((
        name,
        df.count(),
        len(df.columns)
    ))

# Display summary
display(
    spark.createDataFrame(
        inventory,
        ["dataset", "total_rows", "total_columns"]
    )
)

# COMMAND ----------

from pyspark.sql import functions as F

# Initialize data quality results
null_profile = []

# Reuse existing row counts
row_counts = {
    name: rows
    for name, rows, columns in inventory
}

# Analyze null values in every dataset
for name, df in dataframes.items():

    null_counts = df.agg(*[
        F.count(
            F.when(F.col(c).isNull(), 1)
        ).alias(c)
        for c in df.columns
    ]).first().asDict()

    total_rows = row_counts[name]

    for column, null_count in null_counts.items():

        null_pct = (
            round(null_count / total_rows * 100, 2)
            if total_rows > 0 else 0.0
        )

        null_profile.append((
            name,
            column,
            null_count,
            null_pct
        ))

# Create consolidated quality report
df_null_profile = spark.createDataFrame(
    null_profile,
    ["dataset", "column", "null_count", "null_pct"]
)

# Display columns containing null values
display(
    df_null_profile
    .filter(F.col("null_count") > 0)
    .orderBy(F.desc("null_pct"))
)

# COMMAND ----------

# Define candidate keys
candidate_keys = {
    "customers": ["customer_id"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "order_reviews": ["review_id", "order_id"],
    "products": ["product_id"],
    "sellers": ["seller_id"],
    "product_category_name_translation": ["product_category_name"],
    "exchange_rates": ["date", "base", "quote"]
}

key_profile = []

# Validate keys for each dataset
for name, keys in candidate_keys.items():

    df = dataframes[name]

    null_condition = F.col(keys[0]).isNull()

    for key in keys[1:]:
        null_condition = null_condition | F.col(key).isNull()

    stats = df.agg(
        F.count("*").alias("total"),
        F.countDistinct(*keys).alias("unique_keys"),
        F.count(F.when(null_condition, 1)).alias("null_keys")
    ).first()

    duplicates = (
        stats.total - stats.unique_keys - stats.null_keys
    )

    key_profile.append((
        name,
        ", ".join(keys),
        stats.total,
        stats.unique_keys,
        stats.null_keys,
        duplicates
    ))

display(
    spark.createDataFrame(
        key_profile,
        ["dataset", "key", "total_rows",
         "unique_keys", "null_keys", "duplicate_keys"]
    )
)

# COMMAND ----------

# Retrieve reviews DataFrame
df_reviews = dataframes["order_reviews"]

# Analyze review IDs and related orders
df_review_duplicates = (
    df_reviews
    .groupBy("review_id")
    .agg(
        F.count("*").alias("total_rows"),
        F.countDistinct("order_id").alias("unique_orders")
    )
    .filter(F.col("total_rows") > 1)
    .orderBy(F.desc("unique_orders"))
)

display(df_review_duplicates.limit(10))

# COMMAND ----------

# Validate composite review key
display(
    df_reviews.agg(
        F.count("*").alias("total_rows"),
        F.countDistinct(
            "review_id", "order_id"
        ).alias("unique_composite_keys")
    )
)

# Check exact duplicate rows
print(
    "Exact duplicate rows:",
    df_reviews.count() - df_reviews.distinct().count()
)

# COMMAND ----------

# Define relationships
relationships = [
    ("orders", "customer_id", "customers", "customer_id"),
    ("order_items", "order_id", "orders", "order_id"),
    ("order_items", "product_id", "products", "product_id"),
    ("order_items", "seller_id", "sellers", "seller_id"),
    ("order_payments", "order_id", "orders", "order_id"),
    ("order_reviews", "order_id", "orders", "order_id"),
    ("products", "product_category_name",
     "product_category_name_translation", "product_category_name")
]

referential_quality = []

# Validate foreign keys
for child, child_key, parent, parent_key in relationships:

    child_df = (
        dataframes[child]
        .select(F.col(child_key).alias("fk"))
        .filter(F.col("fk").isNotNull())
    )

    parent_df = (
        dataframes[parent]
        .select(F.col(parent_key).alias("fk"))
        .distinct()
    )

    orphan_rows = (
        child_df
        .join(parent_df, on="fk", how="left_anti")
        .count()
    )

    referential_quality.append((
        child, child_key, parent, orphan_rows
    ))

display(
    spark.createDataFrame(
        referential_quality,
        ["child_table", "foreign_key",
         "parent_table", "orphan_rows"]
    )
)

# COMMAND ----------

# Identify product categories without translation
missing_translations = (
    dataframes["products"]
    .filter(F.col("product_category_name").isNotNull())
    .join(
        dataframes["product_category_name_translation"],
        on="product_category_name",
        how="left_anti"
    )
    .groupBy("product_category_name")
    .agg(F.count("*").alias("affected_products"))
    .orderBy(F.desc("affected_products"))
)

display(missing_translations)

# COMMAND ----------

df_geo = dataframes["geolocation"]

# Analyze geolocation granularity
total_geo = df_geo.count()
unique_geo_rows = df_geo.distinct().count()

print("Total rows:", total_geo)
print("Unique rows:", unique_geo_rows)
print("Exact duplicates:", total_geo - unique_geo_rows)

display(
    df_geo.agg(
        F.countDistinct(
            "geolocation_zip_code_prefix"
        ).alias("unique_zip_codes")
    )
)

# COMMAND ----------

# Analyze missing dates by order status
df_order_status_quality = (
    dataframes["orders"]
    .groupBy("order_status")
    .agg(
        F.count("*").alias("total_orders"),

        F.count(
            F.when(F.col("order_approved_at").isNull(), 1)
        ).alias("missing_approval"),

        F.count(
            F.when(F.col("order_delivered_carrier_date").isNull(), 1)
        ).alias("missing_carrier_date"),

        F.count(
            F.when(F.col("order_delivered_customer_date").isNull(), 1)
        ).alias("missing_delivery_date")
    )
    .orderBy(F.desc("total_orders"))
)

display(df_order_status_quality)

# COMMAND ----------

# MAGIC %md
# MAGIC # Bronze Data Profiling Summary
# MAGIC
# MAGIC ## Dataset Inventory
# MAGIC - 10 datasets
# MAGIC - 1,551,690 total records
# MAGIC - 120.39 MiB of source files
# MAGIC
# MAGIC ## Data Quality Findings
# MAGIC - No null values in the evaluated candidate keys.
# MAGIC - Review ID requires a composite key: review_id + order_id.
# MAGIC - Geolocation contains 261,831 exact duplicate rows.
# MAGIC - Geolocation contains 19,015 distinct ZIP code prefixes.
# MAGIC - 13 products have no matching category translation.
# MAGIC - Some delivered orders have missing lifecycle timestamps.
# MAGIC
# MAGIC ## Silver Transformation Plan
# MAGIC - Apply explicit data types.
# MAGIC - Remove exact geolocation duplicates.
# MAGIC - Consolidate geographic reference data.
# MAGIC - Handle missing category translations.
# MAGIC - Validate order lifecycle timestamps.
# MAGIC - Preserve legitimate null values.
# MAGIC - Create Delta tables.

# COMMAND ----------

