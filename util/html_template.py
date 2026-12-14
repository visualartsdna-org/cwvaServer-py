"""HTML page head/tail/nav — port of HtmlTemplate.groovy."""

import datetime
import html as html_mod
from server import VERSION, Server


def _current_year() -> int:
    return datetime.datetime.now().year


def head(host: str, bg_color: str = "#FFFFFF", *, server=None) -> str:
    """Return full HTML <head> block + open <body> + navigation bar."""

    ask_link = ""
    if server is not None and server.cfg.get("agentUrl"):
        ask_link = '    <li><a class="top-nav__item" href="/agentClient">Ask</a></li>\n'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="description" content="An ontology for the visual arts. VisualArtsDNA organizes the details of the visual arts creative process into an information model expressed in OWL.">
<meta name="keywords" content="RDF,OWL,painting,sculpture,drawing,printmaking,ontology,model">
<meta property="og:title" content="VisualArtsDNA">
<title>VisualArtsDNA</title>
<link rel="icon" href="/images/dblHelix.png">
<link rel="stylesheet" href="https://fonts.googleapis.com/css?family=Krub">
<!-- Google Analytics -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-0GRY55G849"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
  gtag('config', 'G-0GRY55G849');
</script>
<style>
body {{ background-color: {bg_color}; font-family: 'Krub'; font-size: 22px; }}
tr:nth-child(even) {{ background-color: #f8f8f8; }}
a:link    {{ color: steelblue;      text-decoration: none; }}
a:visited {{ color: cornflowerblue; text-decoration: none; }}
a:hover   {{ color: navy;           text-decoration: underline; }}
a:active  {{ color: blue;           text-decoration: underline; }}
.top-nav {{ background-color: #eee; font-family: 'Krub', sans-serif; }}
.top-nav__list {{ list-style:none; margin:0; padding:0; display:flex;
  gap:1.5rem; align-items:center; height:3.2rem; }}
.top-nav__item a {{ display:block; font-size:22px; color:steelblue;
  text-decoration:none; padding:0.5rem 0; }}
.top-nav__item a:hover {{ color:navy; text-decoration:underline; }}
</style>
</head>
<body>
<small>
<nav class="top-nav">
  <ul class="top-nav__list">
    <li><a class="top-nav__item" href="/">Home</a></li>
{ask_link}    <li><a class="top-nav__item" href="/vocabTree">Concepts</a></li>
    <li><a class="top-nav__item" href="/explore">Explore</a></li>
    <li><a class="top-nav__item" href="/about">About</a></li>
  </ul>
</nav>
</small>
"""


def get_sparql(host: str, cfg: dict) -> str:
    """Return SPARQL nav link if cfg.sparql is true, else empty string."""
    if cfg.get("sparql"):
        return '<li><a href="/sparql">SPARQL</a></li>\n'
    return ""


def title(uri_long: str, uri_short: str) -> str:
    return f'<h3 id="title">About: <a href="{uri_long}">{uri_short}</a></h3>\n'


def table_head(header1: str, header2: str = None) -> str:
    if header2 is not None:
        return (
            f'<div><table><tbody>\n'
            f'<tr height="50">\n'
            f'  <th class="col-xs-3">{header1}</th>\n'
            f'  <th class="col-xs-3">{header2}</th>\n'
            f'</tr>\n'
        )
    return (
        f'<div><table><tbody>\n'
        f'<tr height="50">\n'
        f'  <th class="col-xs-3">{header1}</th>\n'
        f'</tr>\n'
    )


TABLE_TAIL = "</tbody></table></div>\n"


def deprecated_notice(notes: list, links: list) -> str:
    """Return the notice shown at the top of a deprecated (superseded) record.

    notes — history notes, already escaped HTML.
    links — replacement anchors (or plain escaped text), already built.

    The record is not hidden: this only tells the visitor it is out of date and,
    when a replacement exists, how to get there.
    """
    parts = ['<div class="deprecated-notice" role="note" style="margin:0.5em 0 1em;'
             'padding:0.6em 1em;border-left:5px solid #b45309;background:#fef3c7;'
             'color:#1f2937;border-radius:4px;">\n',
             '  <strong>This record is deprecated.</strong>\n']
    for note in notes:
        parts.append(f'  <div style="margin-top:0.35em;">{note}</div>\n')
    if links:
        parts.append(f'  <div style="margin-top:0.35em;">Replaced by: {", ".join(links)}</div>\n')
    parts.append('</div>\n')
    return "".join(parts)


def ai_notice() -> str:
    """Return the AI-generated-content disclosure block.

    Rendered at the foot of a page whose subject is typed the:AI, above the
    footer.  Both the wording and the icon are configurable:

      aiNoticeText  — default "AI-generated material".  Configurable because
                      these documents are often a dialog with an AI platform
                      rather than wholly generated prose, so the most accurate
                      wording varies.  Set to "" to suppress the notice.
      aiNoticeIcon  — default "/static/ai-generated-label.png", served from the
                      repo's static/ folder.  Set to "" for text only.

    The label ships as a white mark, so it sits in a dark chip that supplies
    contrast against the page's white background — and reads as a deliberate
    badge rather than stray page furniture.
    """
    srv = Server.get_instance()
    cfg = srv.cfg if srv else {}

    text = cfg.get("aiNoticeText", "AI-generated material")
    if not text:
        return ""

    icon = cfg.get("aiNoticeIcon", "/static/ai-generated-label.png")
    img = (
        f'<img src="{icon}" alt="" '
        f'style="display:block;height:22px;width:auto;">'
    ) if icon else ""

    return (
        '<div style="text-align:center;margin:2.5em 0 0;">\n'
        '  <span style="display:inline-flex;align-items:center;gap:0.55em;'
        'background-color:#18181b;color:#f4f4f5;padding:0.45em 0.95em;'
        'border-radius:6px;font-size:15px;line-height:1.2;">'
        f'{img}<span>{html_mod.escape(text)}</span>'
        '</span>\n'
        '</div>\n'
    )


def tail() -> str:
    """Return page footer HTML. Reads contactEmail and copyrightName from server config if available."""
    srv = Server.get_instance()
    cfg = srv.cfg if srv else {}
    email     = cfg.get("contactEmail",  "visualartsdna@gmail.com")
    copyright_name = cfg.get("copyrightName", "visualartsdna.org")
    return f"""<center><font size="2" color="#666666">
<br/><hr/><br/>
<a href="mailto:{email}">{email}</a><br/>
Copyright &copy; {_current_year()} {copyright_name}. All Rights Reserved.<br/>
v {VERSION}
</font></center>
</body></html>
"""
