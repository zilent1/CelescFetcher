import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import List, Optional

from bs4 import BeautifulSoup, Tag

from .exceptions import ParseError
from .models import Bill, BillStatus, Flag, UC

PT_MONTHS = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4,
    "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9,
    "outubro": 10, "novembro": 11, "dezembro": 12,
}


def _clean(text: Optional[str]) -> str:
    if text is None:
        return ""
    return text.replace("\xa0", " ").strip()


def parse_money(text: str) -> Optional[Decimal]:
    s = _clean(text)
    s = s.replace("R$", "").replace(" ", "").strip()
    if not s:
        return None
    s = s.replace(".", "").replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_due_date(text: str) -> Optional[date]:
    s = _clean(text)
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", s)
    if not m:
        return None
    d, mo, y = (int(x) for x in m.groups())
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def parse_month_pt(text: str) -> Optional[int]:
    s = _clean(text).lower()
    return PT_MONTHS.get(s)


def parse_consumption(text: str) -> Optional[int]:
    s = _clean(text)
    m = re.search(r"(\d+)", s)
    return int(m.group(1)) if m else None


def parse_days(text: str) -> Optional[int]:
    s = _clean(text)
    m = re.search(r"(\d+)", s)
    return int(m.group(1)) if m else None


def parse_flag(span: Optional[Tag]) -> Flag:
    if span is None:
        return Flag.UNKNOWN
    classes = span.get("class") or []
    for c in classes:
        cl = c.lower()
        if cl in ("green", "yellow", "red"):
            return Flag(cl)
    return Flag.UNKNOWN


def parse_status(tag: Optional[Tag]) -> BillStatus:
    if tag is None:
        return BillStatus.UNKNOWN
    type_attr = (tag.get("type") or "").lower()
    text = _clean(tag.get_text()).lower()
    if type_attr == "warning" or "aberto" in text:
        return BillStatus.OPEN
    if type_attr == "success" or "paga" in text:
        return BillStatus.PAID
    return BillStatus.UNKNOWN


def _infer_year(due: Optional[date], month_num: Optional[int]) -> Optional[int]:
    if due is None or month_num is None:
        return due.year if due else None
    if due.month >= month_num:
        return due.year
    return due.year - 1


def _column_text(col: Tag, selector: str) -> Optional[str]:
    """Get the text of a sub-selector inside a column, ignoring the title label."""
    el = col.select_one(selector)
    if el is None:
        return None
    return _clean(el.get_text(" ", strip=True))


def _parse_row(row: Tag) -> Optional[Bill]:
    cols = row.select("div.columns-wrapper")
    if len(cols) < 6:
        return None

    # Column 0: month + due date
    month_col = cols[0]
    month_el = month_col.select_one(".month-selector .description ui-celesc-body-text")
    month_text = _clean(month_el.get_text(" ", strip=True)) if month_el else ""
    # The first body-text is the month name; the due-date is .due-date
    month_name = month_text
    # Be more precise: take first ui-celesc-body-text without .due-date class
    month_only = month_col.select_one(
        ".month-selector .description ui-celesc-body-text:not(.due-date)"
    )
    if month_only is not None:
        month_name = _clean(month_only.get_text(" ", strip=True))
    due_el = month_col.select_one(".due-date")
    due_date = parse_due_date(due_el.get_text(" ", strip=True)) if due_el else None
    month_num = parse_month_pt(month_name)

    # Column 1: amount
    amount_text = _column_text(cols[1], ".bill-amount ui-celesc-body-text")
    amount = parse_money(amount_text) if amount_text else None

    # Column 2: consumption + reading_source
    consumo_col = cols[2]
    consumo_main = consumo_col.select_one(".consumo .flex.flex-row ui-celesc-body-text")
    consumption = parse_consumption(consumo_main.get_text(" ", strip=True)) if consumo_main else None
    reading_source_el = consumo_col.select_one(".consumo > ui-celesc-body-text:nth-of-type(2)")
    if reading_source_el is None:
        # fallback: any ui-celesc-body-text after the kWh line
        all_body = consumo_col.select(".consumo ui-celesc-body-text")
        reading_source_el = all_body[-1] if len(all_body) >= 2 else None
    reading_source = _clean(reading_source_el.get_text(" ", strip=True)) if reading_source_el else None
    if reading_source == "":
        reading_source = None

    # Column 3: billed days
    days_text = _column_text(cols[3], ".diasFaturados ui-celesc-body-text")
    billed_days = parse_days(days_text) if days_text else None

    # Column 4: flag
    flag_span = cols[4].select_one("span.flag-image")
    flag = parse_flag(flag_span)

    # Column 5: status
    status_tag = cols[5].select_one("ui-celesc-tag")
    status = parse_status(status_tag)

    if not month_name:
        return None

    return Bill(
        reference_month=month_name,
        reference_month_num=month_num if month_num is not None else 0,
        reference_year=_infer_year(due_date, month_num),
        due_date=due_date,
        amount=amount,
        consumption_kwh=consumption,
        billed_days=billed_days,
        flag=flag,
        status=status,
        reading_source=reading_source,
    )


def parse_bill_table(html: str) -> List[Bill]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("celesc-bill-mode-table")
    if table is None:
        raise ParseError("celesc-bill-mode-table not found in page")
    rows = table.select("ui-celesc-table-row")
    bills: List[Bill] = []
    for row in rows:
        try:
            bill = _parse_row(row)
        except Exception:
            continue
        if bill is not None:
            bills.append(bill)
    return bills


def parse_uc_cards(html: str) -> List[UC]:
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select("ui-celesc-edit-item-card")
    ucs: List[UC] = []
    for card in cards:
        body_texts = card.select("ui-celesc-body-text")
        if len(body_texts) < 2:
            continue
        description = _clean(body_texts[0].get_text(" ", strip=True))
        uc_text = _clean(body_texts[1].get_text(" ", strip=True))
        m = re.search(r"\d+", uc_text)
        if not m:
            continue
        try:
            uc_number = int(m.group(0))
        except ValueError:
            continue
        ucs.append(UC(uc_number=uc_number, description=description))
    return ucs
