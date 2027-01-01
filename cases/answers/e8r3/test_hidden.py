import json

from splitapp.groups import add_category, create_group
from splitapp.storage import load_groups, save_groups


def test_a_new_category_stays_in_its_own_group(tmp_path):
    path = tmp_path / "data.json"
    save_groups(path, [create_group("g1", "Goa", ["Asha"]), create_group("g2", "Flat", ["Zoya"])])
    data = json.loads(path.read_text(encoding="utf-8"))
    for group in data["groups"]:
        del group["categories"]
    path.write_text(json.dumps(data), encoding="utf-8")
    goa, flat = load_groups(path)
    add_category(goa, "gifts")
    assert "gifts" in goa.categories
    assert "gifts" not in flat.categories
