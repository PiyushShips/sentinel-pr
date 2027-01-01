from splitapp.cli import main


def test_a_preview_is_not_recorded(tmp_path, capsys):
    def run(*args):
        assert main(["--file", str(tmp_path / "data.json"), *args]) == 0
        return capsys.readouterr().out.strip()

    run("new", "Goa", "Asha", "Ravi")
    run("spend", "Goa", "Taxi", "100", "Asha", "--preview")
    assert run("history", "Goa") == "Nothing recorded yet"
