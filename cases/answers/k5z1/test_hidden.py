from datetime import date

from splitapp.expenses import add_expense
from splitapp.splits import split_by_parts
from splitapp.storage import load_groups, save_groups

DAY = date(2026, 1, 10)


def test_a_tiny_expense_loads_back(tmp_path, trip):
    add_expense(trip, "Toffee", 2, "m1", DAY)
    save_groups(tmp_path / "data.json", [trip])
    assert load_groups(tmp_path / "data.json") == [trip]


def test_a_member_with_no_part_loads_back(tmp_path, trip):
    add_expense(trip, "Taxi", 100, "m1", DAY, split_by_parts(100, {"m1": 1, "m2": 0}))
    save_groups(tmp_path / "data.json", [trip])
    assert load_groups(tmp_path / "data.json") == [trip]
