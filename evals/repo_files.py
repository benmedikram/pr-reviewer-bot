"""Read files of a pull request at its head commit through the GitHub API, with a disk cache.
Used as fetch(path) by reviewer.llm_tools.make_read_file in the 'full' config."""
import hashlib
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.github.com"
MISSING = "__NOT_FOUND__"


class RepoFiles:
    def __init__(self, source_url, cache_dir, token=None, opener=None):
        m = re.match(r"https://github\.com/([^/]+/[^/]+)/(pull|commit)/([^/?#]+)", source_url)
        if not m:
            raise ValueError(f"cannot read repo and ref from {source_url!r}")
        self.repo, self.kind, self.ref = m.group(1), m.group(2), m.group(3)
        self.token = token or os.environ.get("GITHUB_PERSONAL_ACCESS_TOKEN")
        if opener is None and not self.token:
            raise ValueError("GITHUB_PERSONAL_ACCESS_TOKEN is not set")
        self.opener = opener or self._urlopen
        self.dir = Path(cache_dir) / "files"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _urlopen(self, url, accept):
        req = urllib.request.Request(url, headers={
            "Authorization": f"Bearer {self.token}", "Accept": accept,
            "User-Agent": "pr-reviewer-evals"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")

    def head_sha(self):
        if self.kind == "commit":
            return self.ref
        p = self.dir / f"sha_{self.repo.replace('/', '_')}_{self.ref}.txt"
        if not p.exists():
            data = json.loads(self.opener(
                f"{API}/repos/{self.repo}/pulls/{self.ref}", "application/vnd.github+json"))
            p.write_text(data["head"]["sha"], encoding="utf-8")
        return p.read_text(encoding="utf-8")

    def fetch(self, path):
        sha = self.head_sha()
        key = hashlib.sha256(f"{self.repo}|{sha}|{path}".encode("utf-8")).hexdigest()
        p = self.dir / f"{key}.txt"
        if not p.exists():
            url = f"{API}/repos/{self.repo}/contents/{urllib.parse.quote(path)}?ref={sha}"
            try:
                text = self.opener(url, "application/vnd.github.raw")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                text = MISSING
            p.write_text(text, encoding="utf-8")
        text = p.read_text(encoding="utf-8")
        if text == MISSING:
            raise FileNotFoundError(path)
        return text