# Olist E-Commerce Analytics — End-to-End Data Engineering & Business Intelligence

End-to-end commercial analytics on the Brazilian Olist e-commerce dataset: a cloud data
platform on Azure and Databricks, and a Power BI semantic model and report delivered as a
Power BI Project (PBIP / TMDL / PBIR).

The solution, its workspace and its Power BI project are named **Commercial Analytics**.

> **Repository status.** Data Factory definitions, Databricks notebooks, the semantic model and the
> report are included. Run logs and cloud configuration are not.

## Architecture

```mermaid
flowchart TB
    subgraph SRC["Sources"]
        O["Olist CSV files"]
        X["Frankfurter API<br/>ECB rates"]
    end
    subgraph ADLS["ADLS Gen2"]
        L["landing/olist"]
        BO["bronze/olist"]
        BF["bronze/fx"]
    end
    subgraph DBX["Databricks"]
        V[("Bronze<br/>Unity Catalog<br/>volume")]
        S[("Silver<br/>10 Delta tables")]
        G[("Gold<br/>10 Delta tables")]
    end
    subgraph PBI["Power BI"]
        M["Semantic model"]
        R["Power BI report"]
        P["Workspace · App<br/>Deployment<br/>pipeline"]
    end
    O -.-> L
    L -->|"ADF pl_ingest_olist_bronze"| BO
    X -->|"ADF pl_ingest_fx_bronze"| BF
    BO -->|"01 · Python"| V
    BF -->|"00 · Python"| V
    V -->|"03 · PySpark"| S
    S -->|"04 · PySpark"| G
    G -->|"Import, 8 tables"| M
    M --> R
    R --> P
```

The dotted arrow is a step with no code in this repository.

| Capability | Technology | Evidence here |
|---|---|---|
| API ingestion | Azure Data Factory Copy activity, REST to JSON | [ADF definitions](data-engineering/azure-data-factory/README.md) |
| File ingestion | ADF binary copy; Python client of the Azure Storage REST API | ADF definitions, notebooks `00`, `01` |
| Storage | ADLS Gen2, managed identity and SAS access | [adls-gen2.md](data-engineering/adls-gen2.md) |
| Profiling and data quality | PySpark, assertions, audit cells | Notebooks `02`, `03`, `04` |
| Transformation and modelling | PySpark, Delta Lake managed tables, Unity Catalog | Notebooks `03`, `04` |
| SQL | Catalog, schema and volume DDL | Notebook `00` |
| Analytics | TMDL, DAX, row-level security, PBIR | Model and report folders |
| Delivery | Power BI Service | [Documented](docs/09-power-bi-service.md) |

## Power BI solution

- 15 tables, 89 DAX measures and 21 relationships (14 active)
- Five report pages plus two hidden order pages (drillthrough and lookup)
- BRL / USD currency switch, year-over-year and rolling three-month analysis, cohort retention
- Static and dynamic row-level security by customer state

## Results

Figures measured on the loaded model.

| Area | Result |
|---|---|
| Data Factory runs | Manual Debug runs of the original pipelines succeeded: Olist files on 2026-12-17 (29 s), exchange rates on 2026-12-18 (24 s), as observed by the author in ADF Studio |
| Medallion layers | 1,551,690 source records · 1,289,861 Silver · 572,634 Gold (as recorded in the notebooks) |
| Volume | 99,441 orders · 112,650 items · 103,886 payments · 99,224 reviews |
| Period | Purchases from September 2016 to October 2018 |
| Merchandise value | BRL 13,591,643.70 · USD 4,050,148.91 |
| Currency conversion | Every date and rate pair in sales and payments matches the source rate file. The previous rate is carried forward on 27,000 item rows and 25,154 payment rows |
| Order reconciliation | 98,089 matched · 775 without items · 367 paid above items · 209 paid below items · 1 without payment |
| Data quality flags | 189 invalid date sequences · 23 incomplete deliveries · 4 shipping limits after 2018 · 3 undefined payment types · 2 zero installments |
| Best Practice Analyzer | Violations reduced from 354 to 313 with changes that do not alter DAX |
| Performance | A candidate DAX optimization showed no measurable gain in benchmarks and was reverted |
| Security regression | 137,060 measure values compared before and after the security changes, with no role applied: 0 differences |

## Row-level security

`RLS_Dynamic` maps the signed-in user to customer states through a permission table.
`dim_order` is not related to the customer dimension, so it has its own filter. All users
share one analysis cutoff date, stored as a single value.

| Test profile | States | Orders* |
|---|---|---|
| `gerente.usa@example.com` | SP | 41,736 |
| `gerente.europa@example.com` | RJ, MG | 24,479 |
| `gerente.canada@example.com` | PR | 5,045 |
| `invitado@example.com` | none | no transactional data |

\* With the report page filter (purchases up to 2018-08-31). Verified manually with *View as*.
User addresses in this repository are placeholders. Details: [design](docs/07-rls-design.md)
and [validation](docs/08-rls-validation.md).

## Power BI Service

Published to a Premium Per User workspace with an App and a three-stage deployment pipeline
(Development, Test, Production). Cloud connection to Databricks, without an on-premises gateway.
Observed refresh durations: 22 s (Production) and 19 s (Test). These are manual observations
by the author; no logs are included.

## Getting started

**Data platform.** Deploy the [Data Factory pipelines](data-engineering/azure-data-factory/README.md), then
run the [notebooks](data-engineering/README.md#running-them).

**Power BI.** Requirements: Power BI Desktop with Power BI Project support, and a Databricks SQL
warehouse that exposes the tables in the [Gold contract](data-engineering/gold-model-contract.md).

1. Open `CommercialAnalytics.pbip`.
2. **Transform data → Edit parameters**: set `DatabricksHost` and `DatabricksHttpPath`.
3. Sign in to Databricks with your own credentials and refresh.
4. Replace the sample addresses in the `security_user_state` table with your users.
5. After publishing, add them to `RLS_Dynamic` only, with the Viewer role.

Report tooling (Node.js 22): `cd report-tools && npm install && npm run validate`.

## Repository structure

```text
olist-azure-databricks-powerbi/
├── CommercialAnalytics.pbip
├── CommercialAnalytics.Report/          report definition (PBIR)
├── CommercialAnalytics.SemanticModel/   semantic model (TMDL)
├── data-engineering/                    ADF, ADLS Gen2, Databricks notebooks, Gold contract
├── docs/                                project log, in Spanish
└── report-tools/                        report build, validation and model scripts
```

## Known limitations

- No run logs are included, and storage roles and network settings are not documented.
- Loads are full overwrites over a fixed date range; there is no incremental processing or trigger.
- The successful runs above belong to the original factory. The sanitized templates and notebooks in
  this repository have not been deployed or executed.
- This published copy was checked offline; opening and refreshing it needs your own workspace.
- Report pages use a fixed date filter (up to 2018-08-31) that does not move with new data.
- The permission table is static; changing permissions requires republishing.
- Power BI Service validation was manual.

## Data sources

### Olist Brazilian E-Commerce Dataset

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
published by Olist on Kaggle under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

- **Changes made here:** typing and cleaning, removal of duplicate geolocation rows, two manual category
  translations, dimensional modelling, aggregation and conversion of amounts to USD.
- **Included in this repository:** no dataset files. Figures derived from the data, and three order
  identifiers in the report definition and in [docs/08](docs/08-rls-validation.md).
- **Reuse:** that material keeps the dataset terms: attribution, non-commercial use only, and share-alike
  for adaptations.

### Exchange rates

Source: [Frankfurter API](https://frankfurter.dev/) (`providers=ecb`), based on the
[euro foreign exchange reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)
of the European Central Bank. Source of the underlying statistics: ECB statistics.

| Step | Transformation |
|---|---|
| Frankfurter | BRL to USD is a cross rate (EUR/USD ÷ EUR/BRL), rounded to five significant digits. The ECB does not publish it in this form |
| Data Factory | Saves the API response as JSON, without changing values |
| Silver | Casts the fields to their data types |
| Gold | Builds a daily calendar (2016–2018), carries the last rate forward on non-publication days and flags those rows |
| Gold | Converts BRL amounts to USD with the rate for the purchase date, stored with four decimals |

The [sample file](data-engineering/exchange-rates/brl_usd_sample.json) holds 5 unmodified records of the
API response. The ECB allows free reuse of its statistics when the source is quoted and they are not
modified ([reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html));
changes must be stated ([disclaimer](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)).
The reference rates are published for information purposes only. Frankfurter states that provider terms
apply to its data ([license](https://frankfurter.dev/license/)).

## Code license

No license file has been chosen for the code yet. The data terms above do not grant rights to the code.
