from datetime import date

from splitapp.expenses import add_expense, expenses_after


def test_ids_with_two_digits_are_later(trip):
    for _ in range(8):
        add_expense(trip, "Tea", 300, "m1", date(2026, 1, 10))
    assert [expense.id for expense in expenses_after(trip, "e8")] == ["e9", "e10", "e11"]
