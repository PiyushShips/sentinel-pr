from datetime import date

from splitapp.expenses import add_expense
from splitapp.money import parse_amount
from splitapp.reports import large_report

DAY = date(2026, 1, 10)


def test_only_expenses_from_5000_rupees_are_large(trip):
    add_expense(trip, "Lunch", parse_amount("450"), "m1", DAY)
    add_expense(trip, "Boat", parse_amount("4,999.99"), "m1", DAY)
    assert large_report(trip) == "No large expenses"
    add_expense(trip, "Hotel", parse_amount("5,000"), "m1", DAY)
    assert large_report(trip) == "2026-01-10  e6  Hotel: ₹5,000.00"
