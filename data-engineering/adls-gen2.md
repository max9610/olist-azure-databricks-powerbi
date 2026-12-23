# Azure Data Lake Storage Gen2

The project storage account has the hierarchical namespace enabled (`isHnsEnabled = true`),
confirmed by the author in the Azure Portal. The account name is not published.

## Paths used by the code

| File system | Path | Written by | Read by |
|---|---|---|---|
| `landing` | `olist/` | No code in this repository | ADF `pl_ingest_olist_bronze` |
| `bronze` | `olist/` | ADF `pl_ingest_olist_bronze` | Notebook `01` |
| `bronze` | `fx/brl_usd_2016_2018.json` | ADF `pl_ingest_fx_bronze` | Notebook `00` |

This lists what the definitions reference, not a full inventory of the account.

## Access

| Client | Endpoint | Authentication |
|---|---|---|
| Azure Data Factory | `dfs` | Managed identity of the factory |
| Databricks notebooks | `blob` | SAS URL kept in a Databricks secret scope |

The Blob endpoint also works on accounts with a hierarchical namespace.

Role assignments, network rules, lifecycle policies and access control lists are not documented here.
