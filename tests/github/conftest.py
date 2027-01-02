"""A fake GitHub. The real package runs, and every request ends here."""

import io
import json
import tarfile
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from sentinelpr.github import ACCOUNT, connect
from tests.reviewer.conftest import fake, settings  # noqa: F401

REPOSITORY = "owner/demo"
TOKEN = "ghs_fake_token_12345"
DIFF = "--- a/x.py\n+++ b/x.py\n@@ -1 +1,12 @@\n one\n+two\n+three\n+four\n" + "".join(
    f"+line {number}\n" for number in range(5, 13)
)


CODE = "one\ntwo\nthree\nfour\n" + "".join(f"line {number}\n" for number in range(5, 13))


def sha(number):
    return f"{number:040x}"


def archive(files, top="owner-demo-0000000/", links=(), mode="w:gz"):
    """Return an archive like the ones of GitHub, with a header that names the commit."""
    made = io.BytesIO()
    headers = {"comment": sha(1)}
    with tarfile.open(fileobj=made, mode=mode, format=tarfile.PAX_FORMAT, pax_headers=headers) as tar:
        for name, content in files.items():
            member = tarfile.TarInfo(top + name)
            data = content.encode() if isinstance(content, str) else content
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
        for name, kind, target in links:
            member = tarfile.TarInfo(top + name)
            member.type, member.linkname = kind, target
            tar.addfile(member)
    return made.getvalue()


class FakeGitHub:
    """Keeps one pull request, and remembers every request."""

    def __init__(self):
        self.head = sha(1)
        self.title = "Add lines"
        self.body = "Adds three lines."
        self.diff = DIFF
        self.archive = archive({"x.py": CODE, "other.py": "def other():\n    return 1\n"})
        self.link = "https://codeload.github.com/owner/demo/legacy.tar.gz/{commit}"
        self.downloads = []
        self.summaries = []
        self.comments = []
        self.reviews = []
        self.calls = []
        self.broken = {}
        self.page_size = 30

    def send(self, adapter, request, **kwargs):
        url = urlsplit(request.url)
        if url.hostname == "codeload.github.com":
            return self._download(request, kwargs)
        assert (url.scheme, url.hostname) == ("https", "api.github.com")
        assert request.headers["Authorization"] == f"token {TOKEN}"
        path = url.path.removeprefix(f"/repos/{REPOSITORY}")
        body = json.loads(request.body) if request.body else None
        self.calls.append((request.method, path, body))
        failure = self.broken.get((request.method, path.split("/")[1] + "/" + path.split("/")[-1]))
        if isinstance(failure, Exception):
            raise failure
        if failure:
            return self._reply(request, failure, {"message": f"No. {TOKEN}"})
        return self._answer(request, path, body, parse_qs(url.query))

    def _answer(self, request, path, body, query):
        match request.method, path.strip("/").split("/"):
            case "GET", ["pulls", "7"]:
                return self._reply(request, 200, self._pull())
            case "GET", ["compare", commits]:
                assert request.headers["Accept"] == "application/vnd.github.diff"
                assert commits == f"{sha(0)}...{self.head}"
                return self._reply(request, 200, self.diff)
            case "GET", ["tarball", commit]:
                response = self._reply(request, 302, "")
                response.headers["location"] = self.link.format(commit=commit)
                return response
            case "GET", ["commits", commit]:
                url = f"https://api.github.com/repos/{REPOSITORY}/commits/{commit}"
                return self._reply(request, 200, {"sha": commit, "url": url})
            case "GET", ["issues", "7", "comments"]:
                return self._page(request, self.summaries, query)
            case "GET", ["pulls", "7", "comments"]:
                return self._page(request, self.comments, query)
            case "POST", ["issues", "7", "comments"]:
                self.add_comment(body["body"])
                return self._reply(request, 201, self.summaries[-1])
            case "PATCH", ["issues", "comments", number]:
                (old,) = [item for item in self.summaries if item["id"] == int(number)]
                old["body"] = body["body"]
                return self._reply(request, 200, old)
            case "POST", ["pulls", "7", "reviews"]:
                self.reviews.append(body)
                for comment in body["comments"]:
                    self.add_line_comment(**comment)
                return self._reply(request, 200, {"id": 1})
        raise AssertionError(f"Unexpected request: {request.method} {path}")

    def _download(self, request, options):
        assert "Authorization" not in request.headers
        assert options["timeout"] and options["stream"]
        self.downloads.append(request.url)
        failure = self.broken.get("download")
        if isinstance(failure, Exception):
            raise failure
        response = self._reply(request, failure or 200, "")
        response._content = False
        response.raw = io.BytesIO(self.archive)
        return response

    def _pull(self):
        url = f"https://api.github.com/repos/{REPOSITORY}"
        return {
            "number": 7,
            "url": f"{url}/pulls/7",
            "issue_url": f"{url}/issues/7",
            "title": self.title,
            "body": self.body,
            "head": {"sha": self.head},
            "base": {"sha": sha(0)},
        }

    def add_comment(self, body, author=ACCOUNT):
        number = 100 + len(self.summaries)
        url = f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{number}"
        self.summaries.append({"id": number, "url": url, "body": body, "user": {"login": author}})

    def add_line_comment(self, path, line, body, side="RIGHT", start_line=None, start_side=None):
        self.comments.append(
            {
                "id": 500 + len(self.comments),
                "path": path,
                "line": line,
                "start_line": start_line,
                "body": body,
                "user": {"login": ACCOUNT},
            }
        )

    def _page(self, request, items, query):
        number = int(query.get("page", ["1"])[0])
        start = (number - 1) * self.page_size
        response = self._reply(request, 200, items[start : start + self.page_size])
        if start + self.page_size < len(items):
            address = request.url.split("?")[0].replace(":443", "")
            response.headers["link"] = f'<{address}?page={number + 1}>; rel="next"'
        return response

    def _reply(self, request, status, body):
        response = requests.Response()
        response.status_code = status
        response.url = request.url
        response.request = request
        text = body if isinstance(body, str) else json.dumps(body)
        response._content = text.encode()
        response.encoding = "utf-8"
        return response

    @property
    def changes(self):
        return [call for call in self.calls if call[0] != "GET"]


@pytest.fixture
def hub(monkeypatch):
    made = FakeGitHub()
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", lambda *args, **kw: made.send(*args, **kw))
    return made


@pytest.fixture
def quick_connect():
    """Connect without the pause that GitHub asks for between changes."""
    return lambda token: connect(token, pause=0)
