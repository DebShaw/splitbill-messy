import re
from decimal import Decimal

_MONEY_PATTERN = re.compile(r"^(?:0|[1-9]\d*)\.\d{2}$")


def parse_money(value):
    if not isinstance(value, str):
        raise ValueError("amount")
    text = value.strip()
    if not _MONEY_PATTERN.fullmatch(text):
        raise ValueError("amount")
    amount = Decimal(text)
    if not amount.is_finite() or amount <= 0:
        raise ValueError("amount")
    return amount


def to_float(value):
    return float(parse_money(value))


def round_rupees(value):
    amount = parse_money(str(value))
    return float(amount.quantize(Decimal("0.01")))


def as_money(value):
    if isinstance(value, str):
        return f"{round_rupees(value):.2f}"
    return round(value, 2)
