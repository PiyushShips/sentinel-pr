from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_a_category_with_two_spaces_can_be_used(tmp_path):
    run(tmp_path, "new", "Goa", "Asha", "Ravi")
    assert run(tmp_path, "add-category", "Goa", "gift  shop") == 0
    used = run(tmp_path, "spend", "Goa", "Mug", "300", "Asha", "--category", "gift  shop")
    assert used == 0
