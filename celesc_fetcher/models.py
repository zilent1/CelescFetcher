from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional


class BillStatus(Enum):
    OPEN = "open"
    PAID = "paid"
    UNKNOWN = "unknown"


class Flag(Enum):
    GREEN = "green"
    YELLOW = "yellow"
    RED = "red"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class UC:
    uc_number: int
    description: str


@dataclass(frozen=True)
class Bill:
    reference_month: str
    reference_month_num: int
    reference_year: Optional[int]
    due_date: Optional[date]
    amount: Optional[Decimal]
    consumption_kwh: Optional[int]
    billed_days: Optional[int]
    flag: Flag
    status: BillStatus
    reading_source: Optional[str]
