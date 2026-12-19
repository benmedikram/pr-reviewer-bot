import json
import urllib.error

import pytest

from evals.repo_files import RepoFiles
from reviewer.guards import GuardViolation, ToolBudget
from reviewer.llm_tools import make_read_file

PR = "https://github.com/acme/app/pull/7"
COMMIT = "https://github.com/acme/app/commit/deadbeef"


def opener_for(files, calls):
    def opener(url, accept):
        calls.append(url)
        if "/pulls/" in url:
            return json.dumps({"head": {"sha": "abc123"}})
        path = url.split("/contents/")[1].split("?")[0]
        if path not in files:
            raise urllib.error.HTTPError(url, 404, "not found", {}, None)
        return files[path]
    return opener


def test_pr_head_sha_is_looked_up_once_and_files_are_cached(tmp_path):
    calls = []
    rf = RepoFiles(PR, tmp_path, opener=opener_for({"a.py": "x\ny"}, calls))
    assert rf.fetch("a.py") == "x\ny" and rf.fetch("a.py") == "x\ny"
    assert len(calls) == 2 and "ref=abc123" in calls[1]


def test_commit_urls_need_no_pull_lookup(tmp_path):
    calls = []
    RepoFiles(COMMIT, tmp_path, opener=opener_for({"a.py": "x"}, calls)).fetch("a.py")
    assert len(calls) == 1 and "ref=deadbeef" in calls[0]


def test_missing_file_is_cached_and_raises(tmp_path):
    calls = []
    rf = RepoFiles(PR, tmp_path, opener=opener_for({}, calls))
    for _ in range(2):
        with pytest.raises(FileNotFoundError):
            rf.fetch("nope.py")
    assert len(calls) == 2  # pulls + one contents, nothing more


def test_cache_survives_a_new_instance(tmp_path):
    RepoFiles(PR, tmp_path, opener=opener_for({"a.py": "x"}, [])).fetch("a.py")
    calls = []
    assert RepoFiles(PR, tmp_path, opener=opener_for({}, calls)).fetch("a.py") == "x"
    assert calls == []


def test_bad_url_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        RepoFiles("https://example.com/x", tmp_path, opener=lambda u, a: "")


def test_works_with_the_production_read_file_tool(tmp_path):
    rf = RepoFiles(PR, tmp_path, opener=opener_for({"src/a.py": "one\ntwo\nthree"}, []))
    read = make_read_file(rf.fetch, ToolBudget())
    assert read("src/a.py", 2, 3) == "2 two\n3 three"
    with pytest.raises(GuardViolation):
        read("../etc/passwd")