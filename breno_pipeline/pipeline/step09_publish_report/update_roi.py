"""Step 09: refresh only the 25-year return (step 08) in the website's site_data.json.

    python -m step09_publish_report.update_roi --name cep9

Replaces the "roi" block with data/roi/<name>_legal, <name>_legal_fee0 and <name>_wired (the same
folders export_site_data reads) and sets "roi_allocation_verified". Everything else in
site_data.json stays as it is, so the roof, sharing and money sections don't need their
long export command again.

roi_allocation_verified is true only when every run's option B uses the sharing its route allows:
legal = sourced fixed shares (step 07 fixed_shares.py), wired = the battery agent. The owner view
hides the investment tab when it is false.
"""
import argparse
import json
from pathlib import Path

from step09_publish_report.export_site_data import ROI_RUNS, roi_allocation_verified, roi_runs

SITE_DATA = Path(__file__).resolve().parents[2] / "website" / "data" / "site_data.json"


def update_roi(name, data_dir="data", site_data=SITE_DATA, roi_dirs=None):
    """-> (runs written, verified). Raises if no ROI folder is found, so a typo can't empty the section."""
    site_data = Path(site_data)
    roi = roi_runs(roi_dirs or [Path(data_dir) / "roi" / f"{name}_{k}" for k in ROI_RUNS], name)
    if not roi:
        raise SystemExit(f"no roi_summary.json in {data_dir}/roi/{name}_<run> for runs {ROI_RUNS}")
    data = json.loads(site_data.read_text(encoding="utf-8"))
    data["roi"] = roi
    data["roi_allocation_verified"] = roi_allocation_verified(roi)
    site_data.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return sorted(roi), data["roi_allocation_verified"]


def main():
    ap = argparse.ArgumentParser(description="Step 09: refresh the ROI block of the website's site_data.json")
    ap.add_argument("--name", required=True, help="case name, as in data/roi/<name>_legal")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--site-data", default=str(SITE_DATA))
    ap.add_argument("--roi-dir", action="append", default=[], help="step 08 output folder; repeat it")
    args = ap.parse_args()
    runs, ok = update_roi(args.name, args.data_dir, args.site_data, args.roi_dir)
    print(f"ROI runs {', '.join(runs)} -> {args.site_data}")
    print("Investment tab: " + ("shown (each route's sharing method checked)" if ok else
                                "HIDDEN: a run's sharing method does not match its route"))


if __name__ == "__main__":
    main()
