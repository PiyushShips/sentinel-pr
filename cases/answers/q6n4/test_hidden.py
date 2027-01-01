import json

from splitapp.storage import load_groups, save_groups


def test_a_file_saved_before_notes_existed_still_loads(tmp_path, hotel_trip):
    path = tmp_path / "data.json"
    save_groups(path, [hotel_trip])
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["groups"][0]["expenses"][0]["note"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_groups(path) == [hotel_trip]
