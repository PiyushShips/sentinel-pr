from splitapp.cli import main


def test_a_member_who_left_can_be_paid_back(tmp_path):
    def run(*args):
        return main(["--file", str(tmp_path / "data.json"), *args])

    assert run("new", "Goa", "Asha", "Ravi") == 0
    assert run("spend", "Goa", "Hotel", "2000", "Asha") == 0
    assert run("pay", "Goa", "Ravi", "Asha", "1000") == 0
    assert run("leave", "Goa", "Ravi") == 0
    assert run("delete", "Goa", "e3") == 0
    assert run("pay", "Goa", "Asha", "Ravi", "1000") == 0
