# Workforce Plan Check

The personnel plan drifts from the HR system. New hires are missing, leavers stay in the plan, salaries and FTEs go out of date, and to-be-hired roles keep start dates that already passed. Nobody sees it until the forecast is wrong.

Workforce Plan Check compares the HR worker list with the planning personnel sheet and gives one action list, sorted by severity and monthly cost impact.

## What it checks

| Issue | Severity | What it means |
|---|---|---|
| Missing new hire | High | Active in HR, not in the plan |
| Leaver still in plan | High | Terminated in HR, still planned |
| Not found in HR | High | Planned as an existing worker, no HR record |
| Duplicate in plan | High | Same worker ID twice in the plan |
| Salary out of date | Medium | HR and plan salary differ by more than the tolerance (2% default) |
| FTE mismatch | Medium | HR and plan FTE differ |
| TBH start date passed | Medium | Open role with a start date before the as-of date |
| Cost center transfer | Low | Worker sits in a different cost center in HR |

Each issue has a monthly cost impact. Positive means the plan is understated, negative means it is overstated.

## Install

```
pip install -e .
```

## Run the demo

```
workforce-plan-check demo --out demo_data
```

This writes synthetic `hr_workers.csv` and `plan_personnel.csv` and runs the check on them.

## Demo output

`docs/demo` holds the output of `workforce-plan-check demo --out docs/demo`: the synthetic input files, the reports, and `demo_output.txt` with what the command prints. All names and numbers are invented.

## Run on your files

```
workforce-plan-check run --hr hr_workers.csv --plan plan_personnel.csv --as-of 2026-07-01 --out outputs
```

HR columns: `Worker_ID, Name, Cost_Center, Status, Annual_Salary, Hire_Date, Term_Date` and optional `FTE`.

Plan columns: `Worker_ID, Name, Cost_Center, Annual_Salary, Start_Date, Type` (`Existing` or `TBH`) and optional `FTE`.

Output:

- `workforce_issues.csv`: one row per issue with type, severity, detail, monthly impact and action
- `summary.md`: counts and impact by issue type

## Known limits

- Works on two CSV extracts: the HR worker list and the plan personnel sheet.
- Monthly cost impact uses salary / 12 x FTE. Benefits and taxes are not included.
- Worker IDs must match between the two files.

## Tests

```
pip install -r requirements-dev.txt
python -m pytest -q
```

## Notes

- Demo data is synthetic.
- Workday and Adaptive Planning are trademarks of Workday, Inc. This project is not affiliated with Workday.

## License

Copyright (c) 2026 Krishna Singh. All rights reserved.

You may read this code and run it for your own learning and evaluation. You may not redistribute it, sell it or reuse it in other software without written permission. See [LICENSE](LICENSE).
