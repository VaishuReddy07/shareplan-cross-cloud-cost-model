"""python -m shareplan.cli --config config/pricing.yaml --data data --out outputs"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from .cost_model import Pricing, by_method, load_inputs, monthly_costs, twelve_months
from .powerbi import export
from .workbook import build_workbook


def run(config: str | Path, data: str | Path, out: str | Path) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pricing = Pricing.load(config)
    sources = yaml.safe_load(Path(config).read_text(encoding="utf-8")).get("sources", [])
    products, customers = load_inputs(data)
    month1 = monthly_costs(products, customers, pricing, 1)
    summary = by_method(month1)
    year = twelve_months(products, customers, pricing)
    month1.to_csv(out / "cost_per_customer.csv", index=False)
    summary.to_csv(out / "cost_by_method.csv", index=False)
    export(year, products, customers, out / "powerbi")
    build_workbook(products, customers, pricing, sources, out / "SharePlan_Cost_Model_and_Plan.xlsx")
    return {"month1": month1, "summary": summary, "year": year}


def main() -> None:
    p = argparse.ArgumentParser(description="Cross-cloud sharing cost model and delivery plan")
    p.add_argument("--config", default="config/pricing.yaml")
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="outputs")
    a = p.parse_args()
    res = run(a.config, a.data, a.out)
    s = res["summary"]
    print(s[["method", "customers", "avg_cost_per_customer_usd", "margin_pct", "file_alternative_usd"]].to_string(index=False))
    print(f"\n12-month provider cost: ${res['year']['cost_per_customer_usd'].sum():,.2f}")


if __name__ == "__main__":
    main()
