"""Cost of sharing a data product within one region versus replicating it across regions or clouds.

One replica serves every customer of the same product in the same target cloud and region, so its
cost is split between them. Customers in the provider's own region read the data in place (zero copy).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

GB_PER_TB = 1024
ROUTES = {
    "same_region": "Same-region share (zero copy)",
    "cross_region_same_cloud": "Cross-region replication",
    "cross_cloud": "Cross-cloud replication",
}


class ModelError(ValueError):
    """Inputs are missing or invalid."""


@dataclass(frozen=True)
class Pricing:
    provider_cloud: str
    provider_region: str
    credit_price: float
    storage_per_tb: float
    replication_credits_per_tb: float
    refresh_overhead_credits: float
    amortisation_months: int
    transfer: dict[str, float]
    eco_saving: float

    @classmethod
    def load(cls, path: str | Path) -> "Pricing":
        cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        try:
            sf, tr = cfg["snowflake"], cfg["transfer_usd_per_tb"]
            p = cls(
                provider_cloud=str(cfg["provider"]["cloud"]),
                provider_region=str(cfg["provider"]["region"]),
                credit_price=float(sf["credit_price_usd"]),
                storage_per_tb=float(sf["storage_usd_per_tb_month"]),
                replication_credits_per_tb=float(sf["replication_credits_per_tb"]),
                refresh_overhead_credits=float(sf["refresh_overhead_credits"]),
                amortisation_months=int(sf["initial_load_amortisation_months"]),
                transfer={k: float(tr[k]) for k in
                          ["same_region", "cross_region_same_cloud", "cross_cloud", "internet_file_delivery"]},
                eco_saving=float(cfg.get("egress_cost_optimizer_saving", 0.0)),
            )
        except KeyError as exc:
            raise ModelError(f"pricing.yaml: missing key {exc}") from exc
        numbers = [p.credit_price, p.storage_per_tb, p.replication_credits_per_tb,
                   p.refresh_overhead_credits, *p.transfer.values()]
        if any(n < 0 for n in numbers):
            raise ModelError("pricing.yaml: prices must be non-negative")
        if p.amortisation_months < 1:
            raise ModelError("pricing.yaml: initial_load_amortisation_months must be at least 1")
        if not 0 <= p.eco_saving < 1:
            raise ModelError("pricing.yaml: egress_cost_optimizer_saving must be in [0, 1)")
        return p

    def transfer_rate(self, route: str) -> float:
        rate = self.transfer[route]
        return rate if route == "same_region" else rate * (1 - self.eco_saving)


def load_inputs(data_dir: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    data_dir = Path(data_dir)
    products = pd.read_csv(data_dir / "products.csv")
    customers = pd.read_csv(data_dir / "customers.csv")
    need_p = {"product_id", "product_name", "size_gb", "monthly_change_pct", "monthly_growth_pct", "refreshes_per_month"}
    need_c = {"customer_id", "customer_name", "product_id", "consumer_cloud", "consumer_region",
              "monthly_fee_usd", "consumer_query_credits"}
    if need_p - set(products.columns):
        raise ModelError(f"products.csv: missing {sorted(need_p - set(products.columns))}")
    if need_c - set(customers.columns):
        raise ModelError(f"customers.csv: missing {sorted(need_c - set(customers.columns))}")
    if products["product_id"].duplicated().any() or customers["customer_id"].duplicated().any():
        raise ModelError("product_id and customer_id must be unique")
    unknown = set(customers["product_id"]) - set(products["product_id"])
    if unknown:
        raise ModelError(f"customers.csv: unknown product_id {sorted(unknown)}")
    if (products["size_gb"] <= 0).any():
        raise ModelError("products.csv: size_gb must be positive")
    if not products["monthly_change_pct"].between(0, 1).all():
        raise ModelError("products.csv: monthly_change_pct must be between 0 and 1")
    if (products["refreshes_per_month"] < 1).any():
        raise ModelError("products.csv: refreshes_per_month must be at least 1")
    return products, customers


def route_for(pricing: Pricing, cloud: str, region: str) -> str:
    if cloud == pricing.provider_cloud and region == pricing.provider_region:
        return "same_region"
    if cloud == pricing.provider_cloud:
        return "cross_region_same_cloud"
    return "cross_cloud"


def monthly_costs(products: pd.DataFrame, customers: pd.DataFrame, pricing: Pricing,
                  month_index: int = 1) -> pd.DataFrame:
    """Cost per customer for one month (month_index 1 = first month; data grows each month)."""
    df = customers.merge(products, on="product_id", how="left")
    df["route"] = [route_for(pricing, c, r) for c, r in zip(df["consumer_cloud"], df["consumer_region"])]
    df["method"] = df["route"].map(ROUTES)
    df["target"] = df["consumer_cloud"] + ":" + df["consumer_region"]
    df["customers_on_replica"] = df.groupby(["product_id", "target"])["customer_id"].transform("count")

    growth = (1 + df["monthly_growth_pct"]) ** (month_index - 1)
    size_tb = df["size_gb"] * growth / GB_PER_TB
    size_tb_initial = df["size_gb"] / GB_PER_TB
    changed_tb = size_tb * df["monthly_change_pct"]
    rate = df["route"].map(pricing.transfer_rate)
    replicated = df["route"] != "same_region"

    df["size_tb"] = size_tb
    df["replica_storage_usd"] = (size_tb * pricing.storage_per_tb).where(replicated, 0.0)
    df["transfer_usd"] = (changed_tb * rate).where(replicated, 0.0)
    credits = changed_tb * pricing.replication_credits_per_tb + df["refreshes_per_month"] * pricing.refresh_overhead_credits
    df["replication_compute_usd"] = (credits * pricing.credit_price).where(replicated, 0.0)
    initial = size_tb_initial * rate + size_tb_initial * pricing.replication_credits_per_tb * pricing.credit_price
    df["initial_load_amortised_usd"] = (initial / pricing.amortisation_months).where(
        replicated & (month_index <= pricing.amortisation_months), 0.0)
    components = ["replica_storage_usd", "transfer_usd", "replication_compute_usd", "initial_load_amortised_usd"]
    df["replica_cost_usd"] = df[components].sum(axis=1)
    for c in components:
        df[c] = df[c] / df["customers_on_replica"]
    df["cost_per_customer_usd"] = df["replica_cost_usd"] / df["customers_on_replica"]

    # Alternative: deliver files from a bucket (one full snapshot plus the month's changes, per customer)
    file_rate = pricing.transfer["internet_file_delivery"]
    df["file_delivery_cost_usd"] = (size_tb + changed_tb) * file_rate + size_tb * pricing.storage_per_tb

    df["margin_usd"] = df["monthly_fee_usd"] - df["cost_per_customer_usd"]
    df["margin_pct"] = df["margin_usd"] / df["monthly_fee_usd"]
    df["month_index"] = month_index
    cols = ["month_index", "customer_id", "customer_name", "product_id", "product_name", "consumer_cloud",
            "consumer_region", "route", "method", "customers_on_replica", "size_tb", *components,
            "replica_cost_usd", "cost_per_customer_usd", "file_delivery_cost_usd", "monthly_fee_usd",
            "margin_usd", "margin_pct", "consumer_query_credits"]
    out = df[cols].copy()
    money = [c for c in cols if c.endswith("_usd")]
    out[money] = out[money].round(2)
    out["size_tb"] = out["size_tb"].round(4)
    out["margin_pct"] = out["margin_pct"].round(4)
    return out


def by_method(costs: pd.DataFrame) -> pd.DataFrame:
    g = costs.groupby("method", sort=False).agg(
        customers=("customer_id", "count"),
        total_cost_usd=("cost_per_customer_usd", "sum"),
        total_fee_usd=("monthly_fee_usd", "sum"),
        file_alternative_usd=("file_delivery_cost_usd", "sum"),
    ).reset_index()
    g["avg_cost_per_customer_usd"] = (g["total_cost_usd"] / g["customers"]).round(2)
    g["margin_pct"] = ((g["total_fee_usd"] - g["total_cost_usd"]) / g["total_fee_usd"]).round(4)
    order = {v: i for i, v in enumerate(ROUTES.values())}
    return g.sort_values("method", key=lambda s: s.map(order)).reset_index(drop=True).round(2)


def twelve_months(products: pd.DataFrame, customers: pd.DataFrame, pricing: Pricing,
                  start: str = "2027-01-01") -> pd.DataFrame:
    frames = []
    for m in range(1, 13):
        f = monthly_costs(products, customers, pricing, m)
        f.insert(0, "month", (pd.Timestamp(start) + pd.DateOffset(months=m - 1)).date())
        frames.append(f)
    return pd.concat(frames, ignore_index=True)
