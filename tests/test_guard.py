# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The application is standalone: no import from, and no reference to, Drishti server code or Drishti URLs outside vendor/; and the page
loads nothing from outside this folder."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {"vendor", "__pycache__", ".pytest_cache"}
FORBIDDEN = [
    r"drishti-platform", r"drishti-console(?!-look)", r"drishti_server", r"drishti\.server", r"from drishti\b", r"import drishti\b",
    r"\b(18480|18791|18792|17480)\b", r"drishti\.py", r"drishti\.(com|io|net|org|finance|ai)\b", r"localhost:8080", r"IdeaProjects",
]
SELF = Path(__file__).name
OTHER_GUARDS = {"test_no_machine_paths.py"}        # a guard that must name what it forbids
# Published or deployment text that must name the platform (by name, each with its reason; the application's own code and pages are never exempt):
EXEMPT = {
    "MEDIUM_POST.md": "the owner's published write-up (Medium), unchanged since its publication; it names the platform repositories",
    "MEDIUM_POST.html": "the same write-up as HTML",
    "LINKEDIN_POST.md": "the owner's published LinkedIn post, unchanged since its publication; it names the platform",
    "LINKEDIN_POST.html": "the same post as HTML",
    "WINDOWS_DEPLOYMENT.md": "the Windows walkthrough: it links to the framework's walkthrough and names its wheel pack and the optional live-data address of a Drishti server (documentation, not code)",
}


def own_files():
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP) and p.suffix in (".py", ".js", ".mjs", ".html", ".css", ".yaml", ".md", ".txt") and p.name != SELF and p.name not in OTHER_GUARDS and p.name not in EXEMPT:
            yield p


def test_no_drishti_server_code_or_url_anywhere_but_vendor():
    bad = []
    for p in own_files():
        text = p.read_text(encoding="utf-8", errors="replace")
        for pat in FORBIDDEN:
            for m in re.finditer(pat, text):
                bad.append(f"{p.relative_to(ROOT)}: {m.group(0)}")
    assert not bad, bad


def test_the_page_loads_nothing_from_outside():
    bad = []
    for p in [q for q in list((ROOT / "static").glob("*")) + list((ROOT / "templates").glob("*")) if q.is_file()]:
        for m in re.finditer(r"""(?:src|href)\s*=\s*["'](https?:)?//[^"']+|url\(\s*["']?https?://|import\s*\(?\s*["']https?://|fetch\(\s*["']https?://""", p.read_text(encoding="utf-8")):
            bad.append(f"{p.name}: {m.group(0)}")
    assert not bad, bad


def test_no_inline_script_no_eval_in_the_page():
    for p in list((ROOT / "static").glob("*.html")) + list((ROOT / "templates").glob("*.html")):
        t = p.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>\s*\S", t), p.name
        assert not re.search(r"\son[a-z]+\s*=", t), p.name
    for p in (ROOT / "static").glob("*.js"):
        assert not re.search(r"\beval\s*\(|new Function\s*\(", p.read_text(encoding="utf-8")), p.name


def test_the_console_look_is_vendored_not_imported():
    """The look is files under vendor/drishti-console-look/ (recorded in VENDOR.md); templates draw their own markup and name nothing
    of the product literally."""
    assert (ROOT / "vendor/drishti-console-look/css/drishti_nav.css").is_file()
    assert "drishti-console-look" in (ROOT / "vendor/VENDOR.md").read_text(encoding="utf-8")
    for p in (ROOT / "templates").glob("*.html"):
        t = p.read_text(encoding="utf-8")
        assert "Drishti GenUI Sample" not in t, p.name                  # the product name comes from config.yaml
        assert "Ashutosh" not in t.replace("Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.", ""), p.name


def test_every_file_has_the_copyright_header():
    missing = []
    for p in own_files():
        if p.suffix in (".py", ".js", ".mjs", ".html", ".css", ".yaml"):
            head = p.read_text(encoding="utf-8", errors="replace")[:400]
            if "Copyright (c) 2026 Ashutosh Sinha" not in head:
                missing.append(str(p.relative_to(ROOT)))
    assert not missing, missing


def test_file_size_cap():
    big = [str(p.relative_to(ROOT)) for p in own_files() if len(p.read_text(encoding="utf-8", errors="replace").splitlines()) > 2500]
    assert not big, big


def test_only_the_allowed_python_dependencies_are_imported():
    allowed = {"fastapi", "uvicorn", "yaml", "jsonschema", "starlette", "pydantic", "jinja2"}
    stdlib = {"__future__", "argparse", "asyncio", "collections", "contextlib", "copy", "dataclasses", "datetime", "difflib", "functools", "json", "logging", "math", "os", "pathlib", "queue", "random",
              "re", "secrets", "hmac", "hashlib", "base64", "urllib", "shutil", "socket", "subprocess", "sys", "threading", "time", "typing", "uuid"}
    local = {"app", "perf", "drishti_rachana", "drishti_rachana_genui"}
    seen = set()
    for p in (ROOT / "app").glob("*.py"):
        for m in re.finditer(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", p.read_text(encoding="utf-8"), re.M):
            seen.add(m.group(1))
    extra = seen - allowed - stdlib - local - {"py_mini_racer"}
    assert not extra, extra


def test_no_address_pattern_in_app_code():
    """The owner's rule: no hard-coded URL anywhere. App code (Python, scripts, templates) writes no `/v/` entity route and no http(s) URL; where a
    record opens comes from the data host's link map, and the one pattern this app owns is config.yaml's links.entity."""
    bad = []
    files = list((ROOT / "app").glob("*.py")) + list((ROOT / "static").glob("*.js")) + list((ROOT / "templates").glob("*.html")) + [ROOT / "run.py"]
    for p in files:
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0] if p.suffix == ".py" else line
            if re.search(r"""https?://|['"`(]/v/|/v/\{""", code):
                bad.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()[:80]}")
    assert not bad, bad


def test_no_file_names_a_dev_vendor_path_and_every_named_version_is_vendored():
    """A reference to /vendor/drishti-elements/<version>/ must name a released folder that exists: no `-dev` paths, in any text file (JSON results included).
    A recorded perf run and the changelog are history: they may name an earlier folder, never a `-dev` one."""
    pat = re.compile(r"drishti-elements/(\d+\.\d+\.\d+[A-Za-z0-9.\-]*)")
    bad = []
    for p in ROOT.rglob("*"):
        parts = set(p.relative_to(ROOT).parts)
        if not p.is_file() or "vendor" in parts or "__pycache__" in parts or ".git" in parts or p.name == SELF:
            continue
        if p.suffix not in (".py", ".js", ".mjs", ".html", ".css", ".yaml", ".md", ".txt", ".json"):
            continue
        for m in pat.finditer(p.read_text(encoding="utf-8", errors="replace")):
            history = ("perf" in parts and "results" in parts      # a recorded run names the folder it was served from then,
                       or p.name == "CHANGELOG.md")                # and a released entry the folder it vendored then
            if "-dev" in m.group(1) or (not history and not (ROOT / "vendor" / "drishti-elements" / m.group(1)).is_dir()):
                bad.append(f"{p.relative_to(ROOT)}: {m.group(0)}")
    assert not bad, sorted(set(bad))[:20]
