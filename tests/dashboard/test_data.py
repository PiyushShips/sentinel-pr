"""The data of the website is what the saved files say (006 R1, R4, R5, R6, R11)."""

import json
import shutil

import pytest

from scripts.cases.check import ANSWERS, load_answer
from scripts.dashboard import build
from scripts.dashboard.build import (
    FINAL,
    RESULTS,
    DataError,
    fix_label,
    main,
    outcome,
    private_text,
    public,
    to_files,
)

COMMIT = "a" * 40
FOLDERS = ("003-baseline", "004-agent-tools", "005-fix-loop")
BUGS = {
    path.name for path in FINAL.iterdir() if load_answer(ANSWERS / path.name)["kind"] == "bug"
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def runs_of(folder):
    """Return the final runs, without any code of the script."""
    return [read(path) for path in sorted((RESULTS / folder).glob("2027*.json"))]


@pytest.fixture(scope="module")
def made():
    return to_files(build.make(RESULTS, COMMIT))


@pytest.fixture(scope="module")
def site(made):
    return json.loads(made["site.json"])


@pytest.fixture
def copied(tmp_path):
    shutil.copytree(RESULTS, tmp_path / "results")
    return tmp_path / "results"


def without_text(value):
    if isinstance(value, dict):
        rate = {"count", "of"} <= set(value)
        return {k: without_text(v) for k, v in value.items() if not (rate and k == "text")}
    return [without_text(item) for item in value] if isinstance(value, list) else value


def test_the_numbers_are_those_of_the_saved_summaries(site):
    for version in ("003", "004"):
        summary = read(RESULTS / build.VERSIONS[version] / "summary.json")
        for shown, saved in zip(site["runs"][version], summary["runs"], strict=True):
            saved.pop("cases")
            assert without_text(shown) == saved
    comparison = read(RESULTS / "004-agent-tools/comparison.json")
    assert without_text(site["versions"]["003"]) == comparison["before"]
    assert without_text(site["versions"]["004"]) == comparison["after"]
    score = read(RESULTS / "005-fix-loop/score.json")
    fixes = without_text(site["versions"]["005"])
    assert fixes["all_runs"] == score["all_runs"]
    for shown, saved in zip(fixes["runs"], score["runs"], strict=True):
        saved.pop("fixes")
        assert shown == saved
    assert fixes["fixed_by_luck"] == {"count": 1, "of": score["all_runs"]["bugs_fixed"]["count"]}
    assert fixes["declined"] == {"count": 0, "of": 50}
    assert fixes["wrong_findings_tested"] == {"count": 1, "of": 1}
    decisions = {"004": comparison["decision"], "005": score["decision"]}
    assert without_text(site["decisions"]) == decisions


def test_cost_and_time_of_a_fix_are_worked_out_from_the_runs(site):
    fixes = [fix for run in runs_of("005-fix-loop") for fix in run["fixes"]]
    shown = site["versions"]["005"]["per_fix"]
    assert shown["fixes"] == len(fixes) == 50
    assert shown["average_cost_usd"] == pytest.approx(
        sum(fix["cost_usd"] for fix in fixes) / 50, abs=1e-6
    )
    seconds = [fix["all_seconds"] for fix in fixes]
    assert shown["seconds"]["average"] == pytest.approx(sum(seconds) / 50, abs=0.01)
    assert (shown["seconds"]["lowest"], shown["seconds"]["highest"]) == (min(seconds), max(seconds))


def test_every_review_and_fix_is_there_with_all_its_steps(site, made):
    versions = [review["version"] for review in site["reviews"]]
    assert [versions.count(name) for name in ("003", "004", "github")] == [60, 60, 8]
    assert len(site["fixes"]) == 50
    assert len(made) == 1 + 128 + 50
    for folder, version in (("003-baseline", "003"), ("004-agent-tools", "004")):
        for number, run in enumerate(runs_of(folder), 1):
            for saved in run["reviews"]:
                shown = json.loads(made[f"reviews/{version}-{number}-{saved['case']}.json"])
                for key in ("cost_usd", "seconds"):
                    assert shown[key] == saved[key]
                assert [step["tokens"] for step in shown["steps"]] == [
                    step["tokens"] for step in saved["tries"]
                ]
                assert [item["title"] for item in shown["findings"]] == [
                    item["title"] for item in saved["findings"]
                ]
                assert shown["pull_request"]["id"] == saved["case"]
    for number, run in enumerate(runs_of("005-fix-loop"), 1):
        for saved in run["fixes"]:
            name = f"fixes/{number}-{saved['case']}-{saved['finding_id']}.json"
            shown = json.loads(made[name])
            tried = [step["attempt"] for step in shown["steps"] if "attempt" in step]
            assert tried == list(range(1, len(saved["attempts"]) + 1))
            assert sum(len(step["calls"]) for step in shown["steps"]) == sum(
                len(step["calls"]) for step in saved["tries"]
            )
            # A try without a diff still shows what the agent wanted to change.
            assert all(attempt["diff"] or attempt["edits"] for attempt in shown["attempts"])


def test_every_address_leads_to_a_file(site, made):
    def addresses(value):
        if isinstance(value, dict):
            yield from (value[key] for key in ("address", "review", "fix") if value.get(key))
            for item in value.values():
                yield from addresses(item)
        elif isinstance(value, list):
            for item in value:
                yield from addresses(item)

    found = [address for address in addresses(site) if isinstance(address, str)]
    assert len(found) > 150
    assert {f"{address}.json" for address in found} <= set(made)
    for name, text in made.items():
        data = json.loads(text)
        if name.startswith("fixes/"):
            assert f"reviews/{data['review']}.json" in made
        for finding in data.get("findings", []):
            assert finding["fix"] is None or f"fixes/{finding['fix']}.json" in made


def test_no_failure_is_left_out(site):
    """Each list is counted again here, straight from the saved runs and grades."""
    failures = site["failures"]
    missed, wrong = [], []
    for version, folder in (("003", "003-baseline"), ("004", "004-agent-tools")):
        summary = read(RESULTS / folder / "summary.json")
        for number, run in enumerate(summary["runs"], 1):
            for row in run["cases"]:
                if row["case"] in BUGS and not row["caught"]:
                    missed.append((version, number, row["case"]))
                wrong += [(version, number, row["case"])] * row["wrong"]

    def shown(name):
        return [(row["version"], row["run"], row["case"]) for row in failures[name]]

    assert shown("missed_bugs") == missed and len(missed) == 16
    assert shown("wrong_findings") == wrong and len(wrong) == 10
    assert shown("false_alarms") == sorted({row for row in wrong if row[2] not in BUGS})
    assert shown("bugs_not_fixed") == [("005", 1, "h8m1"), ("005", 2, "p7d6"), ("005", 3, "h8m1")]
    assert shown("tested_not_verified") == [("005", 1, "h8m1"), ("005", 3, "h8m1")]
    assert shown("wrong_findings_fixed") == [("005", 3, "l5y6")]
    assert shown("failed_reviews") == []


def test_every_case_has_every_run(site):
    assert len(site["cases"]) == 20
    for row in site["cases"]:
        assert [len(row["reviews"][version]) for version in ("003", "004")] == [3, 3]
        assert len(row["fixes"]) == 3
    assert sum(len(run) for row in site["cases"] for run in row["fixes"]) == 50


def test_the_example_follows_its_rule(site):
    score = read(RESULTS / "005-fix-loop/score.json")
    first = next(
        row["case"]
        for row in sorted(score["runs"][0]["fixes"], key=lambda row: row["case"])
        if row["verified"] and row["tries"] == 1 and row["grade"] == "planted bug"
    )
    assert site["example"]["case"] == first


@pytest.mark.parametrize(
    ("given", "words"),
    [
        (("failed", "clean", []), "failed"),
        (("failed", "bug", []), "failed"),
        (("finished", "clean", []), "nothing found"),
        (("finished", "clean", ["other real problem", "wrong"]), "false alarm"),
        (("finished", "clean", ["other real problem"]), "other real problem"),
        (("finished", "bug", ["wrong", "planted bug"]), "caught"),
        (("finished", "bug", ["other real problem"]), "missed"),
    ],
)
def test_a_failed_review_never_looks_clean(given, words):
    assert outcome(*given) == words


def test_tested_and_verified_have_different_words():
    labels = [fix_label("tested", verified) for verified in (True, False, None)]
    assert labels == ["verified", "tested, but not verified", "tested, no hidden test"]
    assert fix_label("declined", None) == "declined"


def test_an_unknown_cost_stays_empty():
    run = read(RESULTS / "004-agent-tools/20270102T050306Z-7f3c2e.json")
    entry = run["reviews"][0] | {"cost_usd": None}
    assert build._common(entry, run)["cost_usd"] is None


def test_making_it_twice_gives_the_same_files(made, tmp_path, capsys):
    assert main(["--commit", COMMIT], data=tmp_path / "data") == 0
    saved = {
        str(path.relative_to(tmp_path / "data")): path.read_text(encoding="utf-8")
        for path in (tmp_path / "data").rglob("*.json")
    }
    assert saved == made
    assert "179 files" in capsys.readouterr().out


def change(path, edit):
    data = read(path)
    edit(data)
    path.write_text(json.dumps(data), encoding="utf-8")


BREAKS = {
    "a missing run": lambda place: min((place / "004-agent-tools").glob("2027*")).unlink(),
    "a missing fix run": lambda place: min((place / "005-fix-loop").glob("2027*")).unlink(),
    "a missing review on GitHub": lambda place: (
        min((place / "002-github-review").glob("2027*")).unlink()
    ),
    "missing grades": lambda place: (place / "003-baseline/grades.json").unlink(),
    "a missing score": lambda place: (place / "005-fix-loop/score.json").unlink(),
    "a broken file": lambda place: (place / "005-fix-loop/score.json").write_text("{"),
    "an unknown file": lambda place: (place / "005-fix-loop/extra.json").write_text("{}"),
    "an unknown run": lambda place: shutil.copy(
        min((place / "003-baseline").glob("2027*")),
        place / "003-baseline/20270105T000000Z-aaaaaa.json",
    ),
    "another number in a summary": lambda place: change(
        place / "003-baseline/summary.json",
        lambda data: data["runs"][0]["bugs_caught"].update(count=11),
    ),
    "another number in the comparison": lambda place: change(
        place / "004-agent-tools/comparison.json",
        lambda data: data["after"]["all_runs"]["bugs_caught"].update(count=45),
    ),
    "another number in the score": lambda place: change(
        place / "005-fix-loop/score.json",
        lambda data: data["runs"][0]["bugs_fixed"].update(count=15),
    ),
    "another result of one fix": lambda place: change(
        place / "005-fix-loop/score.json",
        lambda data: data["runs"][1]["fixes"][0].update(result="declined"),
    ),
    "another decision": lambda place: change(
        place / "005-fix-loop/score.json",
        lambda data: data["decision"].update(build_fix_command=False),
    ),
}


@pytest.mark.parametrize("name", BREAKS)
def test_a_missing_broken_or_changed_file_stops_it(name, copied, tmp_path, capsys):
    BREAKS[name](copied)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/old.json").write_text("{}")
    assert main(["--commit", COMMIT], copied, tmp_path / "data") == 1
    assert "No data." in capsys.readouterr().err
    # The old data stays, and no part of the new data was written.
    assert [path.name for path in (tmp_path / "data").iterdir()] == ["old.json"]


PRIVATE = {
    "/Users/some.one/Desktop/Projects/SentinelPR/.venv/lib": "<project>/.venv/lib",
    "/home/runner/work/sentinel-pr/sentinel-pr/a.py": "<project>/sentinel-pr/a.py",
    "see /Users/some.one/notes.txt": "see <home>/notes.txt",
    "/home/someone": "<home>",
    r"C:\Users\someone\x": r"C:<home>\x",
    "/private/var/folders/tp/3x2w/T/tmp1/pytest-of-someone/a": "<temporary>",
    "/tmp/pytest-of-someone/pytest-0": "/tmp/<temporary>/pytest-0",
}


@pytest.mark.parametrize("text", PRIVATE)
def test_user_folders_are_replaced_on_every_computer(text):
    assert private_text(json.dumps(text))
    assert public({"a": [text]}) == {"a": [PRIVATE[text]]}
    assert private_text(json.dumps(PRIVATE[text])) is None


def test_the_data_has_nothing_private(made):
    for name, text in made.items():
        assert private_text(text) is None, name
    # The saved files do have it, so this search can fail.
    assert any(private_text(json.dumps(run)) for run in runs_of("005-fix-loop"))


@pytest.mark.parametrize("key", ["sk-" + "a1B2" * 6, "ghp_" + "a1" * 15])
def test_a_key_stops_it(key):
    with pytest.raises(DataError, match="private text") as caught:
        to_files({"site.json": {"reason": f"The key is {key}"}})
    assert key not in str(caught.value)
