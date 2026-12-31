from datetime import date

from splitapp.expenses import add_expense
from splitapp.groups import create_group
from splitapp.reports import month_report


def test_the_first_day_of_the_next_month_is_not_included():
    group = create_group("g1", "Goa", ["Asha", "Ravi"])
    for day in (date(2026, 1, 1), date(2026, 1, 31), date(2026, 2, 1)):
        add_expense(group, "Tea", 1_000, "m1", day)
    assert "Total: ₹20.00" in month_report(group, date(2026, 1, 15))
    assert "Total: ₹10.00" in month_report(group, date(2026, 2, 15))
