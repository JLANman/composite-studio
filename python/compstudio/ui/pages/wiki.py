"""Wiki: Markdown pages with LaTeX (KaTeX), grouped by category, searchable."""
from __future__ import annotations

import html
import os
import re
from pathlib import Path

import markdown
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from ..common import C, Page

WIKI_DIR = Path(__file__).resolve().parents[2] / "wiki"
ASSETS = Path(__file__).resolve().parents[2] / "assets"


# page names before the section.page numbering (2026-12); old links still open the right page
OLD_SLUGS = {
    "00-getting-started": "1-01-getting-started",
    "00b-units": "1-02-units",
    "00c-material-properties": "1-03-material-properties",
    "00d-frp-introduction": "2-01-frp-introduction",
    "00e-frp-fibres": "2-02-frp-fibres",
    "00f-frp-matrices": "2-03-frp-matrices",
    "00g-frp-forms": "2-04-frp-forms",
    "00h-frp-manufacturing": "2-05-frp-manufacturing",
    "00i-frp-behaviour": "2-06-frp-behaviour",
    "00j-frp-sandwich": "2-07-frp-sandwich",
    "00k-frp-design": "2-08-frp-design",
    "00l-frp-glossary": "2-09-frp-glossary",
    "01-micromechanics": "3-01-micromechanics",
    "02-fvf": "3-02-fvf",
    "03-fabric": "3-03-fabric",
    "04-ply-calc": "3-04-ply-calc",
    "05-clt": "4-01-clt",
    "06-engineering-constants": "4-02-engineering-constants",
    "07-design-charts": "4-03-design-charts",
    "08-response": "5-01-response",
    "09-hygrothermal": "5-02-hygrothermal",
    "10-ply-stresses": "5-03-ply-stresses",
    "11-failure-criteria": "5-04-failure-criteria",
    "12-envelopes": "5-05-envelopes",
    "13-progressive-failure": "5-06-progressive-failure",
    "14-structural": "6-01-structural",
    "15-beam": "6-02-beam",
    "16-sandwich-beam": "6-03-sandwich-beam",
    "17-sandwich-panel": "6-04-sandwich-panel",
    "18-plate": "6-05-plate",
    "19-ritz": "6-06-ritz",
    "20-tube": "6-07-tube",
    "21-shell": "6-08-shell",
    "22-open-hole": "7-01-open-hole",
    "23-bolted": "7-02-bolted",
    "24-bonded": "7-03-bonded",
    "25-failure-bodies": "5-07-failure-bodies",
    "30-fs-overview": "8-01-fs-overview",
    "31-fs-3pt": "8-02-fs-3pt",
    "32-fs-perimeter-inserts": "8-03-fs-perimeter-inserts",
    "33-fs-design-guide": "8-04-fs-design-guide",
    "34-fs-optimiser": "8-05-fs-optimiser",
    "36-test-correlation": "8-06-test-correlation",
    "37-test-data": "8-07-test-data"
}


def load_pages():
    """All pages, in file-name order, numbered "section.page" automatically: sections are the categories in order of
    first appearance, pages are counted within their category. Page titles in the Markdown carry no number."""
    out, cats = [], []
    for f in sorted(WIKI_DIR.glob("*.md")):
        md = f.read_text(encoding="utf-8")
        cat = re.search(r"<!--\s*cat:\s*(.*?)\s*-->", md)
        title = re.search(r"^#\s+(.*)$", md, re.M)
        out.append(dict(slug=f.stem, cat=cat.group(1) if cat else "Other", name=title.group(1) if title else f.stem, md=md))
    for p in out:
        if p["cat"] not in cats:
            cats.append(p["cat"])
    count = {}
    for p in out:
        count[p["cat"]] = count.get(p["cat"], 0) + 1
        p["sec"] = cats.index(p["cat"]) + 1
        p["num"] = f"{p['sec']}.{count[p['cat']]}"
        p["title"] = f"{p['num']} · {p['name']}"
    return out


_ITEM = re.compile(r"^(\s*)([-*+]|\d+\.)\s+\S")


def _fix_lists(md: str) -> str:
    """Make loosely written lists render as lists in Python-Markdown, which (unlike GitHub) needs a blank line before a
    list that follows a paragraph and 4 spaces per nesting level. Item and continuation lines are re-indented by their
    depth (2- or 3-space nesting, as written in many pages, becomes 4)."""
    out, stack, fence = [], [], False
    for line in md.split("\n"):
        if line.lstrip().startswith("```") or fence:
            if line.lstrip().startswith("```"):
                fence = not fence
            out.append(line)
            continue
        ind = len(line) - len(line.lstrip(" \t"))
        body = line.strip()
        m = _ITEM.match(line)
        if m:
            while stack and stack[-1] >= ind:
                stack.pop()
            if not stack and out and out[-1].strip() and not out[-1].startswith("|"):
                out.append("")  # a list must not follow a paragraph line directly
            line = " " * (4 * len(stack)) + body
            stack.append(ind)
        elif not body:
            pass
        elif stack and ind:
            while stack and stack[-1] >= ind:
                stack.pop()
            line = " " * (4 * max(len(stack), 1)) + body
        elif stack and out and not out[-1].strip():
            stack = []  # unindented text after a blank line ends the list
        out.append(line)
    return "\n".join(out)


def render(md: str) -> str:
    """Markdown → HTML with math kept verbatim for KaTeX auto-render."""
    math = []

    def keep(tex, display):
        math.append((tex, display))
        return f"@@MATH{len(math) - 1}@@"

    s = _fix_lists(re.sub(r"<!--.*?-->", "", md, flags=re.S))
    # display math keeps the indentation of its line, so it stays inside a list item
    s = re.sub(r"^([ \t]*)\$\$([\s\S]+?)\$\$", lambda m: "\n\n" + m.group(1) + keep(m.group(2), True) + "\n\n", s, flags=re.M)
    s = re.sub(r"\$\$([\s\S]+?)\$\$", lambda m: "\n\n" + keep(m.group(1), True) + "\n\n", s)
    s = re.sub(r"\$([^$\n]+?)\$", lambda m: keep(m.group(1), False), s)
    body = markdown.markdown(s, extensions=["tables", "fenced_code", "sane_lists"])

    def put(m):
        tex, disp = math[int(m.group(1))]
        t = html.escape(tex)
        return f'<div class="m">\\[{t}\\]</div>' if disp else f"\\({t}\\)"

    body = re.sub(r"(?:<p>)?@@MATH(\d+)@@(?:</p>)?", lambda m: put(m) if math[int(m.group(1))][1] else m.group(0), body)
    body = re.sub(r"@@MATH(\d+)@@", put, body)
    # internal links like (#slug) or (slug.md) → app links
    body = re.sub(r'href="#([\w-]+)"', r'href="wiki:\1"', body)
    body = re.sub(r'href="([\w-]+)\.md"', r'href="wiki:\1"', body)
    return body


PAGE_HTML = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="katex/katex.min.css"><script src="katex/katex.min.js"></script><script src="katex/contrib/auto-render.min.js"></script>
<style>
body{{background:{bg};color:{text};font-family:'Segoe UI',sans-serif;font-size:14.5px;line-height:1.6;max-width:920px;margin:24px 36px}}
h1{{font-size:26px;margin-top:0}} h2{{border-bottom:1px solid {border};padding-bottom:4px;margin-top:28px}} a{{color:{accent}}}
table{{border-collapse:collapse;margin:12px 0}} th,td{{border:1px solid {border};padding:5px 9px;vertical-align:top}} th{{background:{panel2}}}
code{{background:{panel2};padding:1px 5px;border-radius:4px}} pre{{background:{panel2};padding:10px;border-radius:6px;overflow:auto}}
blockquote{{border-left:3px solid {accent};margin:0;padding:2px 14px;color:{muted}}} .m{{overflow-x:auto;padding:4px 0}}
mark{{background:#5a4a14;color:inherit}}
img{{max-width:100%;display:block;margin:16px 0 4px}}
::-webkit-scrollbar{{width:10px;height:8px}} ::-webkit-scrollbar-track,::-webkit-scrollbar-corner{{background:transparent}} ::-webkit-scrollbar-thumb{{background:{border};border-radius:4px}} ::-webkit-scrollbar-thumb:hover{{background:{muted}}} ::-webkit-scrollbar-button{{display:none}} .cap{{color:{muted};font-size:13px;margin:0 0 18px}}
</style></head><body>{body}
<script>renderMathInElement(document.body,{{delimiters:[{{left:'\\\\[',right:'\\\\]',display:true}},{{left:'\\\\(',right:'\\\\)',display:false}}],throwOnError:false}});</script>
</body></html>"""


class _Page(QWebEnginePage):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner

    def acceptNavigationRequest(self, url, nav_type, is_main):
        s = url.toString()
        if s.startswith("wiki:"):
            self.owner.show_slug(s[5:])
            return False
        if url.scheme() in ("http", "https") and nav_type == QWebEnginePage.NavigationTypeLinkClicked:
            QDesktopServices.openUrl(url)
            return False
        return True


class WikiPage(Page):
    title = "Wiki"

    def build(self):
        self.pages = load_pages()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search the wiki…")
        self.search.textChanged.connect(self._filter)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(270)
        self.tree.setMaximumWidth(330)
        self.tree.currentItemChanged.connect(lambda it, _p: it and it.data(0, Qt.UserRole) and self.show_slug(it.data(0, Qt.UserRole)))
        self.view = QWebEngineView()
        self.view.setPage(_Page(self))
        self.view.page().setBackgroundColor(Qt.transparent)
        self.view.setMinimumHeight(700)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        left = QWidget()
        v = QVBoxLayout(left)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.search)
        v.addWidget(self.tree)
        h.addWidget(left)
        h.addWidget(self.view, 1)
        self.add(w, 1)
        self._filter("")
        self.show_slug(self.pages[0]["slug"])

    def _filter(self, q):
        q = q.lower().strip()
        self.tree.blockSignals(True)
        self.tree.clear()
        cats = {}
        for p in self.pages:
            if q and q not in p["md"].lower():
                continue
            if p["cat"] not in cats:
                g = QTreeWidgetItem([f"{p['sec']} · {p['cat']}"])
                g.setFlags(Qt.ItemIsEnabled)
                g.setForeground(0, Qt.gray)
                self.tree.addTopLevelItem(g)
                g.setExpanded(True)
                cats[p["cat"]] = g
            it = QTreeWidgetItem([p["title"]])
            it.setData(0, Qt.UserRole, p["slug"])
            cats[p["cat"]].addChild(it)
        self.tree.blockSignals(False)
        self.q = q

    def show_slug(self, slug):
        slug = OLD_SLUGS.get(slug, slug)
        p = next((x for x in self.pages if x["slug"] == slug), None)
        if not p:
            p = next((x for x in self.pages if x["slug"].startswith(slug.split("-")[0])), self.pages[0])
        body = re.sub(r"<h1>.*?</h1>", lambda _m: f"<h1>{html.escape(p['title'])}</h1>", render(p["md"]), count=1, flags=re.S)
        if getattr(self, "q", ""):
            body = re.sub(f"(>[^<]*?)({re.escape(self.q)})", lambda m: m.group(1) + f"<mark>{m.group(2)}</mark>", body, flags=re.I)
        html_ = PAGE_HTML.format(body=body, bg=C["bg"], text=C["text"], border=C["border"], accent=C["accent"], panel2=C["panel2"], muted=C["muted"])
        self.view.setHtml(html_, QUrl.fromLocalFile(str(ASSETS) + os.sep))

    def open_arg(self, slug):
        self.show_slug(slug)
