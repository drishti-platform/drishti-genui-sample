<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Drishti GenUI Sample 1.2.2: Windows deployment walkthrough

One path, numbered, copy-pasteable PowerShell, from a Windows PC with Python to the sample running in your browser, with the checks. **No `.exe` is placed on the machine**: the sample is
one Python program (`py -3.13 run.py`) with five libraries; it needs **no Java, no Drishti, no build and no network** to start. It belongs to the i10a platform release (it vendors Rachana 1.7.0 and
Elements 3.8.1); it does not depend on a framework install, and the framework walkthrough's steps are not part of it. The reference for every option is the [deployment guide](DEPLOYMENT_GUIDE.md);
the framework's walkthrough, if you also install Drishti, is
[WINDOWS_DEPLOYMENT_i10a.md](https://github.com/drishti-platform/drishti/blob/main/docs/WINDOWS_DEPLOYMENT_i10a.md).

**Tags.** The release is `v1.2.2`, created with the i10a release. Steps that need it say **After the release is tagged**; before that, use the `i10/develop` branch of this repository, which is the same
source unreleased.

**Conventions.** `C:\genui-sample` is the install folder. One PowerShell window for the whole walkthrough.

## 1. Python

```powershell
py -3.13 --version        # Python 3.13.x (3.10 or newer works)
```

If `py` is not found, ask for the python.org installer once (it adds the `py` launcher). The sample never makes a virtual environment and never installs a library for you.

## 2. Get the release

**After the release is tagged**: download the source archive of the tag `v1.2.2` from the repository's release page (`drishti-genui-sample-1.2.2.zip`; its folder inside is `drishti-genui-sample-1.2.2`).
Before the tag: the archive of the branch `i10/develop` (`drishti-genui-sample-i10-develop.zip`, folder `drishti-genui-sample-i10-develop`), from the repository page's *Code, Download ZIP*.

```powershell
Expand-Archive "$env:USERPROFILE\Downloads\drishti-genui-sample-1.2.2.zip" -DestinationPath C:\
Rename-Item C:\drishti-genui-sample-1.2.2 C:\genui-sample
cd C:\genui-sample
dir
```

*You should see* `run.py`, `config.yaml`, `app`, `static`, `templates`, `vendor`, `tests` and `requirements.txt`. (Changing the archive name: use the one you downloaded and rename its folder to `C:\genui-sample`.)

## 3. The five libraries

The sample needs `fastapi`, `uvicorn`, `pyyaml`, `jsonschema` and `jinja2` in the Python you run it with. First look; a machine that already built Drishti (framework walkthrough, step 6) has them:

```powershell
py -3.13 -c "import fastapi, uvicorn, yaml, jsonschema, jinja2; print('libraries ok')"
```

If an import error names a missing library, install them yourself from the wheel pack of the platform release, offline (the pack holds all five):

```powershell
py -3.13 -m pip install --no-index --find-links "C:\drishti-wheels" fastapi uvicorn pyyaml jsonschema jinja2
```

(`C:\drishti-wheels` is where the framework walkthrough unpacks `drishti-platform-i10a-wheels-windows-x64-py313.zip`.) With the company's package index and no pack: `py -3.13 -m pip install -r requirements.txt`.
Optional, for compiling Sutras on the server instead of in the page: `py -3.13 -m pip install mini-racer`; without it the line `mini-racer not installed ... falling back to the browser check` is normal.

## 4. Run

```powershell
cd C:\genui-sample
py -3.13 run.py
```

*You should see* `Drishti GenUI Sample: http://127.0.0.1:8765/  (Ctrl-C to stop)`. To be reached from other machines: `py -3.13 run.py --host 0.0.0.0 --port 8765` (and allow the port in the Windows firewall for
private networks). `--port 9000` names another port.

## 5. Check it

| ☐ | Check | You should see |
|---|---|---|
| ☐ | in a second window: `(Invoke-WebRequest http://127.0.0.1:8765/healthz -UseBasicParsing).Content` | `{"ok":true,"compiler":{…}}` |
| ☐ | open `http://127.0.0.1:8765/` | the sign-in page; it says the users are demo credentials |
| ☐ | sign in as `admin`, password `admin123` | the gallery of numbered example cards |
| ☐ | click example 1, *What's the firm's 1-day 99% VaR today?* | a KPI paints within a second; **Agent trace** shows the five tool calls |
| ☐ | the header chip | the compiler in use: `browser` without `mini-racer`, `v8` with it |
| ☐ | a trade id on a screen | it is a link, to this app's own page `/e/trade/<id>` |
| ☐ | `Ctrl-C` in the first window | the process ends within about five seconds |

**Change both passwords** in `config.yaml` (`auth.users`) before anyone else can reach the app, and give the file to your account only (remove other users' access in the file's *Properties, Security*).
Everything else (agent mock or live, model, MCP, Drishti connection, links) is in `config.yaml`; the deployment guide's [section 3](DEPLOYMENT_GUIDE.md#3-configure) says each setting.

## 6. Connect it to Drishti (optional)

With a Drishti server running (the framework walkthrough, step 9, or Banking's), create a personal token in the Drishti console (**My account, API tokens**, scope `read`), then in the window that runs the sample:

```powershell
$env:GENUI_APP_DRISHTI_TOKEN = "<the token>"
$env:GENUI_APP_DRISHTI_DATA_PROTOCOL = "http://<host>:18480/api/v1/rdp"
py -3.13 run.py
```

*You should see* `http://127.0.0.1:8765/api/drishti/status` (signed in) answer `{"configured": true, "ok": true, …}` and no banner. A refused token or an unreachable Drishti shows the banner *Drishti not reachable: using sample data*.

## 7. Run it as a task, upgrade, stop

A scheduled task with no service wrapper: [deployment guide, section 6](DEPLOYMENT_GUIDE.md#6-run-it-as-a-service). **Upgrade:** stop it (`Ctrl-C`), keep `config.yaml`, unpack the new archive beside the old folder, copy `config.yaml` into it,
run step 4. The application keeps no state outside `config.yaml`: boards and sessions live in memory.

## 8. When something stops

| You see | Why, and the fix |
|---|---|
| `py` is not recognised | Python is not installed with the launcher |
| `ModuleNotFoundError` for one of the five | step 3 |
| `Address already in use` | another program holds 8765: `py -3.13 run.py --port 9000` |
| the page loads, the cards stay empty | a browser blocking its own scripts for the address you typed: use the address of the first line, `http://127.0.0.1:8765/` |
| a Drishti banner you did not expect | `GENUI_APP_DRISHTI_*` is set in this window: `Remove-Item Env:GENUI_APP_DRISHTI_TOKEN, Env:GENUI_APP_DRISHTI_DATA_PROTOCOL` |
