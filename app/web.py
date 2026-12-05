# Copyright (c) 2026 Ashutosh Sinha. Proprietary. All rights reserved.
"""The pages: Jinja templates (templates/) filled from the config (product, tagline, copyright, default theme) and the session. The theme list
and the menus of the top bar are data here, after the Drishti console's shell model; the templates only draw them."""
from __future__ import annotations

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .config import CONFIG, ELEMENTS_VERSION, ROOT

#: the themes the theme menu offers: (id, label), the console's own list and names
THEMES = (("terminal", "Terminal"), ("light", "Parchment"), ("blue", "Blue"), ("wallstreet", "Wall Street"), ("green", "Green"),
          ("crimson", "Crimson"), ("crimson-dark", "Crimson dark"), ("terminal-green", "Green Terminal"),
          ("terminal-crimson", "Crimson Terminal"), ("terminal-blue", "Blue Terminal"))
#: the top bar's menus: label, icon, panel title, items (href, icon, label, description, action for the page script)
MENUS = (
    {"label": "Examples", "icon": "grid-3x3-gap", "title": "Ask", "items": (
        {"href": "/", "icon": "list-ol", "label": "All examples", "desc": "The ladder from one number to a full page", "action": "examples"},
        {"href": "/fragments", "icon": "grid-3x3-gap", "label": "Fragment library", "desc": "Every fragment the agent can compose from, with its doc and an example"},)},
    {"label": "Answer", "icon": "layout-text-window", "title": "This answer", "items": (
        {"href": "#", "icon": "bar-chart", "label": "Answer", "desc": "The painted screen", "action": "tab-answer"},
        {"href": "#", "icon": "code-slash", "label": "Sutra", "desc": "The source the agent wrote", "action": "tab-sutra"},
        {"href": "#", "icon": "diagram-3", "label": "Agent trace", "desc": "Every MCP call, request and result", "action": "tab-trace"})},
    {"label": "Settings", "icon": "sliders", "title": "Sample", "items": (
        {"href": "#", "icon": "gear", "label": "Settings", "desc": "Compiler for check_sutra, host actions received", "action": "settings"},
        {"href": "/admin", "icon": "cpu", "label": "Agent, model and MCP", "desc": "Which agent answers, the model behind it, the MCP server, and their health"},)},
)

_ENV = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(("html",)))


def _banner() -> str:
    from . import dpclient
    try:
        return dpclient.banner()
    except Exception:  # noqa: BLE001 - the banner never breaks a page
        return ""


def render(name: str, session: dict | None, **extra) -> str:
    ui = CONFIG.get("ui") or {}
    default = ui.get("default_theme") or "terminal"
    user = None
    if session:
        display = str(session.get("d") or session["u"])
        user = {"name": session["u"], "display": display, "initial": display[:1].upper()}
    ctx = {"product": CONFIG["product"], "tagline": CONFIG["tagline"], "copyright": CONFIG["copyright"], "as_of": CONFIG["as_of"],
           "elements": ELEMENTS_VERSION, "default_theme": default, "themes": [{"id": i, "label": lab} for i, lab in THEMES], "menus": MENUS,
           "footer_links": ui.get("footer_links") or [], "user": user, "ask": False, "drishti_banner": _banner(), "brand_path": str(ui.get("brand_path") or "/static/brand").rstrip("/")}
    ctx.update(extra)
    return _ENV.get_template(name).render(**ctx)
