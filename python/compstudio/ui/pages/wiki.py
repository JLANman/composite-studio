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


def load_pages():
    out = []
    for f in sorted(WIKI_DIR.glob("*.md")):
        md = f.read_text(encoding="utf-8")
        cat = re.search(r"<!--\s*cat:\s*(.*?)\s*-->", md)
        title = re.search(r"^#\s+(.*)$", md, re.M)
        out.append(dict(slug=f.stem, cat=cat.group(1) if cat else "Other", title=title.group(1) if title else f.stem, md=md))
    return out


def render(md: str) -> str:
    """Markdown → HTML with math kept verbatim for KaTeX auto-render."""
    math = []

    def keep(tex, display):
        math.append((tex, display))
        return f"@@MATH{len(math) - 1}@@"

    s = re.sub(r"<!--.*?-->", "", md, flags=re.S)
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
                g = QTreeWidgetItem([p["cat"]])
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
        p = next((x for x in self.pages if x["slug"] == slug), None)
        if not p:
            p = next((x for x in self.pages if x["slug"].startswith(slug.split("-")[0])), self.pages[0])
        body = render(p["md"])
        if getattr(self, "q", ""):
            body = re.sub(f"(>[^<]*?)({re.escape(self.q)})", lambda m: m.group(1) + f"<mark>{m.group(2)}</mark>", body, flags=re.I)
        html_ = PAGE_HTML.format(body=body, bg=C["bg"], text=C["text"], border=C["border"], accent=C["accent"], panel2=C["panel2"], muted=C["muted"])
        self.view.setHtml(html_, QUrl.fromLocalFile(str(ASSETS) + os.sep))

    def open_arg(self, slug):
        self.show_slug(slug)
