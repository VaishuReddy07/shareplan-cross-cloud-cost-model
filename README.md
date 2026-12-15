# SharePlan - Cross-Cloud Sharing Cost Model & Delivery Plan Tracker

SharePlan answers two questions for a data provider that shares data products with customers on
different clouds and regions:

1. **What does it cost to serve each customer**, depending on whether the data is shared in place
   (same region), replicated to another region, or replicated to another cloud - and how does that
   compare with sending files?
2. **How do we roll out the chosen option** - milestones, dependencies, risks, owners and a
   weekly follow-up.

## Results on the sample data (18 customers, 3 products, first month)

| Sharing method | Customers | Avg provider cost / customer / month | Margin |
|---|---|---|---|
| Same-region share (zero copy) | 6 | $0 | 100% |
| Cross-region replication | 5 | $88 | 89% |
| Cross-cloud replication | 7 | $173 | 83% |

Findings the model surfaces:
* One replica serves every customer of a product in the same target region, so the **second customer
  in a region halves the cost** of the first (C004 and C013 share one replica).
* **Refresh frequency matters more than size for small products**: the hotel product refreshed
  720 times a month costs more to replicate to a lone cross-cloud customer ($154) than to deliver
  as files ($109). Offering hourly refresh as a paid option fixes this (risk R-02).
* For large products (POS, 6 TB), replication is 3-5x cheaper than file delivery.

## Outputs (`outputs/`)

| File | What it is |
|---|---|
| `SharePlan_Cost_Model_and_Plan.xlsx` | Live model (formulas) + Method Summary + Dashboard charts + Delivery Plan (dates calculate from dependencies) + RAID + Jira-style Backlog + Weekly Follow-up template |
| `cost_per_customer.csv`, `cost_by_method.csv` | Month-1 results |
| `powerbi/*.csv` | Star schema (fact + 4 dimensions, 12 months) for the Power BI dashboard |

## Project layout

```
config/pricing.yaml     all prices and rates (one place to change them)
data/                   products.csv, customers.csv (sample, fictional companies)
src/shareplan/          cost_model.py, workbook.py, plan.py, powerbi.py, cli.py
sql/                    01_cost_attribution.sql - actual costs from Snowflake ACCOUNT_USAGE
powerbi/                measures.dax, theme, step-by-step dashboard build guide
tests/                  model maths, plan integrity, star schema, Excel-vs-Python check
```

## Run it

```bash
make install   # pip install -e ".[dev]"
make test      # 13 tests (Excel check needs LibreOffice; skipped without it)
make build     # writes everything to outputs/
```

## How the cost is calculated

For a customer whose cloud and region differ from the provider's (`config/pricing.yaml`):

```
replica cost / month = size_TB x storage price
                     + size_TB x monthly change x transfer price (cross-region or cross-cloud)
                     + (size_TB x monthly change x credits per TB + refreshes x overhead credits) x credit price
                     + (first full copy transfer + compute) / amortisation months
cost per customer    = replica cost / customers of the same product in the same cloud and region
```

Customers in the provider's own region read the data in place: no copy, no transfer.
File delivery alternative = (one full snapshot + the month's changes) x internet egress + extract storage.

All prices are planning assumptions (sources listed in `pricing.yaml`). After the pilot, run
`sql/01_cost_attribution.sql` to measure real replication credits, bytes transferred and storage,
then update the rates.

## Power BI

See `powerbi/README.md`: load the five CSVs, create the relationships, paste `measures.dax`, apply
the theme and build the page described there (about 15 minutes). A `.pbix` file is not included
because it can only be created in Power BI Desktop. The Excel Dashboard sheet gives the same
headline view without Power BI.
