import json

from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_a_copied_group_gets_an_unused_id(tmp_path):
    for name in ("Goa", "Delhi", "Pune"):
        run(tmp_path, "new", name, "Asha", "Ravi")
    data = json.loads((tmp_path / "data.json").read_text())
    assert [group["id"] for group in data["groups"]] == ["g1", "g2", "g3"]
    del data["groups"][1]
    (tmp_path / "data.json").write_text(json.dumps(data))

    other = tmp_path / "other.json"
    main(["--file", str(other), "new", "Agra", "Meera", "Ravi"])
    assert run(tmp_path, "copy-from", str(other)) == 0
    saved = json.loads((tmp_path / "data.json").read_text())
    ids = [group["id"] for group in saved["groups"]]
    assert len(ids) == 3
    assert len(set(ids)) == 3, ids
