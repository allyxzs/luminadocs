import collections
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.analysis import (
    AnalysisError, _history, _scan, build_graph, demo_graph, parse_repo_url,
    resolve_import,
    imports_from_source,
)
from backend.main import app


@pytest.mark.parametrize("url", [
    "http://github.com/team/repo", "https://github.com.evil.test/team/repo",
    "https://github.com/team/repo/tree/main", "https://github.com/team/repo?token=x",
    "https://user:pass@github.com/team/repo", "file:///tmp/repo", "git@github.com:a/b",
])
def test_rejects_untrusted_repository_urls(url):
    with pytest.raises(AnalysisError):
        parse_repo_url(url)


def test_accepts_only_repository_root():
    assert parse_repo_url("https://github.com/allyxzs/luminadocs.git") == ("allyxzs", "luminadocs")


def test_imports_and_hotspots():
    files = {"src/main.py": "from .service import get\n",
             "src/service.py": "from .db import DB\n",
             "src/db.py": "class DB: pass\n"}
    changes = collections.Counter({"src/main.py": 3, "src/service.py": 4})
    pairs = collections.Counter({("src/main.py", "src/service.py"): 2})
    graph = build_graph(files, changes, pairs, 5)
    assert graph["stats"] == {"files": 3, "modules": 1, "links": 2, "commits": 5}
    assert {e["target"] for e in graph["edges"] if e["kind"] == "imports"} == {"src/db.py", "src/service.py"}
    assert graph["hotspots"][0]["path"] == "src/service.py"
    assert graph["cochanges"][0]["count"] == 2


def test_external_import_does_not_create_link():
    assert resolve_import("app.py", "requests", {"app.py", "src/db.py"}) is None


@pytest.mark.parametrize("language,source,spec", [
    ("python", "from .views import router", ".views"),
    ("javascript", "import x from './db'", "./db"),
    ("typescript", "export { x } from './helpers'", "./helpers"),
    ("go", 'import "example.com/app/pkg"', "example.com/app/pkg"),
    ("ruby", "require 'service'", "service"),
    ("rust", "use crate::db::Thing;", "crate::db::Thing"),
])
def test_language_imports(language, source, spec):
    imported, parsed = imports_from_source(source, language)
    assert spec in imported
    assert parsed


def test_skips_symlinks_and_build_artifacts(tmp_path):
    (tmp_path / "keep.py").write_text("import os")
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "skip.py").write_text("pass")
    (tmp_path / "link.py").symlink_to(tmp_path / "keep.py")
    files, _ = _scan(tmp_path)
    assert list(files) == ["keep.py"]


def test_cochange_from_real_git_history(tmp_path):
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    for i in range(3):
        for name in ("a.py", "b.py"):
            (tmp_path / name).write_text(f"value = {i}\n")
        git("add", "a.py", "b.py")
        git("commit", "-qm", f"update {i}")
    changes, pairs, commits = _history(tmp_path, {"a.py", "b.py"})
    assert commits == 3
    assert changes["a.py"] == changes["b.py"] == 3
    assert pairs["a.py", "b.py"] == 3


def test_http_contract_and_demo():
    client = TestClient(app)
    assert client.get("/api/health").json() == {"status": "ok"}
    demo = client.get("/api/demo").json()
    assert demo["stats"]["links"] > 0
    assert demo["cochanges"]
    invalid = client.post("/api/analyze", json={"url": "http://localhost/secret"})
    assert invalid.status_code == 422
    assert "github.com" in invalid.json()["detail"]
