"""Limites de URL e resolução de imports: nada fora do repositório."""
import pytest

from backend.analysis import AnalysisError, parse_repo_url, resolve_import


@pytest.mark.parametrize("url", [
    "https://github.com:443/team/repo",        # porta explícita
    "https://github.com/team/repo#readme",     # fragmento
    "https://github.com/../repo",              # travessia no caminho
    "https://github.com/team",                 # sem repositório
    "https://github.com/team/repo/extra",      # subcaminho
    "",                                        # vazio
])
def test_rejects_urls_outside_repository_root(url):
    with pytest.raises(AnalysisError):
        parse_repo_url(url)


def test_accepts_trailing_slash_and_git_suffix():
    assert parse_repo_url("https://github.com/allyxzs/luminadocs/") == ("allyxzs", "luminadocs")
    assert parse_repo_url("https://github.com/allyxzs/luminadocs.git") == ("allyxzs", "luminadocs")


def test_resolve_import_never_escapes_repository():
    paths = {"src/app.py", "src/util.py", "secret.py"}
    assert resolve_import("src/app.py", "../../secret", paths) is None
    assert resolve_import("src/app.py", "", paths) is None
    assert resolve_import("src/app.py", "./app", paths) is None  # auto-import
    assert resolve_import("src/app.py", "./util", paths) == "src/util.py"
    assert resolve_import("src/app.py", "requests", paths) is None  # externo
