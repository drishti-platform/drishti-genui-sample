#!/usr/bin/env python3
# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""Re-vendor the application's libraries from sibling checkouts, mechanically (the one script of this folder that reaches outside it,
and only through the paths you give it):

    python vendor/refresh.py --rachana PATH_TO_RACHANA_CHECKOUT --elements PATH_TO_ELEMENTS_CHECKOUT [--elements-dist DIST_FOLDER]
                             [--console-look PATH_TO_CONSOLE_CHECKOUT] [--as-version X.Y.Z]

  --rachana         a checkout of the Rachana repository: its JavaScript bundles, runtime sources, Python package, GenUI kit, libraries
                    (core, finance, ops) and the language tables are copied under vendor/rachana/
  --elements        a checkout of the Drishti Elements repository: its release tree (tools/elements/cli.py dist) and the one-file pack
                    (cli.py pack --libs all --maps --data) are built into a scratch folder and copied, whole, under
                    vendor/drishti-elements/<version>/ (the older version folder is removed)
  --elements-dist   use a release tree already built by `cli.py dist` (and its sibling pack folder, if any) instead of building one

  --console-look   a checkout of the Drishti console (its folder that holds web/): the style sheets, scripts, brand images, Bootstrap, Bootstrap
                    Icons and fonts that draw the console's chrome and themes are copied unchanged under vendor/drishti-console-look/. Read-only
                    on the checkout; no console code is imported (see vendor/VENDOR.md)

It records what it copied (repository, branch, commit, date) in vendor/VERSIONS.json; update vendor/VENDOR.md's table from it. Nothing is
installed and nothing is fetched from a network: both inputs are folders you already have."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBRARIES = None      # every folder of the checkout's libraries/ (core, finance, ops, ai, ...)


def git(repo: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def replace(src: Path, dst: Path, ignore=None) -> None:
    if dst.exists():
        shutil.rmtree(dst) if dst.is_dir() else dst.unlink()
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, ignore=ignore) if src.is_dir() else shutil.copy2(src, dst)


def clean(_dir, names):
    return [n for n in names if n in ("__pycache__", ".pytest_cache") or n.endswith(".pyc")]


def vendor_rachana(r: Path) -> dict:
    out = HERE / "rachana"
    need = [r / "js/packages/rachana/src", r / "python/src/drishti_rachana/bundle/rachana.runtime.js", r / "python/src/drishti_rachana/bundle/rachana.tools.js",
            r / "python/src/drishti_rachana/bundle/SHA256SUMS", r / "tools/sajha/drishti_rachana_genui", r / "tools/sajha/schemas", r / "libraries", r / "LICENSE"]
    missing = [str(p) for p in need if not p.exists()]
    if missing:
        sys.exit("not a Rachana checkout, missing: " + ", ".join(missing))
    # the newest RELEASED language level, as the release headings of Rachana's CHANGELOG name it (the language table may carry a draft level)
    released = re.findall(r"^## \d+\.\d+\.\d+ \([0-9-]+\): language level (1\.\d+)$", (r / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    if not released:
        sys.exit("no release heading in the Rachana CHANGELOG.md names a language level")
    replace(r / "js/packages/rachana/src", out / "js/src")
    (out / "js/bundle").mkdir(parents=True, exist_ok=True)
    for f in ("rachana.runtime.js", "rachana.tools.js", "SHA256SUMS"):
        shutil.copy2(r / "python/src/drishti_rachana/bundle" / f, out / "js/bundle" / f)
    replace(r / "python/src/drishti_rachana", out / "python/drishti_rachana", ignore=lambda d, n: clean(d, n) + (["bundle"] if Path(d).name == "drishti_rachana" else []))
    replace(r / "tools/sajha/drishti_rachana_genui", out / "kit/drishti_rachana_genui", ignore=clean)
    replace(r / "tools/sajha/schemas", out / "kit/schemas")
    if (out / "libraries").exists():
        shutil.rmtree(out / "libraries")
    for lib in sorted(d for d in (r / "libraries").iterdir() if d.is_dir()):
        replace(lib, out / "libraries" / lib.name)
    (out / "spec").mkdir(exist_ok=True)
    for f in ("rachana.lang.json", "sutra.schema.json"):
        shutil.copy2(r / "spec/1" / f, out / "spec" / f)
    shutil.copy2(r / "LICENSE", out / "LICENSE")
    return {"repository": "drishti-rachana", "path_given": r.name, "branch": git(r, "rev-parse", "--abbrev-ref", "HEAD"), "commit": git(r, "rev-parse", "HEAD"),
            "language_level": released[0],
            "python_package_version": next((ln.split('"')[1] for ln in (r / "python/pyproject.toml").read_text().splitlines() if ln.startswith("version")), "")}


def vendor_elements(e: Path | None, dist: Path | None, as_version: str = "") -> dict:
    scratch = Path(tempfile.mkdtemp(prefix="genui-elements-"))
    try:
        if dist is None:
            cli = e / "tools/elements/cli.py"
            if not cli.is_file():
                sys.exit(f"not an Elements checkout: {cli} is missing")
            subprocess.run([sys.executable, str(cli), "dist", "--out", str(scratch / "dist")], check=True)
            dist = scratch / "dist"
            version = as_version or next(d for d in dist.iterdir() if d.is_dir()).name.replace("drishti-elements-", "")
            subprocess.run([sys.executable, str(cli), "pack", "--libs", "all", "--maps", "--data", "--label", version, "--out", str(scratch / "pack")], check=True)
            pack = scratch / "pack"
        else:
            pack = dist.parent / "pack"
        tree = next(d for d in dist.iterdir() if d.is_dir() and d.name.startswith("drishti-elements-"))
        built_says = tree.name.replace("drishti-elements-", "")
        version = as_version or built_says         # --as-version: the folder (and the pack's label) of a build the train has not yet numbered; see README "Maintainer notes"
        target = HERE / "drishti-elements"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(tree, target / version)
        for f in ("drishti-elements.js", "drishti-elements.css", "drishti-elements-pack.json"):    # the one-file pack the page loads, beside the whole tree
            if (pack / f).is_file():
                shutil.copy2(pack / f, target / version / f)
        return {"repository": "drishti-elements", "version": version, "branch": git(e, "rev-parse", "--abbrev-ref", "HEAD") if e else "",
                "commit": git(e, "rev-parse", "HEAD") if e else "",
                **({"built_says": built_says, "pending_tag": "v" + version} if as_version and as_version != built_says else {})}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


LOOK_CSS = ("theme", "terminal", "layout", "nav", "gradients", "controls", "touch", "phone")
LOOK_FILES = [("web/static/js/drishti_theme-init.js", "js/drishti_theme-init.js"), ("web/static/img/drishti_mark.svg", "img/drishti_mark.svg"),
              ("web/static/img/icons/drishti_favicon.svg", "img/icons/drishti_favicon.svg"), ("web/static/img/icons/drishti_favicon.ico", "img/icons/drishti_favicon.ico"),
              ("web/static/img/icons/drishti_apple-touch-icon.png", "img/icons/drishti_apple-touch-icon.png")]
LOOK_TREES = [("web/static/vendor/bootstrap", "bootstrap"), ("web/static/vendor/bootstrap-icons", "bootstrap-icons"), ("web/static/vendor/fonts", "fonts")]


def vendor_console_look(c: Path) -> dict:
    """The console's look (chrome style sheets, theme bootstrap script, brand images, Bootstrap, icons, fonts), copied unchanged. Served at
    /static/vendor/ so the console sheets' own absolute font URLs (/static/vendor/fonts/...) resolve as they are."""
    out = HERE / "drishti-console-look"
    need = [c / "web/static/css" / f"drishti_{n}.css" for n in LOOK_CSS] + [c / s for s, _ in LOOK_FILES] + [c / s for s, _ in LOOK_TREES]
    missing = [str(p) for p in need if not p.exists()]
    if missing:
        sys.exit("not a Drishti console checkout, missing: " + ", ".join(missing))
    if out.exists():
        shutil.rmtree(out)
    for n in LOOK_CSS:
        (out / "css").mkdir(parents=True, exist_ok=True)
        shutil.copy2(c / "web/static/css" / f"drishti_{n}.css", out / "css" / f"drishti_{n}.css")
    for src, dst in LOOK_FILES:
        (out / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(c / src, out / dst)
    for src, dst in LOOK_TREES:
        shutil.copytree(c / src, out / dst)
    return {"repository": "drishti (console)", "path_given": c.name, "branch": git(c, "rev-parse", "--abbrev-ref", "HEAD"), "commit": git(c, "rev-parse", "HEAD")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rachana", type=Path)
    ap.add_argument("--elements", type=Path)
    ap.add_argument("--elements-dist", type=Path)
    ap.add_argument("--console-look", type=Path)
    ap.add_argument("--as-version", default="", help="name the Elements folder (and the pack's label) this version, for a build the train has not numbered yet (3.7.0 before its tag)")
    a = ap.parse_args()
    if not (a.rachana or a.elements or a.elements_dist or a.console_look):
        ap.error("give --rachana, --elements and/or --console-look")
    record = {"date": time.strftime("%Y-%m-%d")}
    if a.rachana:
        record["rachana"] = vendor_rachana(a.rachana.resolve())
    if a.elements or a.elements_dist:
        record["elements"] = vendor_elements(a.elements.resolve() if a.elements else None, a.elements_dist.resolve() if a.elements_dist else None, a.as_version)
    if a.console_look:
        record["console_look"] = vendor_console_look(a.console_look.resolve())
    path = HERE / "VERSIONS.json"
    old = json.loads(path.read_text()) if path.is_file() else {}
    path.write_text(json.dumps({**old, **record}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    print("done: run the tests (pytest), then update vendor/VENDOR.md from VERSIONS.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
