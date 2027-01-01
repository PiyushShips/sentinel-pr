from splitapp.cli import main


def test_an_archived_group_stays_in_the_file(tmp_path):
    path = tmp_path / "data.json"

    def run(*args):
        return main(["--file", str(path), *args])

    assert run("new", "Goa", "Asha") == 0
    assert run("archive", "Goa") == 0
    assert run("new", "Flat", "Zoya") == 0
    assert '"name": "Goa"' in path.read_text(encoding="utf-8")
    assert run("balances", "Goa") == 1
