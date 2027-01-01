from splitapp.cli import main


def test_a_report_can_end_after_today(tmp_path):
    def run(*args):
        return main(["--file", str(tmp_path / "data.json"), *args])

    assert run("new", "Goa", "Asha", "Ravi") == 0
    assert run("spend", "Goa", "Tea", "30", "Asha") == 0
    assert run("spending", "Goa", "--from", "2026-01-01", "--to", "2999-12-31") == 0
    assert run("spend", "Goa", "Tea", "30", "Asha", "--on", "2999-12-31") == 1
