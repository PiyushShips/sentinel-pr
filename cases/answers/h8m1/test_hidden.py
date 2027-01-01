from datetime import date

from splitapp.expenses import add_expense, repeat_expense


def test_months_continue_into_the_next_year(trip):
    rent = add_expense(trip, "Rent", 900, "m1", date(2026, 10, 5))
    assert [expense.spent_on for expense in repeat_expense(trip, rent.id, 4)] == [
        date(2026, 11, 5),
        date(2026, 12, 5),
        date(2027, 1, 5),
        date(2027, 2, 5),
    ]
