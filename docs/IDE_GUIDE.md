<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Drishti GenUI Sample in PyCharm, IntelliJ IDEA and VS Code

How to run, test and debug the sample from the three IDEs. The sample is Python only (FastAPI, plain JavaScript, vendored libraries; no build step), so
**PyCharm is the home**; IntelliJ IDEA reads the same launchers when it has the Python plugin; VS Code has the same actions in a workspace file. The
platform's one launcher standard applies: launchers are named `GenUI: <verb> [<what>]`, live as ordinary `*.run.xml` files in the visible folder
**`run-configs/`** (no `.idea` is checked in) and use only Python (no `.exe`, no shell script). VS Code uses the visible workspace file
**`drishti-genui-sample.code-workspace`**, not a hidden `.vscode/` folder, with tasks and launch entries of the same names. Installing the app:
[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md); the suites the launchers run: [QA_GUIDE.md](QA_GUIDE.md).

## Contents

1. [One-time setup](#1-one-time-setup)
2. [The launchers](#2-the-launchers)
3. [PyCharm](#3-pycharm)
4. [IntelliJ IDEA](#4-intellij-idea)
5. [Visual Studio Code](#5-visual-studio-code)
6. [Debugging the app and the page](#6-debugging-the-app-and-the-page)
7. [A first hour](#7-a-first-hour)
8. [When something does not work](#8-when-something-does-not-work)

## 1. One-time setup

1. **A Python 3.10 or newer** (tested on 3.13) that already has the application's libraries (`fastapi`, `uvicorn`, `pyyaml`, `jsonschema`, `jinja2`)
   and, for the tests, `pytest` and `httpx` ([DEPLOYMENT_GUIDE.md section 1](DEPLOYMENT_GUIDE.md#1-prepare-your-environment), [QA_GUIDE.md section 1](QA_GUIDE.md#1-before-you-start)).
   **Nothing here creates a virtual environment or installs a library.** If you want an isolated Python, make it yourself and choose it as the interpreter.
2. For the browser tests: Node.js on the `PATH` and Playwright with Chromium (your own install, once: `python3 -m playwright install chromium`).
3. **Secrets for the live agent and a Drishti connection** go in the environment of the IDE or of one launcher (*Run, Edit Configurations, Environment
   variables*), never in a file you commit: `ANTHROPIC_API_KEY` (or the variable your `model.api_key_env` names), `GENUI_APP_DRISHTI_TOKEN`.

## 2. The launchers

| Launcher | Does | PyCharm and IntelliJ folder | VS Code |
|---|---|---|---|
| `GenUI: run app` | `run.py`: the sample on the address in `config.yaml` (`http://127.0.0.1:8765/`) | **PyCharm-genui-run** | task and debug entry |
| `GenUI: run app (port 9000, browser compiler)` | `run.py --port 9000 --compiler browser`: another port, the page compiles | PyCharm-genui-run | task and debug entry |
| `GenUI: run app (live agent)` | `run.py` with `GENUI_APP_AGENT=live`: a real model | PyCharm-genui-run | task and debug entry |
| `GenUI: test (everything)` | `pytest -q` | **PyCharm-genui-test** | task and debug entry |
| `GenUI: test (quick: no browser)` | the guard, sign-in, links, MCP, data and examples tests | PyCharm-genui-test | task and debug entry |
| `GenUI: test (Drishti links)` | `test_drishti_live.py` and `test_links.py`, against a stub Drishti | PyCharm-genui-test | task and debug entry |
| `GenUI: test (browser)` | the Playwright files (needs Node.js and Chromium) | PyCharm-genui-test | task and debug entry |
| `GenUI: perf smoke` | `test_perf_smoke.py`: the benchmark produces its numbers | PyCharm-genui-test | task and debug entry |

Every launcher file begins with a comment saying what it does and when to use it. The working folder is the repository root; the interpreter is the
project's. The run launchers print the address on their first line.

## 3. PyCharm

1. **File, Open**, choose the repository folder. When PyCharm offers *Create a new virtual environment*, press **Cancel**.
2. *Settings, Project, Python Interpreter, Add Interpreter, Existing*: choose the Python of section 1.
3. The drop-down at the top right lists the launchers by folder: **PyCharm-genui-run** and **PyCharm-genui-test**.
4. Press **GenUI: run app** (Shift+F10). **You should see** `Drishti GenUI Sample: http://127.0.0.1:8765/  (Ctrl-C to stop)` in the Run window; open it,
   sign in, click an example. The red square stops it.
5. Press **GenUI: test (quick: no browser)**. **You should see** `N passed` and no failure. Then **GenUI: test (everything)** when Node.js and Playwright
   are in place; a skipped file names what it lacks.
6. **Settings** you change often are in `config.yaml` (the agent, the model, the Drishti connection, the links): edit it in the editor, stop and run again.

## 4. IntelliJ IDEA

IntelliJ IDEA Ultimate has Python support built in; Community needs the *Python Community Edition* plugin. Without it the Python launchers appear
under *Unknown* and do not run: use PyCharm. With it:

1. **File, Open** the repository folder. *File, Project Structure, SDKs, Add SDK, Python SDK, Existing*: choose the Python of section 1 (never "new
   virtual environment").
2. The launchers of `run-configs/` are in the drop-down, in the same two folders as in PyCharm. Run and debug them as there.
3. The sample has no Java and no Maven: nothing else is imported.

## 5. Visual Studio Code

1. **File, Open Workspace from File**, choose `drishti-genui-sample.code-workspace`; accept the recommended extensions (Python, Debugpy, Pylance, YAML).
2. **Python: Select Interpreter** and choose the Python of section 1.
3. **Terminal, Run Task** lists the eight `GenUI:` tasks (the same names). **Run and Debug** (Ctrl+Shift+D) lists the same eight as debug entries: pick
   `GenUI: run app` and press F5. Breakpoints in `app/` work.
4. The **Testing** view discovers `tests/` with pytest (`python.testing.pytestEnabled`); run or debug one test from its gutter.
5. On Windows the tasks run in PowerShell with `py -3.13`; elsewhere with `python3`. Secrets come from the environment you start VS Code from.

## 6. Debugging the app and the page

- **The server:** debug `GenUI: run app`. Good places to stop: `app/planner.py` (`answer`, the mock agent), `app/mcp.py` (the five tools), `app/agent.py`
  (the live loop), `app/views.py` (a computed table, per filter), `app/dpclient.py` (the Drishti calls). Reload is off by design: stop and start after a
  change.
- **The page:** the browser's developer tools. The scripts are in `static/` (`app.js`, `board.js`, `activity.js`, ...) and load as ordinary files; the
  page's policy forbids inline script and `eval`, so a console snippet that does either is refused.
- **A test:** debug one test (gutter or the Testing view). The browser tests run Chromium headless; to watch one, set `headless=False` on its launch
  line while you debug and take it out before you commit.
- **A new example:** [REFERENCE.md](REFERENCE.md) (*Add an example*) lists the three steps (a view in `app/views.py`, a recipe in `app/recipes.py`, then the tests).

## 7. A first hour

| Step | Where | You should see |
|---|---|---|
| Choose the interpreter | PyCharm, IntelliJ or VS Code | the libraries import (`python3 -c "import fastapi, uvicorn, yaml, jsonschema, jinja2"`) |
| `GenUI: test (quick: no browser)` | any IDE | `N passed`, none failed |
| `GenUI: run app` | any IDE | the address printed; the sign-in page; the gallery after sign-in |
| Ask the first example | the page | a KPI; **Agent trace** with five tool calls; the activity sidebar filling |
| `GenUI: test (browser)` | any IDE | `N passed` (or skips naming Node.js or Playwright) |
| Put a token in the environment and set `drishti.data_protocol` | `config.yaml`, then rerun | no banner; links go to Drishti ([QA_GUIDE.md check 18](QA_GUIDE.md#5-the-manual-checks)) |

## 8. When something does not work

| What you see | Cause and fix |
|---|---|
| *No module named 'fastapi'* (or another) in the Run window | the project's interpreter is not the one you prepared: *Settings, Project, Python Interpreter* |
| *No module named pytest* | the same Python lacks `pytest`; install it with your own command |
| the test launchers are under *Unknown* in IntelliJ | no Python plugin: add it, or use PyCharm |
| *Address already in use* | another copy holds 8765: use `GenUI: run app (port 9000, browser compiler)`, or stop the other by its exact process |
| a browser file is skipped | Playwright or Node.js is missing: [QA_GUIDE.md section 1](QA_GUIDE.md#1-before-you-start) |
| the live launcher says a variable is missing | export the variable `model.api_key_env` names in the launcher's environment |
| a launcher is missing from the list | the folder is `run-configs/`: reopen the project |
