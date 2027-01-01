"""Try the claim of a finding with a small test, so that nobody has to guess.

``proofs/proofs.json`` names a test for a finding. The test says what the app should do, so it
fails if the problem is real. The same test can belong to several findings. A claim that no test
can try has no file, and ``tries`` says why. It then counts as not shown.
"""

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

from scripts.cases.check import SETUP_ERRORS, run_tests
from scripts.eval.run import EvalError
from sentinelpr.cases import Case, prepare_folder


@dataclass(frozen=True)
class Proof:
    """What a test of a claim showed. Without a file, nothing could be tried."""

    file: str | None
    tries: str
    happened: bool
    result: str


def load_proof(folder: Path, item_id: str, case: Case) -> Proof | None:
    """Run the test of this finding on the code of its pull request, if there is a test."""
    index = folder / "proofs.json"
    if not index.exists():
        return None
    entry = json.loads(index.read_text(encoding="utf-8")).get(item_id)
    if entry is None:
        return None
    if entry["file"] is None:
        return Proof(None, entry["tries"], False, "")
    test = (folder / entry["file"]).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as temporary:
        app = prepare_folder(case, Path(temporary) / "work") / "app"
        (app / "tests" / "test_proof.py").write_text(test, encoding="utf-8")
        run = run_tests(app, "tests/test_proof.py")
    errors = {item["error"] for item in run.failures}
    wrong_place = any(item["phase"] != "call" for item in run.failures)
    if run.broken or wrong_place or errors & set(SETUP_ERRORS):
        raise EvalError(f"The test {entry['file']} doesn't work: {run.summary}")
    return Proof(entry["file"], entry["tries"], bool(run.failures), run.summary)
