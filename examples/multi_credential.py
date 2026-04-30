"""Manual smoke test for the config-driven flow.

Usage:
    conda activate CelescFetcher
    python examples/multi_credential.py 12345678
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from celesc_fetcher import BillStatus, CelescFetcher


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("uc", type=int, help="UC number to fetch")
    p.add_argument("--config", default="celesc_config.yaml")
    p.add_argument("--headed", action="store_true")
    args = p.parse_args()

    cf = CelescFetcher.from_config(args.config, headless=not args.headed)
    print("Known UCs before fetch:", cf.list_known_ucs())

    bills = cf.get_bills(uc=args.uc)
    print(f"Fetched {len(bills)} bills for UC {args.uc}")
    for b in bills[:5]:
        mark = "*" if b.status == BillStatus.OPEN else " "
        year = b.reference_year if b.reference_year is not None else "????"
        amount = f"R$ {b.amount}" if b.amount is not None else "R$ ?"
        print(f" {mark} {b.reference_month} {year}  {amount}  {b.consumption_kwh} kWh  {b.status.value}")

    print("Known UCs after fetch:", cf.list_known_ucs())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
