#!/usr/bin/env python3
"""
ATS Resume Builder
------------------
Reads resume content from data.json, renders a clean, ATS-friendly
single-column HTML resume (styled after a standard global template), and
prints it to PDF using headless Microsoft Edge or Google Chrome.

Usage:
    python build.py                 # builds from data.json -> resume.pdf
    python build.py mydata.json     # builds from a custom data file
    python build.py --html-only     # only produce resume.html (no PDF)

Nothing to install: the PDF is produced by the browser already on your PC,
so the text stays fully selectable and parseable by ATS software.
"""

import json
import html
import os
import subprocess
import sys
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent

ACCENT = "#1c3f6e"  # navy used for name + section headings (ATS-safe: color doesn't affect text extraction)

CSS = f"""
@page {{ size: Letter; margin: 0.35in 0.5in; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; }}
body {{
    font-family: "Calibri", "Carlito", "Arial", sans-serif;
    font-size: 9.5pt;
    line-height: 1.16;
    color: #1a1a1a;
}}
a {{ color: #1a1a1a; text-decoration: none; }}

.header {{ text-align: center; margin-bottom: 3px; }}
.name {{
    font-size: 22pt;
    font-weight: 700;
    color: {ACCENT};
    letter-spacing: 0.5px;
    margin: 0;
}}
.headline {{ font-size: 10pt; font-style: italic; color: #333; margin: 2px 0; }}
.contact {{ font-size: 9pt; color: #333; }}
.contact .dot {{ color: #999; padding: 0 5px; }}

.section {{ margin-top: 5px; }}
.section-title {{
    font-size: 10.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: {ACCENT};
    border-bottom: 1.2px solid {ACCENT};
    padding-bottom: 1px;
    margin-bottom: 3px;
}}

.summary {{ margin: 0; text-align: justify; }}

.item {{ margin-bottom: 3px; }}
.item:last-child {{ margin-bottom: 0; }}
.row {{ display: flex; justify-content: space-between; align-items: baseline; }}
.lead {{ font-weight: 700; font-size: 10pt; }}
.lead .light {{ font-weight: 400; font-size: 9.5pt; color: #333; }}
.sub {{ font-style: italic; color: #333; }}
.sub2 {{ font-style: italic; color: #333; margin-bottom: 1px; }}
.meta {{ font-size: 9pt; color: #444; white-space: nowrap; padding-left: 12px; }}
.meta.i {{ font-style: italic; }}
.tech {{ font-style: italic; color: #333; font-size: 9pt; margin-top: 1px; }}

ul {{ margin: 1px 0 0 0; padding-left: 15px; }}
li {{ margin-bottom: 0.5px; }}

.skills-row {{ margin-bottom: 2px; }}
.skills-cat {{ font-weight: 700; }}
.inline-list {{ margin: 0; }}
"""


def esc(t):
    return html.escape(str(t)) if t is not None else ""


def render_contact(c):
    if not c:
        return ""
    order = ["phone", "email", "linkedin", "github", "website", "portfolio", "location"]
    parts = []
    for k in order:
        v = c.get(k)
        if not v:
            continue
        if k in ("linkedin", "github", "website", "portfolio"):
            disp = v.replace("https://", "").replace("http://", "").rstrip("/")
            href = v if v.startswith("http") else "https://" + v
            parts.append(f'<a href="{esc(href)}">{esc(disp)}</a>')
        elif k == "email":
            parts.append(f'<a href="mailto:{esc(v)}">{esc(v)}</a>')
        else:
            parts.append(esc(v))
    for k, v in c.items():
        if k not in order and v:
            parts.append(esc(v))
    return '<span class="dot">&bull;</span>'.join(parts)


def bullets(bs):
    if not bs:
        return ""
    return "<ul>" + "".join(f"<li>{esc(b)}</li>" for b in bs) + "</ul>"


def tech_line(it):
    t = it.get("tech")
    if not t:
        return ""
    label = it.get("tech_label", "Technologies / Skills Used")
    return f'<div class="tech">{esc(label)} : {esc(t)}</div>'


def two_row(left_bold, left_light, right, sub_left="", sub_right=""):
    light = f' <span class="light">{esc(left_light)}</span>' if left_light else ""
    r1 = (f'<div class="row"><span class="lead">{esc(left_bold)}{light}</span>'
          f'<span class="meta">{esc(right)}</span></div>')
    r2 = ""
    if sub_left or sub_right:
        r2 = (f'<div class="row"><span class="sub">{esc(sub_left)}</span>'
              f'<span class="meta i">{esc(sub_right)}</span></div>')
    return r1 + r2


def render_experience(items):
    out = []
    for it in items:
        dates = " - ".join(x for x in [it.get("start", ""), it.get("end", "")] if x)
        head = two_row(it.get("role") or it.get("title", ""),
                       it.get("type", ""), dates,
                       it.get("company") or it.get("org", ""),
                       it.get("location", ""))
        out.append(f'<div class="item">{head}{bullets(it.get("bullets"))}{tech_line(it)}</div>')
    return "".join(out)


def render_projects(items):
    out = []
    for it in items:
        name = esc(it.get("name", ""))
        link = it.get("link", "")
        if link:
            href = link if link.startswith("http") else "https://" + link
            name += f' <a href="{esc(href)}" style="font-weight:400;font-size:9.5pt">({esc(link)})</a>'
        r1 = (f'<div class="row"><span class="lead">{name}</span>'
              f'<span class="meta">{esc(it.get("date", ""))}</span></div>')
        sub = f'<div class="sub2">{esc(it["subtitle"])}</div>' if it.get("subtitle") else ""
        it2 = dict(it)
        it2.setdefault("tech_label", "Technologies / Tools Used")
        out.append(f'<div class="item">{r1}{sub}{bullets(it.get("bullets"))}{tech_line(it2)}</div>')
    return "".join(out)


def render_education(items):
    out = []
    for it in items:
        head = two_row(it.get("school", ""), "| " + it["location"] if it.get("location") else "",
                       it.get("date") or it.get("year", ""),
                       it.get("degree", ""), it.get("score", ""))
        out.append(f'<div class="item">{head}{bullets(it.get("bullets"))}</div>')
    return "".join(out)


def render_skills(skills):
    if not skills:
        return ""
    if isinstance(skills, dict):
        rows = []
        for cat, vals in skills.items():
            vs = ", ".join(esc(v) for v in vals) if isinstance(vals, list) else esc(vals)
            rows.append(f'<div class="skills-row"><span class="skills-cat">{esc(cat)} :</span> {vs}</div>')
        return "".join(rows)
    if isinstance(skills, list):
        return f'<p class="inline-list">{", ".join(esc(s) for s in skills)}</p>'
    return f'<p class="inline-list">{esc(skills)}</p>'


def section(title, body):
    if not body:
        return ""
    return f'<div class="section"><div class="section-title">{esc(title)}</div>{body}</div>'


def build_html(d):
    parts = ['<div class="header">']
    parts.append(f'<div class="name">{esc(d.get("name",""))}</div>')
    if d.get("title") or d.get("headline"):
        parts.append(f'<div class="headline">{esc(d.get("title") or d.get("headline"))}</div>')
    c = render_contact(d.get("contact", {}))
    if c:
        parts.append(f'<div class="contact">{c}</div>')
    parts.append("</div>")

    if d.get("summary"):
        parts.append(section(d.get("summary_title", "Professional Summary"),
                             f'<p class="summary">{esc(d["summary"])}</p>'))
    if d.get("experience"):
        parts.append(section(d.get("experience_title", "Work Experience"),
                             render_experience(d["experience"])))
    if d.get("skills"):
        parts.append(section(d.get("skills_title", "Skills"), render_skills(d["skills"])))
    if d.get("projects"):
        parts.append(section(d.get("projects_title", "Projects"), render_projects(d["projects"])))
    if d.get("education"):
        parts.append(section(d.get("education_title", "Education"), render_education(d["education"])))
    if d.get("certifications"):
        parts.append(section(d.get("certifications_title", "Certifications"),
                             render_skills(d["certifications"])))
    if d.get("achievements"):
        parts.append(section(d.get("achievements_title", "Achievements"), bullets(d["achievements"])))
    for cs in d.get("custom_sections", []):
        b = bullets(cs["bullets"]) if cs.get("bullets") else (f'<p>{esc(cs.get("text",""))}</p>')
        parts.append(section(cs.get("title", ""), b))

    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<title>{esc(d.get("name",""))} - Resume</title><style>{CSS}</style></head>'
            f'<body>{"".join(parts)}</body></html>')


def find_browser():
    for c in [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]:
        if os.path.exists(c):
            return c
    for n in ("msedge", "chrome"):
        f = shutil.which(n)
        if f:
            return f
    return None


def _ensure_websocket():
    try:
        import websocket  # noqa: F401
        return True
    except ImportError:
        print("[..] Installing 'websocket-client' (one-time)...")
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "websocket-client"],
                       check=False)
        try:
            import websocket  # noqa: F401
            return True
        except ImportError:
            return False


def html_to_pdf(html_path, pdf_path):
    """Render via the DevTools Protocol so header/footer is truly disabled
    and page size/margins come from the CSS @page rule."""
    browser = find_browser()
    if not browser:
        print("!! No Edge/Chrome found. Open resume.html and 'Print > Save as PDF'.")
        return False

    import time
    import socket
    import base64
    import json as _json
    import urllib.request

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    if not _ensure_websocket():
        return _flag_fallback(browser, html_path, pdf_path)
    import websocket

    profile = HERE / ".browser_profile"
    proc = subprocess.Popen(
        [browser, "--headless=new", "--disable-gpu", "--no-first-run",
         "--no-default-browser-check", "--disable-extensions",
         "--remote-allow-origins=*",
         f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
         "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        ws_url = None
        for _ in range(150):
            try:
                data = _json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                pages = [t for t in data if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
                if pages:
                    ws_url = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:
                pass
            time.sleep(0.1)
        if not ws_url:
            print("!! Could not connect to browser DevTools.")
            return _flag_fallback(browser, html_path, pdf_path)

        ws = websocket.create_connection(ws_url, max_size=None)
        _id = [0]

        def send(method, params=None):
            _id[0] += 1
            mid = _id[0]
            ws.send(_json.dumps({"id": mid, "method": method, "params": params or {}}))
            while True:
                msg = _json.loads(ws.recv())
                if msg.get("id") == mid:
                    return msg

        def wait_event(name, timeout=15):
            ws.settimeout(timeout)
            try:
                while True:
                    msg = _json.loads(ws.recv())
                    if msg.get("method") == name:
                        return
            except Exception:
                return

        send("Page.enable")
        send("Page.navigate", {"url": html_path.as_uri()})
        wait_event("Page.loadEventFired")
        time.sleep(0.3)
        res = send("Page.printToPDF", {
            "displayHeaderFooter": False,
            "printBackground": True,
            "preferCSSPageSize": True,
            "marginTop": 0, "marginBottom": 0, "marginLeft": 0, "marginRight": 0,
        })
        ws.close()
        data = res.get("result", {}).get("data")
        if not data:
            print("!! printToPDF returned no data.")
            return False
        pdf_path.write_bytes(base64.b64decode(data))
        return True
    finally:
        try:
            proc.terminate()
        except Exception:
            pass


def _flag_fallback(browser, html_path, pdf_path):
    """Last resort: CLI print (may include a header/footer on some builds)."""
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run",
           f"--user-data-dir={HERE/'.browser_profile'}",
           "--print-to-pdf-no-header", f"--print-to-pdf={pdf_path}", html_path.as_uri()]
    subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    return pdf_path.exists() and pdf_path.stat().st_size > 0


def main():
    argv = sys.argv[1:]
    html_only = "--html-only" in argv
    files = [a for a in argv if not a.startswith("--")]
    data_file = HERE / (files[0] if files else "data.json")
    if not data_file.exists():
        print(f"!! Data file not found: {data_file}")
        sys.exit(1)

    d = json.loads(data_file.read_text(encoding="utf-8"))
    html_path = HERE / "resume.html"
    html_path.write_text(build_html(d), encoding="utf-8")
    print(f"[ok] Wrote {html_path}")
    if html_only:
        return

    pdf_path = HERE / "resume.pdf"
    if pdf_path.exists():
        try:
            pdf_path.unlink()
        except PermissionError:
            print("!! resume.pdf is open — close it and rerun.")
            sys.exit(1)
    if html_to_pdf(html_path, pdf_path):
        print(f"[ok] Wrote {pdf_path}")


if __name__ == "__main__":
    main()
