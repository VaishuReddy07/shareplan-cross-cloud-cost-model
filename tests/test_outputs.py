import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from shareplan import plan
from shareplan.cli import run

ROOT = Path(__file__).resolve().parents[1]
RECALC = Path("/mnt/skills/public/xlsx/scripts/recalc.py")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("out")
    res = run(ROOT / "config/pricing.yaml", ROOT / "data", out)
    return out, res


def test_plan_dependencies_exist_and_have_no_cycles():
    ids = {t[0] for t in plan.TASKS}
    deps = {t[0]: t[4] for t in plan.TASKS}
    assert all(d == "" or d in ids for d in deps.values())
    for tid in ids:
        seen, cur = set(), tid
        while deps[cur]:
            assert cur not in seen, f"cycle at {tid}"
            seen.add(cur)
            cur = deps[cur]
    assert all(t[5] > 0 for t in plan.TASKS)


def test_backlog_keys_unique_and_linked():
    keys = [b[0] for b in plan.BACKLOG]
    assert len(keys) == len(set(keys))
    epics = {b[0] for b in plan.BACKLOG if b[1] == "Epic"}
    assert all(b[3] in epics for b in plan.BACKLOG if b[1] != "Epic")


def test_powerbi_star_schema_integrity(built):
    out, _ = built
    pb = out / "powerbi"
    fact = pd.read_csv(pb / "fact_monthly_cost.csv")
    for dim, key in [("dim_customer", "customer_id"), ("dim_product", "product_id"),
                     ("dim_method", "route"), ("dim_date", "month")]:
        d = pd.read_csv(pb / f"{dim}.csv")
        assert d[key].is_unique, dim
        assert set(fact[key]) <= set(d[key]), dim
    assert len(fact) == 12 * len(pd.read_csv(pb / "dim_customer.csv"))


def _recalc(path):
    if RECALC.exists():
        subprocess.run([sys.executable, str(RECALC), str(path), "90"], check=True, capture_output=True)
        return True
    if shutil.which("soffice"):
        tmp = path.parent / "recalc"
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(tmp), str(path)],
                       check=True, capture_output=True)
        shutil.move(tmp / path.name, path)
        return True
    return False


def test_excel_matches_python(built):
    out, res = built
    xlsx = out / "SharePlan_Cost_Model_and_Plan.xlsx"
    assert load_workbook(xlsx).sheetnames == [
        "README", "Assumptions", "Products", "Customers", "Cost Model", "Method Summary", "Dashboard",
        "Delivery Plan", "RAID", "Backlog", "Weekly Follow-up"]
    if not _recalc(xlsx):
        pytest.skip("LibreOffice not installed; formula values not checked")
    wb = load_workbook(xlsx, data_only=True)
    cm = wb["Cost Model"]
    m1 = res["month1"].set_index("customer_id")
    for r in range(2, 2 + len(m1)):
        cid = cm.cell(r, 1).value
        assert cm.cell(r, 6).value == m1.loc[cid, "route"]
        assert cm.cell(r, 17).value == pytest.approx(m1.loc[cid, "cost_per_customer_usd"], abs=0.02)
        assert cm.cell(r, 18).value == pytest.approx(m1.loc[cid, "file_delivery_cost_usd"], abs=0.02)
    dp = wb["Delivery Plan"]
    starts = [dp.cell(r, 7).value for r in range(5, 5 + len(plan.TASKS))]
    assert all(s is not None for s in starts)
