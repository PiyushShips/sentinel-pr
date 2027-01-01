from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_a_refused_delete_removes_nothing(tmp_path, capsys):
    run(tmp_path, "new", "Goa", "Asha", "Ravi", "Meera")
    run(tmp_path, "spend", "Goa", "Hotel", "3000", "Asha")
    assert "Added e4" in capsys.readouterr().out
    before = (tmp_path / "data.json").read_text()
    assert run(tmp_path, "delete", "Goa", "e4", "e99") == 1
    assert (tmp_path / "data.json").read_text() == before
    capsys.readouterr()
    run(tmp_path, "history", "Goa")
    assert "Hotel" in capsys.readouterr().out
