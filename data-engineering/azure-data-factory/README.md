# Azure Data Factory

ARM template exported from the project factory. Resource names are original; the factory name,
storage account and identity identifiers were replaced or removed. The export contained no
passwords or keys.

| File | Content |
|---|---|
| [ARMTemplateForFactory.json](ARMTemplateForFactory.json) | Linked services, datasets and pipelines |
| [ARMTemplateParametersForFactory.json](ARMTemplateParametersForFactory.json) | Deployment parameters |
| [factory/factory.template.json](factory/factory.template.json) | Factory with a system-assigned managed identity |
| [factory/factory.parameters.json](factory/factory.parameters.json) | Factory parameters |

## Pipelines

| Pipeline | Activity | Source | Sink |
|---|---|---|---|
| `pl_ingest_fx_bronze` | `copy_frankfurter_rates` (Copy, REST to JSON) | Frankfurter API, HTTP GET, BRL to USD, ECB provider, 2016-01-01 to 2018-12-31 | `bronze/fx/brl_usd_2016_2018.json` |
| `pl_ingest_olist_bronze` | `copy_olist_csv_to_bronze` (binary Copy, recursive, hierarchy preserved) | `landing/olist/` | `bronze/olist/` |

## Linked services and datasets

| Linked service | Type | Authentication |
|---|---|---|
| `ls_adls_commercial` | Azure Data Lake Storage Gen2 | Managed identity |
| `ls_rest_frankfurter` | REST | Anonymous (public API) |

| Dataset | Type | Location |
|---|---|---|
| `ds_rest_frankfurter` | REST resource | `v2/rates` with fixed query parameters |
| `ds_bronze_fx_json` | JSON | `bronze/fx/` |
| `ds_landing_olist_binary` | Binary | `landing/olist/` |
| `ds_bronze_olist_binary` | Binary | `bronze/olist/` |

The export defines **no triggers**, pipeline parameters or global parameters. Dates and paths are fixed.

## Configured versus executed

| Statement | Evidence |
|---|---|
| Both pipelines were defined and published (2026-12-18) | The exported template |
| Their target paths are the ones the notebooks read | Notebooks `00` and `01` |
| A specific pipeline run succeeded | **Not included.** The export has no run history |

## Deploying (not tested from this copy)

1. Create the factory from the factory template.
2. Set your storage URL in the parameters file and deploy `ARMTemplateForFactory.json`.
3. Grant the factory identity a data role on the storage account, such as Storage Blob Data Contributor.
4. Upload the Olist files to `landing/olist/` and run both pipelines.
