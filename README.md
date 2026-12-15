# SharePlan

SharePlan is a cost model for sharing data with customers on different clouds and in different regions, along with a plan for rolling it out.

The question I wanted to answer was simple: what does each customer actually cost to serve? A customer in the same region as the provider can read the data in place, so it costs the provider nothing. A customer in another region or on another cloud needs their own copy, and that copy has to be stored, kept up to date and transferred. I wanted real numbers for that, and a comparison with just sending files.

## What I found

I used sample data with 18 made-up customers and 3 data products, looking at the first month.

The 6 customers in the provider's own region cost nothing. The 5 customers in another region on the same cloud cost about $88 each per month on average, which still leaves an 89% margin on what they pay. The 7 customers on another cloud cost about $173 each, an 83% margin.

A couple of results surprised me. One copy can serve every customer of the same product in the same region, so when a second customer joins, the cost for both is cut in half. Customers C004 and C013 share a copy like this.

For small datasets, the number of refreshes matters more than the size. The hotel product refreshes 720 times a month. Keeping a copy of it for one customer on another cloud costs about $154 a month, while sending them files would cost about $109. Charging extra for hourly updates would sort that out.

Big datasets go the other way: the 6 TB point-of-sale product is 3 to 5 times cheaper to copy than to send as files.

## What's in here

All the prices and rates are in one file, `config/pricing.yaml`. The sample products and customers are in `data/`. The Python code in `src/shareplan/` runs the cost model, builds the Excel workbook and exports the data for Power BI. `sql/` has a script that pulls real usage and costs out of Snowflake, and `powerbi/` has the measures, a colour theme and instructions for the dashboard.

The main output is `outputs/SharePlan_Cost_Model_and_Plan.xlsx`. Besides the cost model and a dashboard with charts, it has the delivery plan, a risk log, a Jira-style backlog and a weekly follow-up sheet. In the delivery plan, the dates update by themselves when you change a task's length or what it depends on.

## Running it

```bash
make install
make test
make build
```

`make build` writes everything to `outputs/`. One test checks the Excel numbers against the Python numbers; it needs LibreOffice and is skipped if you don't have it.

## How the cost is calculated

For a customer outside the provider's region, the monthly cost of their copy adds up four things: storing the copy, transferring whatever changed that month, the Snowflake compute used to update it, and the first full copy, spread over 12 months. Transfers between clouds cost more than transfers between regions on the same cloud. That total is then split between all the customers who use the same copy.

For comparison, sending files means one full snapshot plus that month's changes, sent over the internet, plus storing the export.

All the prices are planning assumptions, and the sources are listed in `pricing.yaml`. Once a pilot is running, `sql/01_cost_attribution.sql` pulls the actual compute, transfer and storage numbers from Snowflake, so the guesses can be replaced with real costs.

## Power BI

`make build` also writes five CSV files to `outputs/powerbi/` covering 12 months of costs. `powerbi/README.md` walks through loading them, linking the tables, adding the measures and laying out the page, which takes about 15 minutes. I couldn't include a .pbix file because those can only be made in Power BI Desktop. If you don't have Power BI, the Dashboard sheet in the Excel file shows the same main numbers.
