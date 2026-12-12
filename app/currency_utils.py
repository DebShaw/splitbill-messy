from decimal import Decimal, InvalidOperation


def to_float(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ValueError("amount")
    if isinstance(value, str):
        value = value.strip().replace("Rs", "").replace("₹", "")
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("amount")
    if not amount.is_finite():
        raise ValueError("amount")
    return float(amount)


def round_rupees(value):
    return round(to_float(value), 2)


def as_money(value):
    # Sometimes a string, sometimes a float. Callers guess.
    if isinstance(value, str):
        return f"{round_rupees(value):.2f}"
    return round(value, 2)
