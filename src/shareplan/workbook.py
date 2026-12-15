"""Excel workbook: live cost model, method summary, dashboard, delivery plan, RAID, backlog,
weekly follow-up. Inputs are blue, formulas black, cross-sheet links green."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import plan
from .cost_model import GB_PER_TB, ROUTES, Pricing

F = "Arial"
INPUT, BODY, BOLD, LINK = Font(name=F, color="0000FF"), Font(name=F), Font(name=F, bold=True), Font(name=F, color="008000")
TITLE = Font(name=F, bold=True, size=14)
HEAD = Font(name=F, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="14304A")
KEY = PatternFill("solid", fgColor="FFFF00")
SIDE = Side(style="thin", color="BFBFBF")
BOX = Border(left=SIDE, right=SIDE, top=SIDE, bottom=SIDE)
WRAP = Alignment(wrap_text=True, vertical="top")
USD = '$#,##0.00;($#,##0.00);"-"'
USD0 = '$#,##0;($#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
DATE = "dd-mmm-yyyy"


def _header(ws, row, values, col=1):
    for i, v in enumerate(values):
        c = ws.cell(row=row, column=col + i, value=v)
        c.font, c.fill, c.border = HEAD, HEAD_FILL, BOX
        c.alignment = Alignment(wrap_text=True, vertical="center")


def _widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _box(ws, r1, r2, c2):
    for row in ws.iter_rows(min_row=r1, max_row=r2, max_col=c2):
        for c in row:
            c.border = BOX


def _chart_style(chart, title, y_title):
    chart.title = title
    chart.y_axis.title = y_title
    chart.roundedCorners = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.legend = None
    chart.title.overlay = False
    chart.y_axis.title.overlay = False
    chart.height, chart.width = 9, 18


# ---------------------------------------------------------------- inputs
ASSUMPTION_ROWS = [  # label, attribute/lambda, number format, note
    ("Provider cloud", lambda p: p.provider_cloud, None, "Where the source data lives"),
    ("Provider region", lambda p: p.provider_region, None, ""),
    ("Snowflake credit price (USD)", lambda p: p.credit_price, USD, "Contract rate"),
    ("Storage (USD per TB-month)", lambda p: p.storage_per_tb, USD, "Replica storage in the target region"),
    ("Replication credits per TB", lambda p: p.replication_credits_per_tb, "0.00", "Calibrate from REPLICATION_GROUP_USAGE_HISTORY"),
    ("Overhead credits per refresh", lambda p: p.refresh_overhead_credits, "0.000", "Fixed compute per replication refresh"),
    ("Initial load amortisation (months)", lambda p: p.amortisation_months, "0", ""),
    ("Transfer - same region (USD/TB)", lambda p: p.transfer["same_region"], USD, "Zero-copy share: no transfer"),
    ("Transfer - cross-region, same cloud (USD/TB)", lambda p: p.transfer["cross_region_same_cloud"], USD, "cf. AWS inter-region ~$0.02/GB"),
    ("Transfer - cross-cloud (USD/TB)", lambda p: p.transfer["cross_cloud"], USD, "cf. AWS internet egress ~$0.09/GB"),
    ("Transfer - file delivery to internet (USD/TB)", lambda p: p.transfer["internet_file_delivery"], USD, "Alternative: bucket file drops"),
    ("Egress Cost Optimizer saving", lambda p: p.eco_saving, PCT, "0% unless auto-fulfilment with ECO is used"),
    ("GB per TB", lambda p: GB_PER_TB, "0", "Unit conversion"),
]
A = {name: f"Assumptions!$B${3 + i}" for i, name in enumerate(
    ["cloud", "region", "credit", "storage", "repl", "overhead", "amort", "t_same", "t_region", "t_cloud",
     "t_file", "eco", "gb"])}


def _readme(wb):
    ws = wb.active
    ws.title = "README"
    lines = [
        ("SharePlan - cross-cloud sharing cost model and delivery plan", TITLE),
        ("", BODY),
        ("Sheets", BOLD),
        ("Assumptions - prices and rates (yellow = key assumptions to replace with contract rates)", BODY),
        ("Products, Customers - inputs (blue cells)", BODY),
        ("Cost Model - monthly cost per customer; one replica per product and target region is shared by its customers", BODY),
        ("Method Summary, Dashboard - cost and margin per sharing method", BODY),
        ("Delivery Plan - milestones with dependencies; dates calculate from the project start (working days)", BODY),
        ("RAID - risks, assumptions, issues, dependencies with owners", BODY),
        ("Backlog - Jira-style user stories and tasks", BODY),
        ("Weekly Follow-up - actions tracked each week (see legend on that sheet)", BODY),
        ("", BODY),
        ("Colour code: blue = input, black = formula, green = link to another sheet, yellow = key assumption.", BODY),
        ("All prices are planning assumptions; see the Sources note on the Assumptions sheet.", BODY),
    ]
    for r, (t, f) in enumerate(lines, start=1):
        ws.cell(row=r, column=1, value=t).font = f
    ws.column_dimensions["A"].width = 115


def _assumptions(wb, pricing: Pricing, sources: list[str]):
    ws = wb.create_sheet("Assumptions")
    ws["A1"] = "Assumptions"
    ws["A1"].font = TITLE
    _header(ws, 2, ["Assumption", "Value", "Note"])
    for i, (label, getter, fmt, note) in enumerate(ASSUMPTION_ROWS):
        r = 3 + i
        ws.cell(row=r, column=1, value=label).font = BODY
        c = ws.cell(row=r, column=2, value=getter(pricing))
        c.font = INPUT
        if fmt:
            c.number_format = fmt
        if 3 <= i <= 11:
            c.fill = KEY
        ws.cell(row=r, column=3, value=note).font = BODY
    _box(ws, 3, 2 + len(ASSUMPTION_ROWS), 3)
    r = 4 + len(ASSUMPTION_ROWS)
    ws.cell(row=r, column=1, value="Sources").font = BOLD
    for j, s in enumerate(sources, start=1):
        ws.cell(row=r + j, column=1, value=s).font = BODY
    _widths(ws, [46, 14, 60])


def _table(wb, name, df: pd.DataFrame, headers, formats):
    ws = wb.create_sheet(name)
    _header(ws, 1, headers)
    for r, row in enumerate(df.itertuples(index=False), start=2):
        for c, v in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=v.item() if hasattr(v, "item") else v)
            cell.font = INPUT
            if formats.get(c):
                cell.number_format = formats[c]
    _box(ws, 2, 1 + len(df), len(headers))
    _widths(ws, [14, 30, *([16] * (len(headers) - 2))])
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "B2"
    return ws


# ---------------------------------------------------------------- model
def _cost_model(wb, n):
    ws = wb.create_sheet("Cost Model")
    headers = ["Customer ID", "Customer", "Product", "Cloud", "Region", "Route", "Sharing method",
               "Customers on replica", "Size (TB)", "Monthly change", "Refreshes / month", "Transfer rate (USD/TB)",
               "Replica storage", "Transfer", "Replication compute", "Initial load (amortised)",
               "Cost per customer (USD/month)", "File delivery alternative", "Monthly fee", "Margin (USD)", "Margin %"]
    _header(ws, 1, headers)
    last = n + 1
    for r in range(2, last + 1):
        for col, src in zip("ABCDE", "ABCDE"):
            ws[f"{col}{r}"] = f"=Customers!{src}{r}"
            ws[f"{col}{r}"].font = LINK
        f = {
            "F": f'=IF(AND(D{r}={A["cloud"]},E{r}={A["region"]}),"same_region",IF(D{r}={A["cloud"]},"cross_region_same_cloud","cross_cloud"))',
            "G": f'=IF(F{r}="same_region","{ROUTES["same_region"]}",IF(F{r}="cross_region_same_cloud","{ROUTES["cross_region_same_cloud"]}","{ROUTES["cross_cloud"]}"))',
            "H": f"=COUNTIFS($C$2:$C${last},C{r},$D$2:$D${last},D{r},$E$2:$E${last},E{r})",
            "I": f"=INDEX(Products!$C$2:$C$50,MATCH(C{r},Products!$A$2:$A$50,0))/{A['gb']}",
            "J": f"=INDEX(Products!$D$2:$D$50,MATCH(C{r},Products!$A$2:$A$50,0))",
            "K": f"=INDEX(Products!$F$2:$F$50,MATCH(C{r},Products!$A$2:$A$50,0))",
            "L": f'=IF(F{r}="same_region",{A["t_same"]},IF(F{r}="cross_region_same_cloud",{A["t_region"]},{A["t_cloud"]})*(1-{A["eco"]}))',
            "M": f'=IF(F{r}="same_region",0,I{r}*{A["storage"]})/H{r}',
            "N": f'=IF(F{r}="same_region",0,I{r}*J{r}*L{r})/H{r}',
            "O": f'=IF(F{r}="same_region",0,(I{r}*J{r}*{A["repl"]}+K{r}*{A["overhead"]})*{A["credit"]})/H{r}',
            "P": f'=IF(F{r}="same_region",0,(I{r}*L{r}+I{r}*{A["repl"]}*{A["credit"]})/{A["amort"]})/H{r}',
            "Q": f"=SUM(M{r}:P{r})",
            "R": f"=(I{r}+I{r}*J{r})*{A['t_file']}+I{r}*{A['storage']}",
            "S": f"=Customers!F{r}",
            "T": f"=S{r}-Q{r}",
            "U": f"=IF(S{r}=0,0,T{r}/S{r})",
        }
        for col, formula in f.items():
            c = ws[f"{col}{r}"]
            c.value = formula
            c.font = LINK if col == "S" else (BOLD if col == "Q" else BODY)
        for col in "MNOPQRST":
            ws[f"{col}{r}"].number_format = USD
        ws[f"L{r}"].number_format = USD
        ws[f"I{r}"].number_format = "0.000"
        ws[f"J{r}"].number_format = PCT
        ws[f"U{r}"].number_format = PCT
    tr = last + 1
    ws[f"A{tr}"] = "Total"
    ws[f"A{tr}"].font = BOLD
    for col in "QRST":
        ws[f"{col}{tr}"] = f"=SUM({col}2:{col}{last})"
        ws[f"{col}{tr}"].font, ws[f"{col}{tr}"].number_format = BOLD, USD
    ws[f"U{tr}"] = f"=IF(S{tr}=0,0,T{tr}/S{tr})"
    ws[f"U{tr}"].font, ws[f"U{tr}"].number_format = BOLD, PCT
    _box(ws, 2, tr, len(headers))
    ws.conditional_formatting.add(f"U2:U{last}", ColorScaleRule(
        start_type="num", start_value=0.5, start_color="F8696B", mid_type="num", mid_value=0.8,
        mid_color="FFEB84", end_type="num", end_value=1, end_color="63BE7B"))
    ws.cell(row=tr + 2, column=1, value=(
        "Replicated routes: replica storage + monthly changed TB x transfer rate + replication credits "
        "(changed TB x credits/TB + refreshes x overhead) + first full copy spread over the amortisation period, "
        "all divided by the customers sharing that replica. Same-region customers read in place at no provider cost.")).font = BODY
    ws.row_dimensions[1].height = 45
    _widths(ws, [10, 24, 10, 8, 15, 22, 28, 10, 9, 9, 10, 11, 11, 10, 12, 12, 14, 13, 11, 11, 9])
    ws.freeze_panes = "C2"
    return last


def _method_summary(wb, last):
    ws = wb.create_sheet("Method Summary")
    ws["A1"] = "Cost and margin by sharing method (per month)"
    ws["A1"].font = TITLE
    _header(ws, 3, ["Sharing method", "Customers", "Total provider cost", "Avg cost per customer",
                    "Total fees", "Margin %", "File delivery alternative", "Saving vs files"])
    rng = f"'Cost Model'!$G$2:$G${last}"
    for i, method in enumerate(ROUTES.values()):
        r = 4 + i
        ws[f"A{r}"] = method
        ws[f"B{r}"] = f"=COUNTIF({rng},A{r})"
        ws[f"C{r}"] = f"=SUMIF({rng},A{r},'Cost Model'!$Q$2:$Q${last})"
        ws[f"D{r}"] = f"=IF(B{r}=0,0,C{r}/B{r})"
        ws[f"E{r}"] = f"=SUMIF({rng},A{r},'Cost Model'!$S$2:$S${last})"
        ws[f"F{r}"] = f"=IF(E{r}=0,0,(E{r}-C{r})/E{r})"
        ws[f"G{r}"] = f"=SUMIF({rng},A{r},'Cost Model'!$R$2:$R${last})"
        ws[f"H{r}"] = f"=G{r}-C{r}"
    tr = 4 + len(ROUTES)
    ws[f"A{tr}"] = "Total"
    for col in "BCEGH":
        ws[f"{col}{tr}"] = f"=SUM({col}4:{col}{tr - 1})"
    ws[f"D{tr}"] = f"=IF(B{tr}=0,0,C{tr}/B{tr})"
    ws[f"F{tr}"] = f"=IF(E{tr}=0,0,(E{tr}-C{tr})/E{tr})"
    for r in range(4, tr + 1):
        for col in "ABCDEFGH":
            ws[f"{col}{r}"].font = BOLD if r == tr else BODY
        for col in "CDEGH":
            ws[f"{col}{r}"].number_format = USD
        ws[f"F{r}"].number_format = PCT
    _box(ws, 4, tr, 8)
    ws[f"A{tr + 2}"] = ("Pricing rule of thumb: price floor for a customer = cost per customer / (1 - target margin). "
                        "Customers that are alone on a replica carry its whole cost.")
    ws[f"A{tr + 2}"].font = BODY
    _widths(ws, [32, 11, 18, 18, 13, 10, 20, 16])
    return tr


def _dashboard(wb, last, summary_last):
    ws = wb.create_sheet("Dashboard")
    ws["A1"] = "Consumption dashboard"
    ws["A1"].font = TITLE
    ws["A2"] = "Monthly provider cost of sharing, first month of the plan. Change inputs on the Assumptions, Products or Customers sheets."
    ws["A2"].font = BODY
    # KPI tiles (formulas)
    kpis = [("Total monthly cost", f"='Cost Model'!Q{last + 1}", USD0),
            ("Total monthly fees", f"='Cost Model'!S{last + 1}", USD0),
            ("Margin", f"='Cost Model'!U{last + 1}", PCT),
            ("Customers on replicas", f"=COUNTIF('Cost Model'!F2:F{last},\"<>same_region\")", "0")]
    for i, (label, formula, fmt) in enumerate(kpis):
        col = 1 + i * 3
        ws.cell(row=4, column=col, value=label).font = BOLD
        c = ws.cell(row=5, column=col, value=formula)
        c.font, c.number_format = Font(name=F, bold=True, size=16), fmt
    ms = wb["Method Summary"]
    c1 = BarChart()
    c1.type = "col"
    c1.add_data(Reference(ms, min_col=4, min_row=3, max_row=summary_last - 1), titles_from_data=True)
    c1.set_categories(Reference(ms, min_col=1, min_row=4, max_row=summary_last - 1))
    _chart_style(c1, "Average monthly cost per customer by sharing method (USD)", "USD")
    ws.add_chart(c1, "A7")
    cm = wb["Cost Model"]
    c2 = BarChart()
    c2.type = "bar"
    c2.add_data(Reference(cm, min_col=17, min_row=1, max_row=last), titles_from_data=True)
    c2.set_categories(Reference(cm, min_col=2, min_row=2, max_row=last))
    _chart_style(c2, "Monthly cost per customer (USD)", "USD")
    c2.x_axis.tickLblSkip = 1
    c2.height = 12
    ws.add_chart(c2, "A26")
    c3 = BarChart()
    c3.type = "col"
    c3.grouping = "clustered"
    c3.add_data(Reference(ms, min_col=3, min_row=3, max_row=summary_last - 1), titles_from_data=True)
    c3.add_data(Reference(ms, min_col=7, min_row=3, max_row=summary_last - 1), titles_from_data=True)
    c3.set_categories(Reference(ms, min_col=1, min_row=4, max_row=summary_last - 1))
    _chart_style(c3, "Sharing vs file delivery: total monthly cost (USD)", "USD")
    from openpyxl.chart.legend import Legend
    c3.legend = Legend()
    c3.legend.position = "b"
    c3.legend.overlay = False
    ws.add_chart(c3, "L7")
    for col in range(1, 13):
        ws.column_dimensions[get_column_letter(col)].width = 11


# ---------------------------------------------------------------- plan
def _status_validation(ws, rng, values):
    dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(rng)


def _delivery_plan(wb):
    ws = wb.create_sheet("Delivery Plan")
    ws["A1"] = "Delivery plan - hybrid sharing (zero-copy in region, one replica per product and target region)"
    ws["A1"].font = TITLE
    ws["A2"] = "Project start (Monday)"
    ws["A2"].font = BOLD
    ws["C2"] = date.fromisoformat(plan.PROJECT_START)
    ws["C2"].font, ws["C2"].number_format, ws["C2"].fill = INPUT, DATE, KEY
    _header(ws, 4, ["ID", "Workstream", "Milestone / task", "Owner", "Depends on", "Working days",
                    "Start", "End", "Status", "Notes"])
    first = 5
    for i, (tid, ws_name, task, owner, dep, days, status) in enumerate(plan.TASKS):
        r = first + i
        for col, v in zip("ABCDEF", [tid, ws_name, task, owner, dep, days]):
            ws[f"{col}{r}"] = v
            ws[f"{col}{r}"].font = INPUT if col in "DEF" else BODY
        ws[f"G{r}"] = f'=IF(E{r}="",$C$2,WORKDAY(INDEX($H${first}:$H$200,MATCH(E{r},$A${first}:$A$200,0)),1))'
        ws[f"H{r}"] = f"=WORKDAY(G{r},F{r}-1)"
        ws[f"G{r}"].number_format = ws[f"H{r}"].number_format = DATE
        ws[f"I{r}"] = status
        ws[f"I{r}"].font = INPUT
        ws[f"C{r}"].alignment = WRAP
    last = first + len(plan.TASKS) - 1
    _box(ws, first, last, 10)
    _status_validation(ws, f"I{first}:I{last + 30}", plan.STATUSES)
    for status, color in [("Done", "C6EFCE"), ("Blocked", "FFC7CE"), ("In progress", "FFEB9C")]:
        ws.conditional_formatting.add(f"I{first}:I{last + 30}", CellIsRule(
            operator="equal", formula=[f'"{status}"'], fill=PatternFill("solid", fgColor=color)))
    s = last + 2
    ws[f"A{s}"] = "Planned go-live"
    ws[f"A{s}"].font = BOLD
    ws[f"G{s}"] = f"=MAX(H{first}:H{last})"
    ws[f"G{s}"].number_format, ws[f"G{s}"].font = DATE, BOLD
    ws[f"A{s + 1}"] = "Tasks done"
    ws[f"A{s + 1}"].font = BOLD
    ws[f"G{s + 1}"] = f'=COUNTIF(I{first}:I{last},"Done")/COUNTA(A{first}:A{last})'
    ws[f"G{s + 1}"].number_format, ws[f"G{s + 1}"].font = PCT, BOLD
    ws[f"A{s + 3}"] = "Start dates follow the 'Depends on' task (next working day after it ends). Edit owners, durations and status (blue)."
    ws[f"A{s + 3}"].font = BODY
    _widths(ws, [6, 16, 52, 22, 10, 9, 13, 13, 13, 30])
    ws.freeze_panes = "D5"


def _raid(wb):
    ws = wb.create_sheet("RAID")
    _header(ws, 1, ["ID", "Type", "Description", "Impact", "Likelihood", "Score", "Owner", "Mitigation / next step", "Status"])
    for i, row in enumerate(plan.RAID):
        r = 2 + i
        rid, typ, desc, impact, likelihood, owner, mitigation, status = row
        for col, v in zip("ABCDEGHI", [rid, typ, desc, impact, likelihood, owner, mitigation, status]):
            ws[f"{col}{r}"] = v
            ws[f"{col}{r}"].font = INPUT if col in "DEGI" else BODY
            ws[f"{col}{r}"].alignment = WRAP
        ws[f"F{r}"] = f'=IFERROR(MATCH(D{r},{{"Low","Medium","High"}},0)*MATCH(E{r},{{"Low","Medium","High"}},0),"")'
        ws[f"F{r}"].font = BOLD
    last = 1 + len(plan.RAID)
    _box(ws, 2, last, 9)
    _status_validation(ws, f"D2:E{last + 30}", plan.LEVELS)
    _status_validation(ws, f"I2:I{last + 30}", plan.RAID_STATUSES)
    ws.conditional_formatting.add(f"F2:F{last + 30}", ColorScaleRule(
        start_type="num", start_value=1, start_color="C6EFCE", mid_type="num", mid_value=4,
        mid_color="FFEB9C", end_type="num", end_value=9, end_color="FFC7CE"))
    ws.cell(row=last + 2, column=1, value="Score = impact x likelihood (Low 1, Medium 2, High 3).").font = BODY
    _widths(ws, [7, 12, 50, 9, 11, 7, 20, 52, 11])
    ws.freeze_panes = "C2"


def _backlog(wb):
    ws = wb.create_sheet("Backlog")
    _header(ws, 1, ["Key", "Issue type", "Summary", "Epic link", "Priority", "Story points", "Sprint", "Status",
                    "Team", "Acceptance criteria"])
    for i, row in enumerate(plan.BACKLOG):
        r = 2 + i
        for c, v in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = BODY
            cell.alignment = WRAP
    last = 1 + len(plan.BACKLOG)
    _box(ws, 2, last, 10)
    _status_validation(ws, f"H2:H{last + 50}", ["To Do", "In Progress", "In Review", "Done"])
    ws.cell(row=last + 2, column=1, value="Total story points").font = BOLD
    ws.cell(row=last + 2, column=6, value=f"=SUM(F2:F{last})").font = BOLD
    ws.cell(row=last + 3, column=1, value="Points done").font = BOLD
    ws.cell(row=last + 3, column=6, value=f'=SUMIF(H2:H{last},"Done",F2:F{last})').font = BOLD
    _widths(ws, [8, 10, 52, 10, 9, 8, 10, 11, 20, 55])
    ws.freeze_panes = "C2"


def _weekly(wb):
    ws = wb.create_sheet("Weekly Follow-up")
    ws["A1"] = "Weekly follow-up"
    ws["A1"].font = TITLE
    ws["A2"] = ("How to use: add one row per action each week. Fill the blue columns; 'Days overdue' calculates. "
                "Link each action to a plan ID (e.g. B2) or backlog key (e.g. SP-5). Row 7 is an example - overwrite it.")
    ws["A2"].font = BODY
    ws["A4"], ws["C4"], ws["E4"], ws["G4"] = "Open", "Blocked", "Done", "Overdue"
    for c in ("A4", "C4", "E4", "G4"):
        ws[c].font = BOLD
    ws["B4"] = '=COUNTIFS(H7:H500,"<>Done",C7:C500,"<>")'
    ws["D4"] = '=COUNTIF(H7:H500,"Blocked")'
    ws["F4"] = '=COUNTIF(H7:H500,"Done")'
    ws["H4"] = '=COUNTIF(J7:J500,">0")'
    _header(ws, 6, ["Week of", "Linked ID", "Action", "Owner", "Raised", "Due", "Dependency / blocker",
                    "Status", "Update", "Days overdue"])
    example = [date.fromisoformat(plan.PROJECT_START), "D1", "Collect cloud and region for every customer",
               "Customer Success", date.fromisoformat(plan.PROJECT_START), date(2027, 1, 15),
               "Two customers have not answered (I-01)", "In progress", "16 of 18 confirmed"]
    for c, v in enumerate(example, start=1):
        cell = ws.cell(row=7, column=c, value=v)
        cell.font = INPUT
        if isinstance(v, date):
            cell.number_format = DATE
    for r in range(7, 101):
        ws[f"J{r}"] = f'=IF(OR(F{r}="",H{r}="Done"),0,MAX(0,TODAY()-F{r}))'
        ws[f"J{r}"].number_format = "0"
        for col in "AEF":
            ws[f"{col}{r}"].number_format = DATE
    _box(ws, 7, 30, 10)
    _status_validation(ws, "H7:H500", plan.STATUSES)
    ws.conditional_formatting.add("J7:J500", CellIsRule(operator="greaterThan", formula=["0"],
                                                         fill=PatternFill("solid", fgColor="FFC7CE")))
    _widths(ws, [13, 10, 44, 20, 13, 13, 34, 13, 34, 12])
    ws.freeze_panes = "A7"


def build_workbook(products: pd.DataFrame, customers: pd.DataFrame, pricing: Pricing,
                   sources: list[str], path: str | Path) -> Path:
    wb = Workbook()
    _readme(wb)
    _assumptions(wb, pricing, sources)
    _table(wb, "Products", products,
           ["Product ID", "Product", "Size (GB)", "Monthly change", "Monthly growth", "Refreshes / month"],
           {3: "#,##0", 4: PCT, 5: PCT, 6: "#,##0"})
    _table(wb, "Customers", customers,
           ["Customer ID", "Customer", "Product ID", "Consumer cloud", "Consumer region",
            "Monthly fee (USD)", "Consumer query credits / month"], {6: USD0, 7: "#,##0"})
    last = _cost_model(wb, len(customers))
    summary_last = _method_summary(wb, last)
    _dashboard(wb, last, summary_last)
    _delivery_plan(wb)
    _raid(wb)
    _backlog(wb)
    _weekly(wb)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
