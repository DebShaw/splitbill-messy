from decimal import Decimal, InvalidOperation


def _amount_in_paise(value):
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("amount") from None
    cents = amount * 100
    if not amount.is_finite() or amount <= 0 or cents != cents.to_integral_value():
        raise ValueError("amount")
    return int(cents)


def _rupee_shares(amount_paise, participants):
    whole_rupees, cents = divmod(amount_paise, 100)
    base, remainder = divmod(whole_rupees, len(participants))

    shares = []
    for index, person in enumerate(participants):
        share_paise = base * 100
        if index < remainder:
            share_paise += 100
        if index == 0:
            share_paise += cents
        shares.append((person, share_paise))
    return shares


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        amount_paise = _amount_in_paise(expense["amount"])
        participants = expense["participants"] or list(members)
        balances[expense["payer"]] += amount_paise
        for person, share_paise in _rupee_shares(amount_paise, participants):
            balances[person] -= share_paise
    return balances


def _money(paise):
    rupees, cents = divmod(paise, 100)
    return f"{rupees}.{cents:02d}"


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [
        (-balances[name], name)
        for name in members
        if balances[name] < 0
    ]
    creditors = [
        (balances[name], name)
        for name in members
        if balances[name] > 0
    ]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        transfers.append({"from": debtor, "to": creditor, "amount": _money(paid)})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed == 0:
            i += 1
        if due == 0:
            j += 1
    return transfers
