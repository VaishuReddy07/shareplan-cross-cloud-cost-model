import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml

from shareplan.cost_model import (GB_PER_TB, ModelError, Pricing, by_method, load_inputs,
                                  monthly_costs, route_for, twelve_months)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def pricing():
    return Pricing.load(ROOT / "config/pricing.yaml")


@pytest.fixture()
def inputs():
    return load_inputs(ROOT / "data")


def test_routes(pricing):
    assert route_for(pricing, "AWS", "eu-west-1") == "same_region"
    assert route_for(pricing, "AWS", "us-east-1") == "cross_region_same_cloud"
    assert route_for(pricing, "Azure", "westeurope") == "cross_cloud"


def test_same_region_customers_cost_nothing(pricing, inputs):
    c = monthly_costs(*inputs, pricing)
    assert (c.loc[c["route"] == "same_region", "cost_per_customer_usd"] == 0).all()
    assert (c.loc[c["route"] != "same_region", "cost_per_customer_usd"] > 0).all()


def test_hand_calculation_for_one_customer(pricing, inputs):
    c = monthly_costs(*inputs, pricing).set_index("customer_id")
    # C005: P-POS (6000 GB, 8% change, 4 refreshes), AWS us-east-1, alone on its replica
    tb = 6000 / GB_PER_TB
    storage = tb * 23
    transfer = tb * 0.08 * 20
    compute = (tb * 0.08 * 1.0 + 4 * 0.05) * 3
    initial = (tb * 20 + tb * 1.0 * 3) / 12
    assert c.loc["C005", "customers_on_replica"] == 1
    assert c.loc["C005", "cost_per_customer_usd"] == pytest.approx(storage + transfer + compute + initial, abs=0.01)


def test_replica_cost_is_split_between_its_customers(pricing, inputs):
    c = monthly_costs(*inputs, pricing).set_index("customer_id")
    # C004 and C013 share the P-HOTEL replica in AWS us-east-1
    assert c.loc["C004", "customers_on_replica"] == 2
    assert c.loc["C004", "cost_per_customer_usd"] == pytest.approx(c.loc["C004", "replica_cost_usd"] / 2, abs=0.01)
    assert c.loc["C004", "cost_per_customer_usd"] == c.loc["C013", "cost_per_customer_usd"]


def test_cross_cloud_costs_more_than_cross_region(pricing, inputs):
    s = by_method(monthly_costs(*inputs, pricing)).set_index("method")
    assert s.loc["Cross-cloud replication", "avg_cost_per_customer_usd"] > s.loc["Cross-region replication", "avg_cost_per_customer_usd"]
    assert s["customers"].sum() == len(inputs[1])


def test_eco_saving_reduces_transfer(tmp_path, inputs):
    cfg = yaml.safe_load((ROOT / "config/pricing.yaml").read_text())
    base = monthly_costs(*inputs, Pricing.load(ROOT / "config/pricing.yaml"))
    cfg["egress_cost_optimizer_saving"] = 0.5
    p = tmp_path / "p.yaml"
    p.write_text(yaml.safe_dump(cfg))
    eco = monthly_costs(*inputs, Pricing.load(p))
    assert eco["transfer_usd"].sum() == pytest.approx(base["transfer_usd"].sum() / 2, rel=0.01)


def test_twelve_months_grow_and_stop_amortising(pricing, inputs):
    year = twelve_months(*inputs, pricing)
    assert year["month"].nunique() == 12
    m1 = year[year["month_index"] == 1]["size_tb"].sum()
    m12 = year[year["month_index"] == 12]["size_tb"].sum()
    assert m12 > m1


def test_invalid_pricing_is_rejected(tmp_path):
    cfg = yaml.safe_load((ROOT / "config/pricing.yaml").read_text())
    cfg["snowflake"]["credit_price_usd"] = -1
    p = tmp_path / "bad.yaml"
    p.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ModelError):
        Pricing.load(p)


def test_unknown_product_is_rejected(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(ROOT / "data", d)
    c = pd.read_csv(d / "customers.csv")
    c.loc[0, "product_id"] = "P-NOPE"
    c.to_csv(d / "customers.csv", index=False)
    with pytest.raises(ModelError, match="unknown product_id"):
        load_inputs(d)
