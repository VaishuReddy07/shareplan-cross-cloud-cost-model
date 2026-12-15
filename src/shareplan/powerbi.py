"""Export a star schema for the Power BI consumption dashboard (see powerbi/README.md)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .cost_model import ROUTES


def export(costs_12m: pd.DataFrame, products: pd.DataFrame, customers: pd.DataFrame, out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    first = costs_12m[costs_12m["month_index"] == 1]
    dim_customer = customers.merge(first[["customer_id", "route"]], on="customer_id")
    dim_method = pd.DataFrame({"route": list(ROUTES), "method": list(ROUTES.values()),
                               "sort_order": range(1, len(ROUTES) + 1)})
    months = sorted(costs_12m["month"].unique())
    dim_date = pd.DataFrame({"month": months})
    dim_date["year"] = [m.year for m in months]
    dim_date["month_name"] = [m.strftime("%b %Y") for m in months]
    dim_date["month_number"] = [m.month for m in months]
    dim_date["month_index"] = range(1, len(months) + 1)
    fact = costs_12m[["month", "customer_id", "product_id", "route", "customers_on_replica", "size_tb",
                      "replica_storage_usd", "transfer_usd", "replication_compute_usd",
                      "initial_load_amortised_usd", "cost_per_customer_usd", "file_delivery_cost_usd",
                      "monthly_fee_usd", "consumer_query_credits"]]
    files = {
        "dim_customer.csv": dim_customer,
        "dim_product.csv": products,
        "dim_method.csv": dim_method,
        "dim_date.csv": dim_date,
        "fact_monthly_cost.csv": fact,
    }
    paths = []
    for name, df in files.items():
        p = out / name
        df.to_csv(p, index=False)
        paths.append(p)
    return paths
