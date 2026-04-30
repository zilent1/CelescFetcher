# CelescFetcher

Python library that scrapes the Celesc customer portal (`conecte.celesc.com.br`) and returns the bill history for a given Unidade Consumidora (UC), using `undetected-chromedriver`.

## Setup

```bash
pip install -r requirements.txt
```

## Usage

```python
from celesc_fetcher import BillStatus, CelescFetcher

with CelescFetcher(headless=True) as cf:
    cf.login("user@example.com", "password")

    ucs = cf.list_ucs()
    print(ucs)
    # [UC(uc_number=12345678, description="..."), ...]

    bills = cf.get_bills(uc=ucs[0].uc_number)
    for b in bills:
        print(b.reference_month, b.reference_year, b.amount, b.status.value)

    open_bills = [b for b in bills if b.status == BillStatus.OPEN]
```

`CelescFetcher` accepts:
- `headless` (default `True`)
- `timeout` (default `30` seconds for Selenium waits)
- `chrome_version` (default `147`)

## Models

- `UC(uc_number: int, description: str)`
- `Bill(reference_month, reference_month_num, reference_year, due_date, amount, consumption_kwh, billed_days, flag, status, reading_source)`
- `BillStatus`: `OPEN | PAID | UNKNOWN`
- `Flag`: `GREEN | YELLOW | RED | UNKNOWN`

## Config-driven mode (multiple credentials)

Store every credential you own in a YAML file; ask for any UC and the library figures out which credential to log in with.

```yaml
# celesc_config.yaml
credentials:
  - name: cred01
    username: cred01@gmail.com
    password: "12345678"
    ucs: []   # may be omitted or [] when unknown

  - username: another@example.com
    password: "..."
    # no `ucs:` key -> treated as unpopulated, eligible for discovery

defaults:                      # optional
  headless: true
  timeout: 30
  chrome_version: 147
```

```python
from celesc_fetcher import CelescFetcher

cf = CelescFetcher.from_config("celesc_config.yaml")

bills = cf.get_bills(uc=4836570)
# 1. If any credential's `ucs` list contains 4836570, login with that credential and fetch.
# 2. Otherwise, walk through credentials with empty/missing `ucs`, login, populate (and
#    save back to disk) their UC list, and try again.
# 3. Stop as soon as the UC is found, or raise UCNotFoundError after exhausting
#    unpopulated credentials.

print(cf.list_known_ucs())          # {label: [uc, ...], ...} — read-only view
cf.refresh_credential("cred01")     # re-login and re-discover UCs for one credential
```

A fresh Chrome instance is used per credential probe (no logout flow). The YAML file is rewritten atomically (temp file + rename) every time a credential's UC list is updated, so an interrupted run still leaves progress on disk.

> **Security warning:** passwords are stored in plaintext. `chmod 600 celesc_config.yaml` and keep it out of source control. Comments and key order are not preserved across saves.

## Verification

```bash
pytest tests/ -v
```

End-to-end smoke test (uses real credentials, opens real Chrome):

```bash
python examples/fetch_bills.py --headed   # first run, visible window
python examples/fetch_bills.py            # headless
```
