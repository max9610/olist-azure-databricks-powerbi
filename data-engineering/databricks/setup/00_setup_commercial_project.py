# Databricks notebook source
# Create the project catalog
spark.sql("CREATE CATALOG IF NOT EXISTS commercial")

# Create Medallion Architecture schemas
spark.sql("CREATE SCHEMA IF NOT EXISTS commercial.bronze")
spark.sql("CREATE SCHEMA IF NOT EXISTS commercial.silver")
spark.sql("CREATE SCHEMA IF NOT EXISTS commercial.gold")

# Create a managed volume for source files
spark.sql("CREATE VOLUME IF NOT EXISTS commercial.bronze.raw_files")

# Verify created schemas
display(spark.sql("SHOW SCHEMAS IN commercial"))


# COMMAND ----------

# Define the base volume path
base_path = "/Volumes/commercial/bronze/raw_files"

# Create source directories
dbutils.fs.mkdirs(f"{base_path}/olist")
dbutils.fs.mkdirs(f"{base_path}/fx")

# Verify directory structure
display(dbutils.fs.ls(base_path))

# COMMAND ----------

import requests

url = "https://your-storage-account.blob.core.windows.net/bronze/fx/brl_usd_2016_2018.json"

response = requests.head(url, timeout=15)

print("HTTP status:", response.status_code)
print("Azure error:", response.headers.get("x-ms-error-code"))
print("Azure reached:", bool(response.headers.get("x-ms-request-id")))

# COMMAND ----------

import requests

# Retrieve the SAS URL securely
sas_url = dbutils.secrets.get(
    scope="your-secret-scope",
    key="azure-fx-sas-url"
)

# Test authenticated access to Azure
try:
    response = requests.get(
        sas_url, timeout=30, allow_redirects=False
    )

    print("HTTP status:", response.status_code)

    if response.status_code == 200:
        print("Connection successful")
        print("Bytes received:", len(response.content))

except requests.RequestException:
    print("Connection failed")

# COMMAND ----------

import xml.etree.ElementTree as ET

print("HTTP status:", response.status_code)
print("Azure reached:", bool(response.headers.get("x-ms-request-id")))
print("Azure error:", response.headers.get("x-ms-error-code"))

try:
    error = ET.fromstring(response.content)
    print("Error code:", error.findtext("Code"))
except ET.ParseError:
    print("No Azure XML error found")

# COMMAND ----------

import requests
from urllib.parse import urlsplit, parse_qs

# Retrieve the updated secret
sas_url = dbutils.secrets.get(
    scope="your-secret-scope",
    key="azure-fx-sas-url"
).strip()

# Verify SAS configuration without exposing credentials
params = parse_qs(urlsplit(sas_url).query)

print("Permissions:", params.get("sp"))
print("Resource type:", params.get("sr"))
print("User delegation:", "skoid" in params)

# Execute a new request
try:
    response = requests.get(
        sas_url, timeout=30, allow_redirects=False
    )

    print("HTTP status:", response.status_code)
    print("Azure error:", response.headers.get("x-ms-error-code"))

except requests.RequestException:
    print("Connection failed")

# COMMAND ----------

# Store the file received from Azure
target_path = "/Volumes/commercial/bronze/raw_files/fx/brl_usd_2016_2018.json"

if response.status_code == 200:
    with open(target_path, "wb") as file:
        file.write(response.content)

    print("File stored successfully")

    display(dbutils.fs.ls(
        "/Volumes/commercial/bronze/raw_files/fx"
    ))

# COMMAND ----------



# COMMAND ----------



# COMMAND ----------



# COMMAND ----------



# COMMAND ----------

