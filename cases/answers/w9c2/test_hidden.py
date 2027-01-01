from splitapp.cli import main


def test_the_file_stays_next_to_the_data_file(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    notes = tmp_path / "notes.txt"
    notes.write_text("keep me")

    def run(*args):
        return main(["--file", str(folder / "data.json"), *args])

    assert run("new", "../notes", "Asha") == 0
    run("export", "../notes")
    assert notes.read_text() == "keep me"
