"""Manual smoke test for CelescFetcher.

Usage:
    conda activate CelescFetcher
    python examples/fetch_bills.py            # headless
    python examples/fetch_bills.py --headed   # visible browser
"""
import argparse
import sys
from pathlib import Path
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from celesc_fetcher import BillStatus, CelescFetcher


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--username")
    p.add_argument("--password")
    p.add_argument("--headed", action="store_true", help="show browser window")
    p.add_argument("--uc", type=int, default=None, help="UC number to fetch (default: first)")
    args = p.parse_args()

    with CelescFetcher(headless=not args.headed) as cf:
        print(f"[1/3] Logging in as {args.username} ...")
        cf.login(args.username, args.password)

        print("[2/3] Listing UCs ...")
        ucs = cf.list_ucs()
        for u in ucs:
            print(f"   - {u.uc_number}: {u.description}")
        if not ucs:
            print("No UCs found.")
            return 1

        target = args.uc if args.uc is not None else ucs[0].uc_number
        print(f"[3/3] Fetching bills for UC {target} ...")
        bills = cf.get_bills(uc=target)
        print(f"Got {len(bills)} bills:")
        for b in bills:
            mark = "*" if b.status == BillStatus.OPEN else " "
            year = b.reference_year if b.reference_year is not None else "????"
            amount = f"R$ {b.amount}" if b.amount is not None else "R$ ?"
            due = b.due_date.strftime("%d/%m/%Y") if b.due_date else "??/??/????"
            print(
                f" {mark} {b.reference_month:>10} {year}  "
                f"{amount:>10}  {b.consumption_kwh} kWh  "
                f"{b.billed_days}d  flag={b.flag.value}  status={b.status.value}  due={due}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
