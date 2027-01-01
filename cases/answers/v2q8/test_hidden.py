from splitapp.cli import main


def test_a_missing_file_is_an_error(tmp_path, capsys):
    data = tmp_path / "data.json"
    assert main(["--file", str(data), "new", "Goa", "Asha"]) == 0
    assert main(["--file", str(data), "copy-from", str(tmp_path / "typo.json")]) == 1
    assert capsys.readouterr().err.startswith("Error: ")
