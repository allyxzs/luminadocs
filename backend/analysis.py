"""Bounded repository inspection and graph construction.

Only public github.com repositories are accepted. No repository code is executed.
"""

from __future__ import annotations

import collections
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path


LANGUAGES = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript",
    ".mjs": "javascript", ".cjs": "javascript", ".ts": "typescript",
    ".tsx": "tsx", ".go": "go", ".java": "java", ".rs": "rust",
    ".rb": "ruby", ".php": "php", ".c": "c", ".h": "c",
    ".cpp": "cpp", ".hpp": "cpp", ".cs": "c_sharp",
}
MAX_FILES = 2500
MAX_BYTES = 35_000_000
MAX_FILE_BYTES = 250_000
MAX_COMMITS = 120
MAX_COMMIT_FILES = 35
MAX_CLONE_BYTES = 180_000_000


class AnalysisError(ValueError):
    pass


def parse_repo_url(url: str) -> tuple[str, str]:
    """Reject private hosts, local paths, credentials, query strings and subpaths."""
    from urllib.parse import urlsplit

    try:
        parsed = urlsplit(url.strip())
        port = parsed.port
    except ValueError as exc:
        raise AnalysisError("Informe a URL HTTPS de um repositório público do GitHub.") from exc
    if (parsed.scheme != "https" or parsed.hostname != "github.com" or
            port is not None or parsed.username is not None or
            parsed.password is not None or parsed.query or parsed.fragment):
        raise AnalysisError("Use uma URL HTTPS direta em github.com/usuario/repositorio.")
    match = re.fullmatch(r"/([\w.-]+)/([\w.-]+?)(?:\.git)?/?", parsed.path)
    if not match or any(x in {".", ".."} for x in match.groups()):
        raise AnalysisError("A URL deve apontar para a raiz de um repositório GitHub.")
    return match.group(1), match.group(2)


def _run(args: list[str], cwd: Path | None = None, timeout: int = 35) -> bytes:
    try:
        p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout, check=False,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
                                "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_LFS_SKIP_SMUDGE": "1"})
    except subprocess.TimeoutExpired as exc:
        raise AnalysisError("O GitHub demorou demais para responder.") from exc
    if p.returncode:
        raise AnalysisError("Não foi possível ler o repositório público. Confira a URL e tente novamente.")
    return p.stdout


def _bounded_clone(args: list[str], destination: Path) -> None:
    """Bound disk use and wall time while checking out an untrusted public repository."""
    with tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=stderr,
                                   env={**os.environ, "GIT_TERMINAL_PROMPT": "0",
                                        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
                                        "GIT_LFS_SKIP_SMUDGE": "1"})
        start = time.monotonic()
        try:
            while process.poll() is None:
                if time.monotonic() - start > 90:
                    raise AnalysisError("O GitHub demorou demais para responder.")
                size = 0
                for folder, _, names in os.walk(destination):
                    for name in names:
                        try:
                            size += (Path(folder) / name).lstat().st_size
                        except OSError:
                            continue
                    if size > MAX_CLONE_BYTES:
                        raise AnalysisError("Este repositório ultrapassa o limite de análise de 180 MB.")
                time.sleep(0.2)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
        if process.returncode:
            raise AnalysisError("Não foi possível ler o repositório público. Confira a URL e tente novamente.")


def clone_public_repo(url: str, destination: Path) -> tuple[str, str]:
    owner, name = parse_repo_url(url)
    canonical = f"https://github.com/{owner}/{name}.git"
    _bounded_clone(["git", "-c", "protocol.file.allow=never", "-c", "protocol.ext.allow=never",
                    "clone", "--quiet", "--depth", str(MAX_COMMITS), "--single-branch", "--no-tags",
                    canonical, str(destination)], destination)
    return owner, name


def _scan(root: Path) -> tuple[dict[str, str], list[str]]:
    files: dict[str, str] = {}
    warnings: list[str] = []
    total = 0
    for folder, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", "target"}
                         and not (Path(folder) / d).is_symlink())
        for name in sorted(names):
            path = Path(folder) / name
            if path.is_symlink() or path.suffix.lower() not in LANGUAGES:
                continue
            size = path.stat().st_size
            if size > MAX_FILE_BYTES:
                continue
            total += size
            if len(files) >= MAX_FILES or total > MAX_BYTES:
                warnings.append("A análise foi limitada aos primeiros arquivos para manter a navegação rápida.")
                return files, warnings
            rel = path.relative_to(root).as_posix()
            try:
                files[rel] = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
    return files, warnings


IMPORT_NODE_TYPES = {
    "import_statement", "import_from_statement", "import_declaration",
    "lexical_declaration", "use_declaration", "using_directive",
    "preproc_include", "require_call", "call_expression",
}
IMPORT_RE = re.compile(
    r"(?:^\s*(?:from\s+([.\w/]+)\s+import\b|"
    r"(?:import|export)\s+.*?\bfrom\s*['\"]([^'\"]+)['\"]|"
    r"import\s+(?![^\n]*\bfrom\b)([\w./-]+)|"
    r"import\s*['\"]([^'\"]+)['\"]|use\s+([\w:]+)|"
    r"#include\s*[\"<]([^\">]+)[\">]|"
    r"(?:require|import)\s*\(\s*['\"]([^'\"]+)['\"]\s*\)|"
    r"require\s+['\"]([^'\"]+)['\"]|"
    r"import\s+['\"]([^'\"]+)['\"]|"
    r"['\"]([\w./-]+)['\"]))",
    re.MULTILINE,
)


def imports_from_source(source: str, language: str) -> tuple[set[str], bool]:
    """Parse with tree-sitter when available; retain a conservative lexical fallback."""
    parsed = False
    candidates = [source]
    try:
        from tree_sitter_language_pack import get_parser

        parser = get_parser(language)
        raw = source.encode("utf-8")
        root = parser.parse(raw).root_node
        chunks = []
        stack = [root]
        while stack:
            node = stack.pop()
            if node.type in IMPORT_NODE_TYPES:
                chunks.append(raw[node.start_byte:node.end_byte].decode("utf-8", errors="replace"))
                continue
            stack.extend(reversed(node.children))
        if chunks:
            candidates = chunks
        parsed = True
    except (ImportError, AttributeError, ValueError, TypeError, LookupError):
        pass
    found = set()
    for chunk in candidates:
        for match in IMPORT_RE.finditer(chunk):
            found.add(next(value for value in match.groups() if value))
    if not found and parsed:
        # Grammar node names vary across languages; handle constructs not selected above.
        for match in IMPORT_RE.finditer(source):
            found.add(next(value for value in match.groups() if value))
    return found, parsed


def resolve_import(source_path: str, imported: str, paths: set[str]) -> str | None:
    """Resolve only local imports; never invent dependencies on external packages."""
    parent = Path(source_path).parent
    spec = imported.strip()
    if not spec:
        return None
    if spec.startswith("crate::"):
        spec = spec.removeprefix("crate::")
    elif spec.startswith("self::"):
        spec = spec.removeprefix("self::")
    elif spec.startswith("super::"):
        spec = "../" + spec.removeprefix("super::")
    if spec.startswith(".") and not spec.startswith("./") and not spec.startswith("../"):
        # Python relative imports: .views / ..models
        level = len(spec) - len(spec.lstrip("."))
        base = parent
        for _ in range(level - 1):
            base = base.parent
        raw = base / spec[level:].replace(".", "/")
    elif spec.startswith("./") or spec.startswith("../"):
        raw = parent / spec
    else:
        raw = Path(spec.replace("::", "/").replace(".", "/"))
    normalized = Path(os.path.normpath(str(raw))).as_posix()
    if normalized.startswith("../") or normalized == "..":
        return None
    variants = [normalized, str(parent / normalized).replace("\\", "/")]
    for stem in variants:
        for suffix in ("", ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".java",
                       ".rs", ".rb", ".php", ".c", ".h", ".cpp", ".hpp", ".cs",
                       "/__init__.py", "/index.js", "/index.ts", "/index.tsx"):
            candidate = Path(os.path.normpath(stem + suffix)).as_posix()
            if candidate in paths and candidate != source_path:
                return candidate
    return None


def _history(root: Path, paths: set[str]) -> tuple[collections.Counter, collections.Counter, int]:
    changes: collections.Counter = collections.Counter()
    pairs: collections.Counter = collections.Counter()
    raw = _run(["git", "log", "--format=COMMIT:%H", "--name-only", "--no-renames", "-z",
                "-n", str(MAX_COMMITS)], cwd=root)
    commits = []
    current: list[str] = []
    for item in raw.decode("utf-8", errors="replace").split("\0"):
        # --format records may have a leading newline.
        item = item.strip("\n")
        if not item:
            continue
        if item.startswith("COMMIT:"):
            if current:
                commits.append(current)
            current = []
        else:
            current.append(item)
    if current:
        commits.append(current)
    for filenames in commits:
        included = sorted(set(filenames) & paths)
        for path in included:
            changes[path] += 1
        if len(included) > MAX_COMMIT_FILES:
            continue  # broad formatting commits do not indicate architectural affinity
        for i, source in enumerate(included):
            for target in included[i + 1:]:
                pairs[source, target] += 1
    return changes, pairs, len(commits)


def build_graph(files: dict[str, str], changes: collections.Counter | None = None,
                cochanges: collections.Counter | None = None, commits: int = 0,
                repo: dict | None = None, warnings: list[str] | None = None) -> dict:
    changes = changes or collections.Counter()
    cochanges = cochanges or collections.Counter()
    paths = set(files)
    dirs = set()
    for path in paths:
        ancestor = Path(path).parent
        while ancestor != Path("."):
            dirs.add(ancestor.as_posix())
            ancestor = ancestor.parent
    nodes = []
    for directory in sorted(dirs):
        nodes.append({"id": f"dir:{directory}", "label": Path(directory).name,
                      "path": directory, "kind": "module", "language": None,
                      "group": directory.split("/")[0], "size": 0, "coupling": 0, "changes": 0})
    edges = []
    for directory in sorted(dirs):
        parent = Path(directory).parent
        if parent != Path("."):
            edges.append({"source": f"dir:{parent.as_posix()}", "target": f"dir:{directory}",
                          "kind": "contains", "weight": 1})
    dependency_edges = set()
    parsed_count = 0
    for path, source in sorted(files.items()):
        language = LANGUAGES[Path(path).suffix.lower()]
        imported, parsed = imports_from_source(source, language)
        parsed_count += int(parsed)
        for spec in imported:
            target = resolve_import(path, spec, paths)
            if target:
                dependency_edges.add((path, target))
        nodes.append({"id": path, "label": Path(path).name, "path": path, "kind": "file",
                      "language": language, "group": path.split("/")[0],
                      "size": len(source.encode("utf-8")), "coupling": 0,
                      "changes": changes[path]})
        parent = Path(path).parent
        if parent != Path("."):
            edges.append({"source": f"dir:{parent.as_posix()}", "target": path,
                          "kind": "contains", "weight": 1})
    degrees: collections.Counter = collections.Counter()
    inbound: collections.Counter = collections.Counter()
    outbound: collections.Counter = collections.Counter()
    for source, target in sorted(dependency_edges):
        degrees[source] += 1
        degrees[target] += 1
        outbound[source] += 1
        inbound[target] += 1
        edges.append({"source": source, "target": target, "kind": "imports", "weight": 1})
    shared = []
    for (source, target), count in cochanges.most_common(200):
        if source not in paths or target not in paths or count < 2:
            continue
        confidence = round(count / max(changes[source], changes[target], 1), 3)
        shared.append({"source": source, "target": target, "count": count, "confidence": confidence})
        edges.append({"source": source, "target": target, "kind": "cochange", "weight": count})
    hotspots = []
    for node in nodes:
        if node["kind"] == "file":
            path = node["path"]
            node["coupling"] = degrees[path]
            if degrees[path] > 0:
                hotspots.append({"path": path, "score": inbound[path] * 2 + outbound[path],
                                 "dependencies": outbound[path], "dependents": inbound[path],
                                 "change_count": changes[path]})
    hotspots.sort(key=lambda item: (-item["score"], -item["change_count"], item["path"]))
    if not parsed_count and files:
        warnings = [*(warnings or []), "Tree-sitter indisponível; dependências identificadas por padrões de importação."]
    repo = repo or {"name": "demo", "owner": "LuminaDocs", "url": ""}
    stats = {"files": len(files), "modules": len(dirs), "links": len(dependency_edges),
             "commits": commits}
    return {"repo": repo, "nodes": nodes, "edges": edges, "stats": stats,
            "summary": {**stats, "hotspots": len(hotspots), "cochange_pairs": len(shared),
                        "parsing": "tree-sitter" if parsed_count else "fallback"},
            "hotspots": hotspots[:20], "cochanges": shared, "warnings": warnings or []}


def analyze_url(url: str) -> dict:
    owner, name = parse_repo_url(url)
    with tempfile.TemporaryDirectory(prefix="luminadocs-") as tmp:
        root = Path(tmp) / "repo"
        clone_public_repo(url, root)
        files, warnings = _scan(root)
        if not files:
            warnings.append("Nenhum arquivo de linguagem suportada foi encontrado.")
        changes, pairs, commits = _history(root, set(files))
        return build_graph(files, changes, pairs, commits,
                           {"name": name, "owner": owner,
                            "url": f"https://github.com/{owner}/{name}"}, warnings)


def demo_graph() -> dict:
    files = {
        "src/app.py": "from .routes import router\nfrom .store import DB\n",
        "src/routes.py": "from .service import render\nfrom .store import DB\n",
        "src/service.py": "from .store import DB\n",
        "src/store.py": "class DB: pass\n",
        "tests/test_service.py": "from src.service import render\n",
    }
    changes = collections.Counter({"src/routes.py": 9, "src/service.py": 7, "src/store.py": 5,
                                   "src/app.py": 3, "tests/test_service.py": 6})
    pairs = collections.Counter({("src/routes.py", "src/service.py"): 5,
                                 ("src/service.py", "tests/test_service.py"): 4})
    return build_graph(files, changes, pairs, 18,
                       {"owner": "luminadocs", "name": "atlas-demo",
                        "url": "https://github.com/luminadocs/atlas-demo"})
