from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from celesc_fetcher.models import BillStatus, Flag
from celesc_fetcher.parsers import (
    parse_bill_table,
    parse_consumption,
    parse_days,
    parse_due_date,
    parse_money,
    parse_month_pt,
)

FIXTURE = Path(__file__).parent / "fixtures" / "bill_table.html"


def test_parse_money_basic():
    assert parse_money("R$ 233,14") == Decimal("233.14")
    assert parse_money("R$\xa0233,14") == Decimal("233.14")
    assert parse_money("R$ 1.234,56") == Decimal("1234.56")
    assert parse_money("") is None


def test_parse_due_date():
    assert parse_due_date("Vencimento: 14/05/2026") == date(2026, 5, 14)
    assert parse_due_date(" 14/05/2026 ") == date(2026, 5, 14)
    assert parse_due_date("no date") is None


def test_parse_month_pt():
    assert parse_month_pt("Abril") == 4
    assert parse_month_pt("Janeiro") == 1
    assert parse_month_pt("Dezembro") == 12
    assert parse_month_pt("Março") == 3
    assert parse_month_pt("Marco") == 3
    assert parse_month_pt("xx") is None


def test_parse_consumption():
    assert parse_consumption("242 kWh") == 242
    assert parse_consumption("0 kWh") == 0
    assert parse_consumption("none") is None


def test_parse_days():
    assert parse_days("032") == 32
    assert parse_days(" 029 ") == 29


@pytest.fixture(scope="module")
def bills():
    html = FIXTURE.read_text(encoding="utf-8")
    return parse_bill_table(html)


def test_parse_bill_table_count(bills):
    # The fixture from plan.md contains 40 ui-celesc-table-row entries
    assert len(bills) == 40


def test_first_bill_is_open_abril_2026(bills):
    b = bills[0]
    assert b.reference_month == "Abril"
    assert b.reference_month_num == 4
    assert b.reference_year == 2026
    assert b.due_date == date(2026, 5, 14)
    assert b.amount == Decimal("233.14")
    assert b.consumption_kwh == 242
    assert b.billed_days == 32
    assert b.flag == Flag.GREEN
    assert b.status == BillStatus.OPEN
    assert b.reading_source == "Leitura através empresa - SAP"


def test_second_bill_is_paid_marco_2026(bills):
    b = bills[1]
    assert b.reference_month == "Março"
    assert b.reference_month_num == 3
    assert b.reference_year == 2026
    assert b.due_date == date(2026, 4, 14)
    assert b.amount == Decimal("228.25")
    assert b.consumption_kwh == 236
    assert b.billed_days == 29
    assert b.flag == Flag.GREEN
    assert b.status == BillStatus.PAID


def test_bill_with_red_flag_dezembro(bills):
    # Dezembro 2025: flag red, R$ 285,62
    deze = next(b for b in bills if b.reference_month == "Dezembro" and b.reference_year == 2025)
    assert deze.amount == Decimal("285.62")
    assert deze.consumption_kwh == 280
    assert deze.flag == Flag.RED
    assert deze.status == BillStatus.PAID


def test_year_inference_january_due_in_february(bills):
    # Janeiro with Vencimento 18/02/2026 -> reference_year=2026
    jan = next(
        b for b in bills if b.reference_month == "Janeiro" and b.due_date == date(2026, 2, 18)
    )
    assert jan.reference_year == 2026


def test_only_open_bill_is_first(bills):
    open_bills = [b for b in bills if b.status == BillStatus.OPEN]
    assert len(open_bills) == 1
    assert open_bills[0].reference_month == "Abril"
    assert open_bills[0].reference_year == 2026


def test_all_bills_have_known_status(bills):
    for b in bills:
        assert b.status in (BillStatus.OPEN, BillStatus.PAID)


def test_all_bills_have_amount_and_due_date(bills):
    for b in bills:
        assert b.amount is not None
        assert b.due_date is not None
        assert b.consumption_kwh is not None
        assert b.billed_days is not None
