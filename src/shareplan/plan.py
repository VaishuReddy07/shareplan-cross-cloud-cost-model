"""Delivery plan, RAID log and backlog for the chosen option.

Chosen option (from the cost model): serve customers in the provider's region through zero-copy
sharing, and customers in other regions or clouds through one replica per product and target
region (listing auto-fulfilment), with prices that cover the replica cost.
Owners are teams, not named people; replace them with names in the workbook.
"""
from __future__ import annotations

PROJECT_START = "2027-01-11"  # a Monday

# id, workstream, task, owner, depends_on, working_days, status
TASKS = [
    ("D1", "Discovery", "Confirm each customer's cloud, region and product", "Product Management", "", 5, "Not started"),
    ("D2", "Discovery", "Approve sharing option and cost-based price floor", "Finance + Product", "D1", 3, "Not started"),
    ("L1", "Legal & privacy", "Update data sharing agreement for replicated data", "Legal", "D2", 10, "Not started"),
    ("L2", "Legal & privacy", "Data residency review for each target region", "Privacy Office (DPO)", "D1", 8, "Not started"),
    ("B1", "Build", "Enable listing auto-fulfilment for target regions", "Data Platform", "D2", 5, "Not started"),
    ("B2", "Build", "Publish one private listing per data product", "Data Platform", "B1", 5, "Not started"),
    ("B3", "Build", "Apply masking and row access policies to shared objects", "Data Governance", "B2", 4, "Not started"),
    ("B4", "Build", "Consumption dashboard: cost per customer and per method", "Analytics", "B1", 6, "Not started"),
    ("P1", "Pilot", "Pilot with one cross-region and one cross-cloud customer", "Customer Success", "B3", 10, "Not started"),
    ("P2", "Pilot", "Compare actual cost with the model; recalibrate rates", "Finance + Analytics", "P1", 3, "Not started"),
    ("R1", "Rollout", "Onboard remaining customers in two waves", "Customer Success", "P2", 15, "Not started"),
    ("R2", "Rollout", "Publish price list with cross-cloud tier", "Finance", "P2", 5, "Not started"),
    ("G1", "Go-live", "Go-live review and handover to run team", "Data Platform", "R1", 2, "Not started"),
]

# id, type, description, impact, likelihood, owner, mitigation, status
RAID = [
    ("R-01", "Risk", "Actual replication credits differ from the model", "Medium", "High", "Finance + Analytics",
     "Calibrate with REPLICATION_GROUP_USAGE_HISTORY after the pilot (P2)", "Open"),
    ("R-02", "Risk", "High refresh frequency (hourly or faster) makes small replicas cost more than file delivery",
     "Medium", "Medium", "Product Management", "Offer hourly as a paid option; default to 4-hourly outside the provider region", "Open"),
    ("R-03", "Risk", "Data residency rules block replication to some regions", "High", "Low", "Privacy Office (DPO)",
     "Residency review (L2) before enabling each region", "Open"),
    ("R-04", "Risk", "Egress pricing changes during rollout", "Low", "Medium", "Finance", "Re-run model quarterly; keep rates in one config file", "Open"),
    ("I-01", "Issue", "Two customers have not confirmed their Snowflake region", "Medium", "High", "Customer Success",
     "Chase in weekly follow-up; default to provider region until confirmed", "Open"),
    ("A-01", "Assumption", "One replica per product and target region serves all customers there", "Medium", "Low",
     "Data Platform", "Validated in pilot", "Open"),
    ("D-01", "Dependency", "Org-level admin rights to enable auto-fulfilment", "High", "Medium", "Data Platform",
     "Request ORGADMIN approval in week 1", "Open"),
]

# key, type, summary, epic, priority, points, sprint, status, team, acceptance criteria
BACKLOG = [
    ("SP-1", "Epic", "Cross-cloud data sharing", "", "High", None, "", "To Do", "Product Management", "All customers served by the agreed method"),
    ("SP-2", "Story", "As Finance I can see cost per customer per month", "SP-1", "High", 5, "Sprint 1", "To Do", "Analytics", "Dashboard shows cost per customer, per method and margin for the last 12 months"),
    ("SP-3", "Story", "As a provider I publish each product as a private listing", "SP-1", "High", 3, "Sprint 1", "To Do", "Data Platform", "3 listings live; target accounts can get them"),
    ("SP-4", "Task", "Enable auto-fulfilment for eu-west and us-east regions", "SP-1", "High", 2, "Sprint 1", "To Do", "Data Platform", "Replica created only when a consumer requests the listing"),
    ("SP-5", "Story", "As Data Governance I apply masking and row access policies to shared views", "SP-1", "High", 3, "Sprint 1", "To Do", "Data Governance", "Policies attached; check query returns zero violations"),
    ("SP-6", "Story", "As Finance I know the price floor for each region and product", "SP-1", "Medium", 2, "Sprint 1", "To Do", "Finance", "Floor = modelled cost per customer / (1 - target margin)"),
    ("SP-7", "Task", "Load ACCOUNT_USAGE cost views into the reporting schema", "SP-1", "Medium", 3, "Sprint 2", "To Do", "Analytics", "Views refresh daily; row counts reconcile with Snowsight cost page"),
    ("SP-8", "Story", "As Customer Success I onboard a pilot customer in another region", "SP-1", "High", 5, "Sprint 2", "To Do", "Customer Success", "Customer queries the listing; latency within agreed refresh interval"),
    ("SP-9", "Story", "As Customer Success I onboard a pilot customer on another cloud", "SP-1", "High", 5, "Sprint 2", "To Do", "Customer Success", "Customer queries the listing from Azure or GCP"),
    ("SP-10", "Task", "Recalibrate replication credits per TB from pilot actuals", "SP-1", "Medium", 2, "Sprint 3", "To Do", "Finance + Analytics", "Model error under 15% for pilot customers"),
    ("SP-11", "Story", "As Legal I have an agreement template covering replicated data", "SP-1", "Medium", 3, "Sprint 2", "To Do", "Legal", "Template approved by DPO"),
    ("SP-12", "Task", "Set refresh frequency per product and region", "SP-1", "Medium", 1, "Sprint 3", "To Do", "Data Platform", "Frequencies match the price list"),
    ("SP-13", "Story", "As Customer Success I onboard wave 1 customers", "SP-1", "Medium", 8, "Sprint 4", "To Do", "Customer Success", "All wave 1 customers live"),
    ("SP-14", "Story", "As Customer Success I onboard wave 2 customers", "SP-1", "Medium", 8, "Sprint 5", "To Do", "Customer Success", "All wave 2 customers live"),
    ("SP-15", "Task", "Cost alert when a replica exceeds its budget", "SP-1", "Low", 2, "Sprint 4", "To Do", "Analytics", "Alert sent when monthly cost > 120% of model"),
    ("SP-16", "Task", "Go-live review and run-book handover", "SP-1", "Medium", 2, "Sprint 5", "To Do", "Data Platform", "Run team signs off run-book"),
]

STATUSES = ["Not started", "In progress", "Blocked", "Done"]
RAID_STATUSES = ["Open", "Monitoring", "Closed"]
LEVELS = ["High", "Medium", "Low"]
