from splitapp.cli import main


def test_a_new_group_can_have_a_name_inside_another_name(tmp_path, capsys):
    def run(*args):
        code = main(["--file", str(tmp_path / "data.json"), *args])
        return code, capsys.readouterr().out.strip()

    assert run("new", "Goa 2026", "Asha", "Ravi")[0] == 0
    assert run("new", "Goa", "Meera") == (0, "Created Goa")
    assert run("new", "goa", "Meera")[0] == 1
