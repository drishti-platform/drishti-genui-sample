<!-- Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved. -->
# Drishti GenUI Sample: deployment guide

How to install, configure, run, verify and upgrade the sample on Linux, Windows and macOS. The sample is **one standalone FastAPI application**: no build
step, no database, no network needed to start. For the checks after an install see [QA_GUIDE.md](QA_GUIDE.md); for working on the code from an IDE,
[IDE_GUIDE.md](IDE_GUIDE.md); for what the sample shows, the [README](../README.md).

## Contents

1. [Prepare your environment](#1-prepare-your-environment)
2. [Install](#2-install)
3. [Configure](#3-configure)
4. [Run](#4-run)
5. [Verify](#5-verify)
6. [Run it as a service](#6-run-it-as-a-service)
7. [Behind HTTPS](#7-behind-https)
8. [Upgrade and roll back](#8-upgrade-and-roll-back)
9. [When something stops](#9-when-something-stops)

## 1. Prepare your environment

| Need | Linux | Windows 10/11, Server 2019+ | macOS 13+ |
|---|---|---|---|
| **Python 3.10 or newer** (tested on 3.13) | the distribution's `python3` | python.org's installer (it adds the `py` launcher) | `brew install python@3.13` |
| **Five libraries** in that Python: `fastapi`, `uvicorn`, `pyyaml`, `jsonschema`, `jinja2` | your own `pip` command | the same | the same |
| Optional: `mini-racer` | compile Sutras on the server (`compiler.server: v8`); without it the page compiles | the same | the same |
| A browser | any current one | any current one | any current one |

The application **installs nothing and creates no virtual environment**: it runs in the Python you point it at. If you want an isolated Python, make
it yourself and run the commands below with its interpreter; the sample never does. No `.exe` is needed on Windows beyond Python itself, and the
page loads nothing from the internet (every library is vendored under `vendor/`), so an offline machine works.

```bash
python3 --version        # Python 3.10 or newer      (Windows: py -3.13 --version)
python3 -c "import fastapi, uvicorn, yaml, jsonschema, jinja2; print('libraries ok')"
```

If a library is missing, the import error names it; install the ones in `requirements.txt` into your Python with your own command, for example
`python3 -m pip install -r requirements.txt` (`py -3.13 -m pip install -r requirements.txt` on Windows). On an offline machine, pip from a folder of wheels
you carried in (`--no-index --find-links <folder>`).

## 2. Install

The release is a folder; there is nothing to compile. Release 1.2.2 (tag `v1.2.2`; the tag is created with the i10a release) is a source archive of the repository at that tag.

```bash
# Linux and macOS
git clone <repository-address> /opt/genui-sample     # or unpack the release archive there
cd /opt/genui-sample
git checkout v1.2.2                                  # the release tag, when you want a fixed version
```

```powershell
# Windows PowerShell: no git needed, the release archive (the repository's source at the tag)
Expand-Archive "$env:USERPROFILE\Downloads\drishti-genui-sample-1.2.2.zip" -DestinationPath C:\
Rename-Item C:\drishti-genui-sample-1.2.2 C:\genui-sample      # the folder the archive holds is named for the release; the rest of this guide says C:\genui-sample
cd C:\genui-sample
```

On a machine that already has git: `git clone <repository-address> C:\genui-sample; cd C:\genui-sample; git checkout v1.2.2`. The Windows step-by-step is
[WINDOWS_DEPLOYMENT_1.2.2.md](WINDOWS_DEPLOYMENT_1.2.2.md).

The folder holds `run.py` (the one start command), `config.yaml` (every setting), `app/`, `static/`, `templates/`, `vendor/` and `tests/`. The application
writes **no files of its own** (no log folder, no cache folder, no database): boards and sessions live in memory, so a restart empties them.

## 3. Configure

Everything is in `config.yaml`, next to `run.py`. **Restart after a change.** Any top-level setting that is a single value can also be set by an
environment variable named `GENUI_APP_` plus the key in capitals (`GENUI_APP_PORT`, `GENUI_APP_HOST`, `GENUI_APP_AS_OF`, `GENUI_APP_AGENT`,
`GENUI_APP_PUBLIC_URL`, ...); the environment wins over the file. Secrets are **never** written in `config.yaml`: you name the environment variable that
holds each one.

### 3.1 Address and port

```yaml
host: 127.0.0.1          # 0.0.0.0 to be reached from other machines
port: 8765
scheme: http             # https when a proxy terminates TLS (section 7)
public_url: ""           # the address people type; empty means scheme://host:port
```

`python run.py --host 0.0.0.0 --port 9000` overrides the two for one run. Open the port on the machine's firewall only for the people who use it.

### 3.2 Users

```yaml
auth:
  users:
    - {user: admin, password: admin123, display: Administrator, role: admin}
    - {user: viewer, password: viewer123, display: Viewer, role: viewer}
  roles: {admin: ['*'], viewer: [limits.read]}
  session_minutes: 480
  secret: ""             # signs the session cookie; empty = a random one per start
  secure_cookie: false   # true behind HTTPS
```

The two users shipped are **demo credentials**: change both passwords (or delete the users) **before anyone else can reach the app**. Passwords are kept
in clear text in this file by design (an owner decision for this sample), so give the file to its service account only (`chmod 600 config.yaml`; on
Windows, remove access for other users). Set `auth.secret` to a long random string if you run more than one process or want sessions to survive a
restart; otherwise every restart signs everyone out. A `viewer` reads every screen; its action buttons are disabled. Add a role by listing the
permissions a Sutra's `requires:` names (`*` is every one, a trailing `.*` a family).

### 3.3 The agent: mock or live

```yaml
agent: mock              # mock (default): no model, no key, no network.   live: a tool-using model loop
```

`GENUI_APP_AGENT=live` switches it without editing the file. The mock agent answers the gallery's questions deterministically; the live agent hands
the question and the MCP tools to a model, which writes a Sutra, checks it with `check_sutra`, repairs it from the problems named and publishes it.

### 3.4 The model (live agent only)

```yaml
model:
  provider: anthropic          # anthropic | openai | openai_compatible | mock
  model: claude-sonnet-5-5     # the provider's model name (empty: the provider's default)
  base_url: ""                 # empty: the provider's own address (see providers:)
  api_key_env: ANTHROPIC_API_KEY   # the NAME of the environment variable that holds the key
  max_tokens: 4096
  temperature: 0.2
  timeout: 60
live: {max_steps: 14, max_tokens: 60000, max_repairs: 3}      # the budget of one question
```

| Provider | `model.provider` | Set |
|---|---|---|
| Anthropic | `anthropic` | `api_key_env: ANTHROPIC_API_KEY`; models `claude-sonnet-5-5`, `claude-opus-5-5`, `claude-haiku-5-5` |
| OpenAI | `openai` | `api_key_env: OPENAI_API_KEY`, a model name |
| Ollama | `openai_compatible` | `base_url: "http://localhost:11434/v1"`, `model:` as `ollama list` shows it, no key |
| LM Studio | `openai_compatible` | `base_url: "http://localhost:1234/v1"` |
| OpenRouter, Groq, vLLM | `openai_compatible` | their address, and `api_key_env` for the hosted ones |

A key written into the file is refused; keys and header values are scrubbed from every trace, error and page. Export the variable where the service
reads it ([6](#6-run-it-as-a-service)). A small model writes weaker Sutras; `live.max_repairs` bounds the repair loop and the page says when a budget is spent.

### 3.5 The MCP server: builtin or remote

```yaml
mcp:
  mode: builtin          # builtin: this app's five mock tools in process (default)   remote: an external MCP server (streamable HTTP)
  url: ""                # remote: its MCP endpoint, for example http://localhost:3002/mcp
  headers: {}            # remote: header -> value, naming environment variables as ${VAR}: {Authorization: "Bearer ${SAJHA_TOKEN}"}
  timeout: 30
  allowed_tools: []      # remote: only these tools are offered and callable (empty: all)
  data_origins: []       # remote: the data hosts the page may read, for example ["http://localhost:3002"]
```

Agent, model and MCP are three independent choices: `agent: mock` needs `mcp.mode: builtin`; a live agent works with either. The five tools are
`describe_data`, `search_fragments`, `get_fragment`, `check_sutra` and `publish_ui`; set `allowed_tools` to exactly those for a remote server that has
more. `data_origins` lists the origins the page's content-security policy lets it read tables from.

### 3.6 Connecting to Drishti

With nothing set the sample is self-contained: every record is sample data and every entity link opens this app's own page. To read real records and
make links open Drishti's own pages:

```yaml
drishti:
  data_protocol: "https://<drishti-server>:<server API port>/api/v1/rdp"     # the Drishti server's API port, not the console's; empty: no Drishti
  token_env: GENUI_APP_DRISHTI_TOKEN                                         # the NAME of the variable holding the token
  timeout_seconds: 3
  cache_seconds: 60
  max_rows: 500
  tables: {...}          # which Drishti table and column gives each of this app's columns (the file lists trade, counterparty, book, desk)
```

1. In the Drishti console, **My account, API tokens**: make a personal token with the scope `read`. Copy it once.
2. Put it in the environment of the sample's process, **never in `config.yaml`**: `GENUI_APP_DRISHTI_TOKEN` (or the name you gave in `token_env`). The
   token is sent as `Authorization: Bearer <token>` on every call and is never logged, traced or shown.
3. `GENUI_APP_DRISHTI_DATA_PROTOCOL` sets the address without editing the file.
4. If your Drishti's columns have other names, edit `drishti.tables` (`{this app's column: Drishti's column}`). A column Drishti does not give stays
   empty or 0; the sample never invents a figure for a real record.
5. Restart and verify ([5](#5-verify)). **Never silent:** a refused token, an unreachable Drishti or no usable data shows the banner "Drishti not
   reachable: using sample data" with the cause, and the app falls back to sample data.

### 3.7 Per-kind links

```yaml
links:
  kinds:
    trade: "https://trading.example.com/deal/{id}"      # where a trade opens, wherever you want
  entity: "{base}/e/{kind}/{id}"                         # where a record opens in THIS app
```

A kind is one of `trade`, `counterparty`, `desk`, `book`, `legal-entity`, `limit`, `gene`, `variant`. A template is an http(s) address with only `{kind}`,
`{id}` (URL-encoded) and `{base}` (this app's address). Resolution: the `kinds` entry, then Drishti's own link map when connected, then this app's page. A
bad entry or an unknown kind **stops the start** with a message naming it.

### 3.8 The rest

| Setting | Meaning |
|---|---|
| `product`, `tagline`, `copyright`, `bank` | every name on the page comes from here only |
| `as_of`, `seed` | the mock business date and the seed: the same pair replays the same data |
| `compiler.server` | `v8` (default; needs `mini-racer`, else it falls back to the browser), `browser` or `auto`; `GENUI_APP_COMPILER_SERVER`, `--compiler` |
| `compiler.cache` | the compile cache: `enabled`, `max_entries` (256), `prewarm` (compile the gallery at start) |
| `ticks` | the ticking tables: `enabled`, `ticks_per_second` (0.1 to 50), the windows |
| `activity.mock_step_delay_ms` | the pause that lets you watch the mock agent's steps (0 for none) |
| `ui.default_theme` | the starting theme (`terminal`, `light`, `wallstreet`, `blue`, `green`, `crimson`, ...) |
| `shutdown_timeout` | seconds uvicorn waits for open streams on a stop (default 5) |

## 4. Run

```bash
cd /opt/genui-sample
python3 run.py                   # http://127.0.0.1:8765/     --port 9000   --host 0.0.0.0   --compiler v8|browser|auto
```

```powershell
cd C:\genui-sample
py -3.13 run.py
```

On macOS use `python3 run.py`. The first line printed is the product name and its address. A line `mini-racer not installed ... falling back to the
browser check` is normal when you did not install it. Stop with Ctrl-C (or SIGTERM); it ends the open streams and exits within a few seconds.

## 5. Verify

| # | Check | You should see |
|---|---|---|
| 1 | `curl -s http://<host>:<port>/healthz` (the one page that needs no sign-in) | `{"ok":true,"compiler":{...}}` |
| 2 | open `http://<host>:<port>/` | the sign-in page, which says it is a demo credential while the shipped users exist |
| 3 | sign in as `admin` | the gallery of numbered example cards; the product name and theme from the config |
| 4 | click example 1, *What's the firm's 1-day 99% VaR today?* | a KPI paints in a second; **Agent trace** shows the five tool calls |
| 5 | the header chip | the compiler in use (`v8` or `browser`) |
| 6 | live agent only: ask a question | the trace shows real model steps and ends with a published board; no key in any page |
| 7 | Drishti configured: open `/api/drishti/status` in the signed-in browser | `{"configured": true, "ok": true, ...}` and no banner |
| 8 | a trade id on a screen | it is a link: to Drishti's page, to your `links.kinds` address, or to this app's `/e/trade/<id>` |
| 9 | stop with Ctrl-C | the process ends within about five seconds |

## 6. Run it as a service

One process, no data folder. Keep the secrets in an environment file only the service account can read.

**Linux (systemd).** `/etc/genui-sample/genui.env` (mode 600, owner `genui`):

```ini
GENUI_APP_DRISHTI_TOKEN=<the Drishti token>
ANTHROPIC_API_KEY=<the model key, live agent only>
GENUI_APP_AGENT=mock
```

`/etc/systemd/system/genui-sample.service`:

```ini
[Unit]
Description=Drishti GenUI Sample
After=network-online.target
Wants=network-online.target

[Service]
User=genui
WorkingDirectory=/opt/genui-sample
EnvironmentFile=/etc/genui-sample/genui.env
ExecStart=/usr/bin/python3 /opt/genui-sample/run.py --host 127.0.0.1
Restart=on-failure
RestartSec=3
TimeoutStopSec=15

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now genui-sample
systemctl status genui-sample          # active (running)
journalctl -u genui-sample -f          # the log (warnings and errors only)
```

**Windows (a scheduled task, no service wrapper `.exe`).** Give the service account its secrets as **user** environment variables (set them while signed
in as that account, so no other user can read them), then register the task:

```powershell
[Environment]::SetEnvironmentVariable('GENUI_APP_DRISHTI_TOKEN', '<the Drishti token>', 'User')
$py      = 'C:\Program Files\Python313\python.exe'
$action  = New-ScheduledTaskAction -Execute $py -WorkingDirectory C:\genui-sample -Argument 'C:\genui-sample\run.py'
$trigger = New-ScheduledTaskTrigger -AtStartup
$set     = New-ScheduledTaskSettingsSet -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName 'GenUI Sample' -Action $action -Trigger $trigger -Settings $set -User 'DOMAIN\svc-genui' -Password '<its password>'
Start-ScheduledTask -TaskName 'GenUI Sample'
```

Stop it with `Stop-ScheduledTask -TaskName 'GenUI Sample'`; check with `Get-ScheduledTask -TaskName 'GenUI Sample' | Get-ScheduledTaskInfo`.

**macOS (launchd).** `~/Library/LaunchAgents/com.example.genui-sample.plist` (mode 600, because it holds the secrets):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.example.genui-sample</string>
  <key>WorkingDirectory</key><string><install folder></string>
  <key>ProgramArguments</key><array>
    <string>/opt/homebrew/bin/python3.13</string><string><install folder>/run.py</string>
  </array>
  <key>EnvironmentVariables</key><dict>
    <key>GENUI_APP_DRISHTI_TOKEN</key><string>...</string>
  </dict>
  <key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string><log file></string>
  <key>StandardErrorPath</key><string><log file></string>
</dict></plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.example.genui-sample.plist
launchctl list | grep genui            # a process id in the first column
```

## 7. Behind HTTPS

The application speaks plain HTTP; put a reverse proxy in front for TLS. Set `scheme: https`, `public_url` to the address people type and
`auth.secure_cookie: true`, and keep `host: 127.0.0.1` so only the proxy reaches it. The boards, the activity sidebar and the ticking tables use
Server-Sent Events: **turn proxy buffering off** for the app, or they arrive late. For nginx:

```nginx
location / {
    proxy_pass http://127.0.0.1:8765;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

Every `POST` must be same-origin, so the proxy must pass `Host` through and the page must be opened at the address in `public_url`.

## 8. Upgrade and roll back

The application keeps no state outside `config.yaml`, so an upgrade replaces the folder. `config.yaml` is also the one file you edited.

1. Copy `config.yaml` somewhere safe, and note the running tag (`git describe --tags`, or the version in `CHANGELOG.md`).
2. Read the new release's `CHANGELOG.md` for new or renamed settings.
3. Stop the service. Get the new release into the folder (`git fetch --tags && git checkout <new tag>`, or unpack the archive beside the old folder and
   switch the service's `WorkingDirectory` to it).
4. Put your `config.yaml` back, and add any key the new file has and yours lacks (compare the two files: `diff config.yaml <your copy>`). The `drishti.tables`
   block is the one most likely to be tailored.
5. Start it and run the checks of [5](#5-verify). If you changed the Python, re-check the five libraries ([1](#1-prepare-your-environment)).

**Roll back:** stop, `git checkout <the old tag>` (or switch back to the old folder), put the saved `config.yaml` back, start, verify. Nothing was
migrated, so there is nothing to undo; boards and sessions in memory are gone either way.

## 9. When something stops

| What you see | Cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'fastapi'` (or another) | the Python you run has not got the library: [1](#1-prepare-your-environment) |
| `Address already in use` | the port is taken: `--port <another>` or change `port:` |
| the start stops with a message about `links.kinds` | a bad entry or an unknown kind: the message names it |
| the start stops with `api_key_env` in the message | the live agent names no environment variable, or the variable is empty in the service's environment |
| a banner "Drishti not reachable: using sample data" | the cause follows it: a refused token (401: make a new `read` token), an address without the server's **API** port, or a firewall |
| the signed-in page says it is a demo credential | the shipped users still exist: [3.2](#32-users) |
| the board paints but the activity sidebar or ticking tables lag | a proxy is buffering the stream: [7](#7-behind-https) |
| everyone is signed out after a restart | `auth.secret` is empty: set it |
| `mini-racer not installed ... falling back to the browser check` | not an error; install `mini-racer` only if you want the server to compile |
