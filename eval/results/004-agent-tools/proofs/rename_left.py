from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_someone_who_has_left_can_be_renamed(tmp_path, capsys):
    run(tmp_path, "new", "Goa", "Asha", "Ravi")
    run(tmp_path, "leave", "Goa", "Ravi")
    code = run(tmp_path, "rename", "Goa", "Ravi", "Ravi Kumar")
    assert code == 0, capsys.readouterr().err
