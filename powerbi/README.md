# Power BI consumption dashboard

`make build` writes a star schema to `outputs/powerbi/` (12 months, January to December 2027).
A `.pbix` file is binary and is built in Power BI Desktop; these steps take about 15 minutes.

## 1. Load the data
Home > Get data > Text/CSV, load all five files from `outputs/powerbi/`:

| Table | Grain | Key |
|---|---|---|
| `fact_monthly_cost` | one row per customer per month | `customer_id`, `month`, `product_id`, `route` |
| `dim_customer` | one row per customer | `customer_id` |
| `dim_product` | one row per data product | `product_id` |
| `dim_method` | one row per sharing method | `route` |
| `dim_date` | one row per month | `month` |

Set `month` to type Date in both `fact_monthly_cost` and `dim_date`.

## 2. Relationships (Model view, all many-to-one, single direction)
* `fact_monthly_cost[customer_id]` -> `dim_customer[customer_id]`
* `fact_monthly_cost[product_id]` -> `dim_product[product_id]`
* `fact_monthly_cost[route]` -> `dim_method[route]`
* `fact_monthly_cost[month]` -> `dim_date[month]`

Sort `dim_method[method]` by `dim_method[sort_order]` and `dim_date[month_name]` by `dim_date[month_index]`.

## 3. Measures
Paste the measures from `measures.dax` into `fact_monthly_cost`. Format currency measures as `$`
with 0 decimals and `Margin %`, `Cost MoM %` as percentage.

## 4. Theme
View > Themes > Browse for themes > `shareplan_theme.json`.

## 5. Page layout ("Sharing cost")
| Position | Visual | Fields |
|---|---|---|
| Top row | 4 cards | Total Cost, Total Fees, Margin %, Customers on Replicas |
| Left | Clustered bar | Axis `dim_method[method]`, value `Avg Monthly Cost per Customer` |
| Right | Line chart | Axis `dim_date[month_name]`, values `Total Cost`, `File Delivery Alternative` |
| Bottom left | Stacked column | Axis `dim_customer[customer_name]`, values Replica Storage, Transfer, Replication Compute, Initial Load |
| Bottom right | Table | customer_name, product_name, method, Avg Monthly Cost per Customer, Margin %, Price Floor at 70% Margin |
| Slicers | | `dim_product[product_name]`, `dim_customer[consumer_cloud]`, `dim_date[month_name]` |

## 6. Switch to actual costs
After the pilot, point Power BI at the Snowflake views in `sql/01_cost_attribution.sql`
(`V_ACTUAL_COST_PER_CUSTOMER`) with the Snowflake connector, and compare against the model.
