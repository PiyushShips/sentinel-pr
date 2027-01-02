from splitapp.cli import main


def run(tmp_path, *args):
    return main(["--file", str(tmp_path / "data.json"), *args])


def test_someone_who_is_owed_money_is_not_suggested(tmp_path, capsys):
    run(tmp_path, "new", "Goa", "Asha", "Ravi")
    run(tmp_path, "spend", "Goa", "Hotel", "200", "Asha")
    run(tmp_path, "pay", "Goa", "Ravi", "Asha", "100")
    run(tmp_path, "leave", "Goa", "Ravi")
    run(tmp_path, "correct", "Goa", "e3", "400")
    capsys.readouterr()
    run(tmp_path, "balances", "Goa")
    balances = capsys.readouterr().out
    run(tmp_path, "next", "Goa")
    shown = capsys.readouterr().out
    assert "Asha should pay next" not in shown, balances + shown
