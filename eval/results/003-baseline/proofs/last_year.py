from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_repeating_past_the_last_year_is_refused(tmp_path, capsys):
    run(tmp_path, "new", "Goa", "Asha", "Ravi", "Meera")
    assert run(tmp_path, "spend", "Goa", "Rent", "3000", "Asha", "--on", "9999-12-05") == 0
    assert "Added e4" in capsys.readouterr().out
    assert run(tmp_path, "repeat", "Goa", "e4", "1") == 1
