"""Command line entry point.

  workforce-plan-check demo --out demo_data
  workforce-plan-check run --hr hr.csv --plan plan.csv --as-of 2026-07-01 --out outputs
"""
import argparse
import os
import sys

import pandas as pd

from .core import Settings, check, summarize
from .demo import AS_OF, synthetic_data


def write_outputs(issues, settings, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    issues.to_csv(os.path.join(out_dir, "workforce_issues.csv"), index=False)
    text = summarize(issues, settings)
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write(text)
    return text


def main(argv=None):
    p = argparse.ArgumentParser(prog="workforce-plan-check",
                                description="Compare the HR worker list with the planning personnel sheet.")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="write synthetic input files and run the check on them")
    d.add_argument("--out", default="demo_data")

    r = sub.add_parser("run", help="run the check on your files")
    r.add_argument("--hr", required=True, help="HR worker export (CSV)")
    r.add_argument("--plan", required=True, help="planning personnel sheet (CSV)")
    r.add_argument("--as-of", required=True, help="as-of date, YYYY-MM-DD")
    r.add_argument("--salary-tolerance", type=float, default=0.02)
    r.add_argument("--out", default="outputs")

    a = p.parse_args(argv)
    if a.cmd == "demo":
        hr, plan = synthetic_data()
        os.makedirs(a.out, exist_ok=True)
        hr.to_csv(os.path.join(a.out, "hr_workers.csv"), index=False)
        plan.to_csv(os.path.join(a.out, "plan_personnel.csv"), index=False)
        settings = Settings(as_of=AS_OF)
    else:
        hr = pd.read_csv(a.hr)
        plan = pd.read_csv(a.plan)
        settings = Settings(as_of=pd.Timestamp(a.as_of), salary_tolerance=a.salary_tolerance)
    try:
        issues = check(hr, plan, settings)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(write_outputs(issues, settings, os.path.join(a.out, "outputs") if a.cmd == "demo" else a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
