from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_a_new_split_refuses_someone_who_has_left(tmp_path, capsys):
    run(tmp_path, "new", "Goa", "Asha", "Ravi", "Meera")
    run(tmp_path, "leave", "Goa", "Meera")
    run(tmp_path, "spend", "Goa", "Hotel", "300", "Asha")
    split = ("--exact", "Asha=300", "--exact", "Meera=300")
    as_new = run(tmp_path, "spend", "Goa", "Hotel", "600", "Asha", *split)
    as_correction = run(tmp_path, "correct", "Goa", "e4", "600", *split)
    capsys.readouterr()
    run(tmp_path, "balances", "Goa")
    assert as_correction == as_new == 1, capsys.readouterr().out
