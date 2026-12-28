"""Asking GitHub for a newer version, with a pretend GitHub."""

import pytest

from mobidiag import updates
from mobidiag.net import NetworkError


@pytest.fixture
def github(monkeypatch):
    answers = {
        "latest": {"tag_name": "v1.2.0", "html_url": "https://github.com/x/releases/tag/v1.2.0"},
        "tags/nightly": {"tag_name": "nightly", "name": "Nightly 104", "html_url": "https://github.com/x/nightly"},
    }
    monkeypatch.setattr(updates, "fetch_json", lambda url: answers[url.removeprefix(updates.API)])
    return answers


@pytest.mark.parametrize(
    ("current", "found"),
    [
        ("1.1.0", "1.2.0"),
        ("1.2.0", None),
        ("1.10.0", None),
        ("1.2.0.dev103", "1.2.0"),  # the finished version comes after its test builds
        ("1.3.0.dev103", "Nightly 104"),
        ("1.3.0.dev104", None),
    ],
)
def test_the_newest_version(github, current, found):
    update = updates.find_update(current)
    assert (update.name if update else None) == found


def test_an_unexpected_answer_is_an_error(github):
    github["latest"] = {"message": "Not Found"}
    with pytest.raises(NetworkError):
        updates.find_update("1.1.0")
    github["latest"] = {"tag_name": "nightly", "html_url": "https://github.com/x"}
    with pytest.raises(NetworkError):
        updates.find_update("1.1.0")
