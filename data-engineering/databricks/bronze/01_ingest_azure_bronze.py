# Databricks notebook source
import requests
import xml.etree.ElementTree as ET

# Retrieve Azure credentials
container_url = dbutils.secrets.get(
    scope="your-secret-scope",
    key="azure-bronze-sas-url"
).strip()

# List files inside the Olist directory
try:
    response = requests.get(
        container_url,
        params={
            "restype": "container",
            "comp": "list",
            "prefix": "olist/"
        },
        timeout=30,
        allow_redirects=False
    )
except requests.RequestException:
    raise RuntimeError("Azure connection failed") from None

# Validate response
print("HTTP status:", response.status_code)

if response.status_code != 200:
    raise RuntimeError(
        f"Azure error: {response.headers.get('x-ms-error-code')}"
    )

# Extract CSV names from the XML response
root = ET.fromstring(response.content)

source_files = [
    blob.findtext("Name")
    for blob in root.findall("./Blobs/Blob")
    if (blob.findtext("Name") or "").endswith(".csv")
]

# Verify the discovered files
print("CSV files found:", len(source_files))

for name in source_files:
    print(name)

# COMMAND ----------

from urllib.parse import urlsplit, urlunsplit, quote
import os

# Define source and destination
parts = urlsplit(container_url)
target_dir = "/Volumes/commercial/bronze/raw_files/olist"

# Retrieve original file sizes from Azure
source_sizes = {
    blob.findtext("Name"):
    int(blob.findtext("Properties/Content-Length"))
    for blob in root.findall("./Blobs/Blob")
    if blob.findtext("Name") in source_files
}

# Transfer files dynamically
for blob_name in source_files:

    # Build the authenticated file URL
    blob_url = urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path.rstrip("/") + "/" + quote(blob_name, safe="/"),
        parts.query,
        ""
    ))

    filename = blob_name.rsplit("/", 1)[-1]
    target_path = f"{target_dir}/{filename}"

    # Retrieve the file from Azure
    try:
        result = requests.get(
            blob_url,
            timeout=120,
            allow_redirects=False
        )
    except requests.RequestException:
        raise RuntimeError(f"Connection failed: {filename}") from None

    if result.status_code != 200:
        raise RuntimeError(f"Failed: {filename}")

    # Validate received bytes
    if len(result.content) != source_sizes[blob_name]:
        raise RuntimeError(f"Size mismatch: {filename}")

    # Write the file into Databricks
    with open(target_path, "wb") as file:
        file.write(result.content)

    # Verify stored file size
    assert os.path.getsize(target_path) == source_sizes[blob_name]

    print(f"SUCCESS: {filename}")

print("Transfer completed")

# COMMAND ----------

# List stored files
olist_files = dbutils.fs.ls(
    "/Volumes/commercial/bronze/raw_files/olist"
)

fx_files = dbutils.fs.ls(
    "/Volumes/commercial/bronze/raw_files/fx"
)

# Validate file counts
assert len(olist_files) == 9
assert len(fx_files) == 1

# Calculate total stored bytes
all_files = olist_files + fx_files
total_bytes = sum(file.size for file in all_files)

# Display ingestion summary
print("Olist CSV files:", len(olist_files))
print("Exchange rate JSON files:", len(fx_files))
print("Total files:", len(all_files))
print(f"Total size: {total_bytes / 1024**2:.2f} MiB")

display(all_files)

# COMMAND ----------



# COMMAND ----------



# COMMAND ----------



# COMMAND ----------

