# SharePlan

A cost model for sharing data products across clouds and regions, plus the plan I'd use to roll it out.

The question behind it: when a data provider has customers on different clouds and in different regions, what does each customer actually cost to serve? A customer in the same region can read the data in place for free. A customer in another region or on another cloud needs a copy, and that copy costs storage, compute and transfer fees. I wanted to put real numbers on that and compare it with simply sending files.

## What I found

Using the sample data (18 fictional customers, 3 data products, first month):

| How the customer gets the data | Customers | Average cost per customer per month | Margin |
|---|---|---|---|
| Same region, no copy | 6 | $0 | 100% |
| Copy in another region, same cloud | 5 | $88 | 89% |
| Copy on another cloud | 7 | $173 | 83% |

A few things I didn't expect:

- One copy can serve every customer of the same product in the same region, so the second customer there halves the cost for both. Customers C004 and C013 share one copy, for example.
- For small datasets, how often you refresh matters more than size. The hotel product refreshes 720 times a month, and replicating it for a single customer on another cloud costs about $154, while sending files would cost about $109. Charging extra for hourly refresh would fix that.
- For big datasets it's the opposite. The 6 TB point-of-sale product is 3 to 5 times cheaper to replicate than to send as files.

## What's in the repo

```
config/pricing.yaml   every price and rate, in one place
data/                 products.csv and customers.csv (sample data, made-up companies)
src/shareplan/        the cost model, the Excel builder, the plan data, the Power BI export, the CLI
sql/                  a script that pulls real usage and costs from Snowflake
powerbi/              DAX measures, a colour theme and a guide for building the dashboard
tests/                checks on the maths, the plan and the exported data, and Excel vs Python
outputs/              the finished workbook, the CSV results and the Power BI files
```

The main file is `outputs/SharePlan_Cost_Model_and_Plan.xlsx`. It has the cost model, a summary by sharing method, a dashboard with charts, the delivery plan (dates move automatically when a task changes), a risk log, a Jira-style backlog and a weekly follow-up sheet.

## Running it

```bash
make install   # pip install -e ".[dev]"
make test      # the Excel check needs LibreOffice and is skipped without it
make build     # writes everything to outputs/
```

## How the cost is worked out

For a customer outside the provider's region, the monthly cost of their copy is:

- storage of the copy (size in TB x storage price)
- transfer of what changed that month (changed TB x transfer price for another region or another cloud)
- replication compute (changed TB x credits per TB, plus a small fixed amount per refresh, x credit price)
- the first full copy, spread over 12 months

That total is divided by the number of customers who share the copy. The file alternative is one full snapshot plus the month's changes sent over the internet, plus storage for the extract.

All prices are planning assumptions, and the sources are listed in `pricing.yaml`. Once a pilot is running, `sql/01_cost_attribution.sql` pulls the real replication credits, transfer volumes and storage from Snowflake, so you can replace the guesses with actual numbers.

## Power BI

`make build` writes five CSV files to `outputs/powerbi/`: one fact table and four dimension tables covering 12 months. `powerbi/README.md` explains how to load them, link them, add the measures and lay out the page, which takes about 15 minutes. I haven't included a .pbix file because those can only be made in Power BI Desktop. If you don't have Power BI, the Dashboard sheet in the Excel file shows the same headline numbers.
