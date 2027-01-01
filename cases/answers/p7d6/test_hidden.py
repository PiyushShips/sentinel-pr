import json
from datetime import date

from splitapp.expenses import add_expense
from splitapp.storage import load_groups, save_groups


def test_a_new_expense_gets_an_unused_id(tmp_path, hotel_trip):
    path = tmp_path / "data.json"
    save_groups(path, [hotel_trip])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["groups"][0]["next_number"] = 2
    path.write_text(json.dumps(data), encoding="utf-8")
    group = load_groups(path)[0]
    add_expense(group, "Tea", 300, "m1", date(2026, 1, 11))
    assert len({expense.id for expense in group.expenses}) == 2
