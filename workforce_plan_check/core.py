"""Compare the HR worker list with the planning personnel sheet.

Every check is plain pandas logic. Each issue gets a type, a severity,
a monthly cost impact and an action, so the list can be worked top down.
"""
from dataclasses import dataclass

import pandas as pd

HR_COLUMNS = ["Worker_ID", "Name", "Cost_Center", "Status", "Annual_Salary", "Hire_Date", "Term_Date"]
PLAN_COLUMNS = ["Worker_ID", "Name", "Cost_Center", "Annual_Salary", "Start_Date", "Type"]
ISSUE_COLUMNS = ["Issue_Type", "Severity", "Worker_ID", "Name", "Cost_Center",
                 "Detail", "Monthly_Cost_Impact", "Action"]

SEVERITY = {
    "Missing new hire": "High",
    "Leaver still in plan": "High",
    "Not found in HR": "High",
    "Duplicate in plan": "High",
    "Salary out of date": "Medium",
    "FTE mismatch": "Medium",
    "TBH start date passed": "Medium",
    "Cost center transfer": "Low",
}
SEVERITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


@dataclass
class Settings:
    as_of: pd.Timestamp
    salary_tolerance: float = 0.02
    fte_tolerance: float = 0.01


def validate(df, columns, label):
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValueError(f"{label} file is missing columns: {', '.join(missing)}")


def prepare(hr, plan):
    """Validate columns and normalise types. Returns copies."""
    validate(hr, HR_COLUMNS, "HR")
    validate(plan, PLAN_COLUMNS, "Plan")
    hr = hr.copy()
    plan = plan.copy()
    for df in (hr, plan):
        df["Worker_ID"] = df["Worker_ID"].astype(str).str.strip()
        df["Annual_Salary"] = pd.to_numeric(df["Annual_Salary"], errors="coerce").fillna(0.0)
        if "FTE" not in df.columns:
            df["FTE"] = 1.0
        df["FTE"] = pd.to_numeric(df["FTE"], errors="coerce").fillna(1.0)
    hr["Status"] = hr["Status"].astype(str).str.strip().str.title()
    hr["Hire_Date"] = pd.to_datetime(hr["Hire_Date"], errors="coerce")
    hr["Term_Date"] = pd.to_datetime(hr["Term_Date"], errors="coerce")
    plan["Start_Date"] = pd.to_datetime(plan["Start_Date"], errors="coerce")
    plan["Type"] = plan["Type"].astype(str).str.strip().str.upper().map(
        lambda t: "TBH" if t == "TBH" else "Existing")
    return hr, plan


def _issue(kind, worker_id, name, cost_center, detail, impact, action):
    return [kind, SEVERITY[kind], worker_id, name, cost_center, detail, impact, action]


def check(hr, plan, settings):
    """Return a DataFrame of issues, highest severity and impact first."""
    hr, plan = prepare(hr, plan)
    rows = []

    existing = plan[plan["Type"] == "Existing"]
    dup_mask = existing.duplicated("Worker_ID", keep="first")
    for _, r in existing[dup_mask].iterrows():
        rows.append(_issue("Duplicate in plan", r.Worker_ID, r.Name, r.Cost_Center,
                           "Worker appears more than once in the plan",
                           -r.Annual_Salary * r.FTE / 12, "Remove the extra row"))
    existing = existing[~dup_mask]

    m = hr.merge(existing, on="Worker_ID", how="outer", suffixes=("_HR", "_Plan"), indicator=True)
    active = m["Status"] == "Active"
    terminated = m["Status"] == "Terminated"

    for _, r in m[(m["_merge"] == "left_only") & active].iterrows():
        rows.append(_issue("Missing new hire", r.Worker_ID, r.Name_HR, r.Cost_Center_HR,
                           f"Active in HR since {r.Hire_Date:%Y-%m-%d}, missing from plan",
                           r.Annual_Salary_HR * r.FTE_HR / 12, "Add the worker to the plan"))

    for _, r in m[(m["_merge"] == "both") & terminated].iterrows():
        when = f"{r.Term_Date:%Y-%m-%d}" if pd.notna(r.Term_Date) else "date unknown"
        rows.append(_issue("Leaver still in plan", r.Worker_ID, r.Name_Plan, r.Cost_Center_Plan,
                           f"Terminated {when}, still in plan",
                           -r.Annual_Salary_Plan * r.FTE_Plan / 12, "Remove or end-date the worker"))

    for _, r in m[m["_merge"] == "right_only"].iterrows():
        rows.append(_issue("Not found in HR", r.Worker_ID, r.Name_Plan, r.Cost_Center_Plan,
                           "In plan as an existing worker, not in the HR file",
                           -r.Annual_Salary_Plan * r.FTE_Plan / 12, "Check the worker ID or remove"))

    both = m[(m["_merge"] == "both") & active]
    base = both["Annual_Salary_Plan"].where(both["Annual_Salary_Plan"] != 0)
    drift = (both["Annual_Salary_HR"] - both["Annual_Salary_Plan"]) / base
    for _, r in both[drift.abs() > settings.salary_tolerance].iterrows():
        rows.append(_issue("Salary out of date", r.Worker_ID, r.Name_Plan, r.Cost_Center_Plan,
                           f"HR {r.Annual_Salary_HR:,.0f} vs plan {r.Annual_Salary_Plan:,.0f}",
                           (r.Annual_Salary_HR - r.Annual_Salary_Plan) * r.FTE_Plan / 12,
                           "Reload salary from HR"))

    for _, r in both[(both["FTE_HR"] - both["FTE_Plan"]).abs() > settings.fte_tolerance].iterrows():
        rows.append(_issue("FTE mismatch", r.Worker_ID, r.Name_Plan, r.Cost_Center_Plan,
                           f"HR FTE {r.FTE_HR:g} vs plan FTE {r.FTE_Plan:g}",
                           r.Annual_Salary_Plan * (r.FTE_HR - r.FTE_Plan) / 12, "Update FTE in the plan"))

    moved = both[both["Cost_Center_HR"].astype(str) != both["Cost_Center_Plan"].astype(str)]
    for _, r in moved.iterrows():
        rows.append(_issue("Cost center transfer", r.Worker_ID, r.Name_Plan, r.Cost_Center_Plan,
                           f"HR cost center is {r.Cost_Center_HR}", 0.0,
                           "Move the worker to the new cost center"))

    tbh = plan[(plan["Type"] == "TBH") & (plan["Start_Date"] < settings.as_of)]
    for _, r in tbh.iterrows():
        rows.append(_issue("TBH start date passed", r.Worker_ID, r.Name, r.Cost_Center,
                           f"Start date {r.Start_Date:%Y-%m-%d} is before {settings.as_of:%Y-%m-%d}",
                           -r.Annual_Salary * r.FTE / 12, "Confirm the hire or move the start date"))

    out = pd.DataFrame(rows, columns=ISSUE_COLUMNS)
    if out.empty:
        return out
    out["Monthly_Cost_Impact"] = out["Monthly_Cost_Impact"].astype(float).round(0)
    out["_sev"] = out["Severity"].map(SEVERITY_ORDER)
    out["_abs"] = out["Monthly_Cost_Impact"].abs()
    out = out.sort_values(["_sev", "_abs"], ascending=[True, False]).drop(columns=["_sev", "_abs"])
    return out.reset_index(drop=True)


def summarize(issues, settings):
    """Markdown summary. Every number comes from the issues table."""
    lines = ["# Workforce plan check", "",
             f"As of {settings.as_of:%Y-%m-%d}.", ""]
    if issues.empty:
        lines.append("No issues found. The plan matches HR.")
        return "\n".join(lines) + "\n"
    net = issues["Monthly_Cost_Impact"].sum()
    lines += [f"Issues found: {len(issues)}. Net monthly cost impact: {net:,.0f}.", "",
              "| Issue type | Severity | Workers | Monthly impact |", "|---|---|---|---|"]
    grouped = issues.groupby(["Issue_Type", "Severity"], sort=False).agg(
        Workers=("Worker_ID", "count"), Impact=("Monthly_Cost_Impact", "sum"))
    for (kind, sev), r in grouped.iterrows():
        lines.append(f"| {kind} | {sev} | {int(r.Workers)} | {r.Impact:,.0f} |")
    lines += ["", "A positive impact means the plan is understated. A negative impact means it is overstated."]
    return "\n".join(lines) + "\n"
