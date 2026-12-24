import pandas as pd
import pytest

from workforce_plan_check.cli import main
from workforce_plan_check.core import Settings, check, summarize
from workforce_plan_check.demo import AS_OF, PLANTED, synthetic_data


def test_finds_every_planted_issue():
    hr, plan = synthetic_data()
    issues = check(hr, plan, Settings(as_of=AS_OF))
    counts = issues["Issue_Type"].value_counts().to_dict()
    assert counts == PLANTED


def test_clean_files_have_no_issues():
    hr = pd.DataFrame({"Worker_ID": ["W1"], "Name": ["A"], "Cost_Center": ["CC1"], "Status": ["Active"],
                       "Annual_Salary": [1200000], "Hire_Date": ["2024-01-01"], "Term_Date": [None]})
    plan = pd.DataFrame({"Worker_ID": ["W1"], "Name": ["A"], "Cost_Center": ["CC1"], "Annual_Salary": [1200000],
                         "Start_Date": ["2024-01-01"], "Type": ["Existing"]})
    issues = check(hr, plan, Settings(as_of=pd.Timestamp("2026-01-01")))
    assert issues.empty
    assert "No issues found" in summarize(issues, Settings(as_of=pd.Timestamp("2026-01-01")))


def test_monthly_impact_for_missing_hire():
    hr = pd.DataFrame({"Worker_ID": ["W1"], "Name": ["A"], "Cost_Center": ["CC1"], "Status": ["Active"],
                       "Annual_Salary": [1200000], "Hire_Date": ["2026-06-01"], "Term_Date": [None]})
    plan = pd.DataFrame(columns=["Worker_ID", "Name", "Cost_Center", "Annual_Salary", "Start_Date", "Type"])
    issues = check(hr, plan, Settings(as_of=pd.Timestamp("2026-07-01")))
    assert issues.loc[0, "Issue_Type"] == "Missing new hire"
    assert issues.loc[0, "Monthly_Cost_Impact"] == 100000


def test_salary_within_tolerance_is_not_flagged():
    hr = pd.DataFrame({"Worker_ID": ["W1"], "Name": ["A"], "Cost_Center": ["CC1"], "Status": ["Active"],
                       "Annual_Salary": [1010000], "Hire_Date": ["2024-01-01"], "Term_Date": [None]})
    plan = pd.DataFrame({"Worker_ID": ["W1"], "Name": ["A"], "Cost_Center": ["CC1"], "Annual_Salary": [1000000],
                         "Start_Date": ["2024-01-01"], "Type": ["Existing"]})
    assert check(hr, plan, Settings(as_of=pd.Timestamp("2026-01-01"))).empty


def test_missing_column_is_reported():
    hr, plan = synthetic_data()
    with pytest.raises(ValueError, match="Annual_Salary"):
        check(hr.drop(columns=["Annual_Salary"]), plan, Settings(as_of=AS_OF))


def test_cli_demo_and_run(tmp_path):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    out = tmp_path / "run"
    assert main(["run", "--hr", str(tmp_path / "hr_workers.csv"), "--plan", str(tmp_path / "plan_personnel.csv"),
                 "--as-of", "2026-07-01", "--out", str(out)]) == 0
    issues = pd.read_csv(out / "workforce_issues.csv")
    assert len(issues) == sum(PLANTED.values())
    assert (out / "summary.md").exists()
