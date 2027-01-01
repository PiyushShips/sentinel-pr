from splitapp.cli import main


def test_a_refused_command_does_not_block_the_next_one(tmp_path):
    def run(*args):
        return main(["--file", str(tmp_path / "data.json"), *args])

    assert run("new", "Goa", "Asha", "Ravi") == 0
    assert run("spend", "Goa", "Tea", "ten", "Asha") == 1
    assert run("spend", "Goa", "Tea", "10", "Asha") == 0
