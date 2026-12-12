"""Post each expense into a journal and net the balances."""

from app.currency_utils import parse_money


class _Journal:
    def __init__(self) -> None:
        self.entries: list[tuple[str, int]] = []
        self.rupees: dict[str, int] = {}
        self.dust: dict[str, int] = {}
        self.remainder_index = 0

    def burden(self, name: str) -> int:
        whole = self.rupees.get(name, 0)
        leftover = self.dust.get(name, 0)
        return whole + (leftover + 99) // 100

    def note_rupee(self, name: str) -> None:
        self.rupees[name] = self.rupees.get(name, 0) + 1

    def note_dust(self, name: str, paise: int) -> None:
        self.dust[name] = self.dust.get(name, 0) + paise

    def post(self, name: str, paise: int) -> None:
        self.entries.append((name, paise))

    def balances(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for name, paise in self.entries:
            totals[name] = totals.get(name, 0) + paise
        return {name: paise for name, paise in totals.items() if paise}


def _paise(amount: object) -> int:
    parsed = parse_money(amount)
    return int(parsed * 100)


def _shares(journal: _Journal, total: int, participants: list[str]) -> list[int]:
    rupees, dust = divmod(total, 100)
    base, extra = divmod(rupees, len(participants))
    shares = [base * 100 for _ in participants]
    for _ in range(extra):
        index = journal.remainder_index % len(participants)
        shares[index] += 100
        journal.note_rupee(participants[index])
        journal.remainder_index = (journal.remainder_index + 1) % len(participants)
    if dust:
        shares[0] += dust
        journal.note_dust(participants[0], dust)
    return shares


def net_balances(expenses: list[dict]) -> dict[str, int]:
    journal = _Journal()
    for expense in expenses:
        participants = [str(person) for person in expense["participants"]]
        total = _paise(expense["amount"])
        shares = _shares(journal, total, participants)
        payer = str(expense["payer"])
        journal.post(payer, total)
        for person, share in zip(participants, shares, strict=True):
            journal.post(person, -share)
    if sum(paise for _, paise in journal.entries) != 0:
        raise RuntimeError("ledger does not balance")
    return journal.balances()
