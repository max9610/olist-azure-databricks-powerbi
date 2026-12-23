# Data engineering

Ingestion with Azure Data Factory into ADLS Gen2, then Databricks notebooks that build the
`commercial` catalog following a Bronze, Silver, Gold design. Files are exports from the project;
only infrastructure identifiers and secret names were replaced or removed.

| Component | Documentation |
|---|---|
| Azure Data Factory: 2 pipelines, 4 datasets, 2 linked services | [azure-data-factory](azure-data-factory/README.md) |
| ADLS Gen2 paths and access | [adls-gen2.md](adls-gen2.md) |
| Databricks: 5 notebooks | Below |

## Notebooks

| Notebook | Input | Transformation | Output |
|---|---|---|---|
| [00 · setup](databricks/setup/00_setup_commercial_project.py) | Azure Storage file, reached with a SAS URL kept in Databricks secrets | Creates catalog, schemas, volume and folders; checks storage access; downloads the exchange-rate file | `commercial.bronze.raw_files/fx/` |
| [01 · ingest](databricks/bronze/01_ingest_azure_bronze.py) | `olist/` folder of an Azure Storage container | Python client of the Azure Storage REST API: lists blobs, downloads the CSV files, verifies byte sizes and file counts | `commercial.bronze.raw_files/olist/` (9 CSV files) |
| [02 · profile](databricks/bronze/02_profile_bronze.py) | Raw files | Read-only PySpark profiling: row counts, nulls, candidate keys, orphan rows, missing translations, duplicates | Displayed reports; writes no tables |
| [03 · silver](databricks/silver/03_transform_silver.py) | Raw files | Typing and standardization, quality flags, two manual category translations, geolocation deduplication, assertions before each write | 10 Delta tables in `commercial.silver` |
| [04 · gold](databricks/gold/04_build_gold.py) | Silver tables | Dimensional model, calendar, daily exchange rates with forward fill, BRL to USD at purchase date, order reconciliation, delivery metrics, final audit | 6 dimensions and 4 facts in `commercial.gold` |

The semantic model imports 8 of the 10 Gold tables (`dim_geolocation` and `dim_exchange_rate` are not imported).
See the [column contract](gold-model-contract.md).

## Recorded results

Taken from the notebooks' own summaries; the notebooks were not re-run for this publication.

| Item | Value |
|---|---|
| Source records (Bronze) | 1,551,690 |
| Silver records | 1,289,861, after removing 261,831 exact duplicate geolocation rows and adding 2 translations |
| Gold records | 572,634 |
| Final Gold audit | 10 table checks, 25 referential integrity checks, 5 cross-fact reconciliation checks |
| Preserved exceptions | 775 orders without items, 1 without payment, 576 with amount differences, 610 products without category, 329 carried-forward exchange-rate days |

## Running them

1. Import the files into a Unity Catalog enabled Databricks workspace.
2. Create a secret scope with the keys `azure-bronze-sas-url` and `azure-fx-sas-url`, and replace
   `your-secret-scope` and `your-storage-account`.
3. Load the storage account with the [Data Factory pipelines](azure-data-factory/README.md).
4. Run `00` to `04` in order. They write with full overwrite.

`00` also contains connectivity diagnostics kept from development.

## Not included

| Item | Status |
|---|---|
| Run logs | Not exported. Two successful manual ADF Debug runs are [recorded](azure-data-factory/README.md#recorded-executions) |
| Test of the sanitized copy | ADF templates not deployed or run; notebooks not run |
| Step that places the Olist files in `landing/` | No code or definition found |
| Triggers and orchestration | None defined in Data Factory or in the Databricks workspace |
| Storage configuration (roles, network, lifecycle) | Not exported |
| Standalone SQL scripts | None; SQL is limited to the DDL in `00` |

## Sample data

[Exchange-rate sample](exchange-rates/brl_usd_sample.json): first 5 of 768 records of a local copy of
the BRL to USD file (2015-12-31 to 2018-12-31), in the format returned by the API. Its rates match the
values loaded in the semantic model.

Source: ECB statistics, through the Frankfurter API. BRL to USD is a cross rate computed by Frankfurter.
See [data sources and reuse terms](../README.md#data-sources).
