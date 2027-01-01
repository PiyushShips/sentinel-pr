from splitapp.cli import main


def test_a_row_with_an_unknown_name_is_skipped(tmp_path, capsys):
    def run(*args):
        code = main(["--file", str(tmp_path / "data.json"), *args])
        return code, capsys.readouterr().out.splitlines()

    source = tmp_path / "trip.csv"
    source.write_text("2026-01-10,Tea,30,Asha\n2026-01-10,Cab,90,Kabir\n2026-01-11,Bus,60,Ravi\n")
    assert run("new", "Goa", "Asha", "Ravi")[0] == 0
    code, lines = run("import", "Goa", str(source))
    assert code == 0
    assert lines[0] == "Expenses added: 2"
    assert lines[1].startswith("Skipped row 2: ")
    assert len(run("history", "Goa")[1]) == 2
