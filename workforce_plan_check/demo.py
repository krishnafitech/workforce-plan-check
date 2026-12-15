"""Synthetic HR and plan files with known, planted differences."""
import numpy as np
import pandas as pd

COST_CENTERS = ["CC100 Sales", "CC200 Engineering", "CC300 Finance", "CC400 Operations", "CC500 Support"]
AS_OF = pd.Timestamp("2026-07-01")

PLANTED = {
    "Missing new hire": 6,
    "Leaver still in plan": 5,
    "Not found in HR": 2,
    "Duplicate in plan": 2,
    "Salary out of date": 10,
    "FTE mismatch": 3,
    "Cost center transfer": 4,
    "TBH start date passed": 4,
}


def synthetic_data(seed=5, n=240):
    rng = np.random.default_rng(seed)
    hr = pd.DataFrame({
        "Worker_ID": [f"W{1000 + i}" for i in range(n)],
        "Name": [f"Worker {i}" for i in range(n)],
        "Cost_Center": rng.choice(COST_CENTERS, n),
        "Status": "Active",
        "Annual_Salary": np.round(rng.normal(1_800_000, 400_000, n).clip(600_000), -3),
        "Hire_Date": pd.Timestamp("2020-01-01") + pd.to_timedelta(rng.integers(0, 2000, n), "D"),
        "Term_Date": pd.NaT,
        "FTE": 1.0,
    })
    plan = hr[["Worker_ID", "Name", "Cost_Center", "Annual_Salary", "FTE"]].copy()
    plan["Start_Date"] = hr["Hire_Date"]
    plan["Type"] = "Existing"

    idx = rng.permutation(n)
    take = iter(np.split(idx, np.cumsum([6, 5, 2, 10, 3, 4, 2]))[:-1])

    new = next(take)
    hr.loc[new, "Hire_Date"] = pd.Timestamp("2026-06-15")
    plan = plan.drop(new)

    leavers = next(take)
    hr.loc[leavers, "Status"] = "Terminated"
    hr.loc[leavers, "Term_Date"] = pd.Timestamp("2026-05-31")

    gone = next(take)
    hr = hr.drop(gone)

    merit = next(take)
    hr.loc[merit, "Annual_Salary"] = (hr.loc[merit, "Annual_Salary"] * 1.08).round(-3)

    part_time = next(take)
    hr.loc[part_time, "FTE"] = 0.5

    moved = next(take)
    hr.loc[moved, "Cost_Center"] = "CC900 Shared Services"

    dupes = next(take)
    plan = pd.concat([plan, plan.loc[dupes]], ignore_index=True)

    tbh = pd.DataFrame({
        "Worker_ID": [f"TBH{i}" for i in range(8)],
        "Name": "Open role",
        "Cost_Center": rng.choice(COST_CENTERS, 8),
        "Annual_Salary": 2_000_000.0,
        "FTE": 1.0,
        "Start_Date": pd.to_datetime(["2026-03-01", "2026-04-01", "2026-05-01", "2026-06-01",
                                      "2026-08-01", "2026-09-01", "2026-10-01", "2026-11-01"]),
        "Type": "TBH",
    })
    plan = pd.concat([plan, tbh], ignore_index=True)
    return hr.reset_index(drop=True), plan
