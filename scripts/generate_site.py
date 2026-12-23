#!/usr/bin/env python3
"""docs/ から公開サイトを build/ に生成する。

各ページの HTML には、本文を事前レンダリングして埋め込む。ブラウザでは
docsify が起動し、同じ Markdown を読み直して目次と読書記録を付ける。
"""

from __future__ import annotations

import html
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import yaml
from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE_ORIGIN = "https://reki2000.github.io"
BASE = "/genai-nobels"
SITE_TITLE = "生成AI小説"
SITE_DESCRIPTION = "生成AIが執筆した小説を公開するサイト"
CHARS_PER_MINUTE = 600
REQUIRED = {"id", "category", "created", "description", "plot"}
OPTIONAL = {"draft"}
RUBY = re.compile(r"｜([^｜《》\n]{1,40})《([^｜《》\n]{1,40})》")


def load() -> tuple[list[dict], list[dict]]:
    categories = yaml.safe_load((DOCS / "catalog.yml").read_text("utf-8"))["categories"]
    known = {category["id"] for category in categories}
    books = []
    for folder in sorted(path for path in (DOCS / "books").iterdir() if path.is_dir()):
        book = yaml.safe_load((folder / "catalog.yml").read_text("utf-8"))
        missing, extra = REQUIRED - set(book), set(book) - REQUIRED - OPTIONAL
        if missing or extra:
            raise ValueError(f"{folder.name}: 不足 {sorted(missing)} / 不明 {sorted(extra)}")
        if book["id"] != folder.name or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", folder.name):
            raise ValueError(f"{folder.name}: id はフォルダ名と同じ英小文字・数字・ハイフンにする")
        if book["category"] not in known:
            raise ValueError(f"{folder.name}: 未登録のカテゴリ {book['category']}")
        if datetime.fromisoformat(book["created"]).tzinfo is None:
            raise ValueError(f"{folder.name}: created にタイムゾーンが要る")
        book["source"] = (folder / "README.md").read_text("utf-8")
        first = book["source"].split("\n", 1)[0]
        if not first.startswith("# ") or not first[2:].strip():
            raise ValueError(f"{folder.name}: README.md は「# 題名」で始める")
        book["title"] = first[2:].strip()
        text = re.sub(r"\s", "", RUBY.sub(r"\1", book["source"]))
        book["minutes"] = max(1, round(len(text) / CHARS_PER_MINUTE))
        books.append(book)
    books.sort(key=lambda book: (datetime.fromisoformat(book["created"]), book["id"]))
    return sorted(categories, key=lambda category: category["order"]), books


def convert_ruby(text: str) -> str:
    # ゼロ幅文字は、隣接する ** の強調を壊さないため。
    return RUBY.sub("\u200c<ruby>\\1<rp>（</rp><rt>\\2</rt><rp>）</rp></ruby>\u200c", text)


def render_markdown(text: str) -> str:
    return MarkdownIt("commonmark", {"html": True}).enable("table").render(text)


def wrap_novel(body: str) -> str:
    """地の文と台詞を分ける。site_template.html の afterEach と同じ変換。"""
    return '<div class="novel">' + re.sub(r"<p>(?=[「『（])", '<p class="talk">', body) + "</div>"


def href(book: dict) -> str:
    return f"{BASE}/books/{book['id']}/"


def grouped(categories: list[dict], books: list[dict]):
    for category in categories:
        members = [book for book in books if book["category"] == category["id"]]
        if members:
            yield category, members


def label(book: dict) -> str:
    return ("【下書き】" if book.get("draft") else "") + book["title"]


def sidebar(categories: list[dict], books: list[dict]) -> str:
    lines = []
    for category, members in grouped(categories, books):
        lines.append(f"- {category['title']}")
        lines += [f"  - [{label(b)}（{b['minutes']}分）]({href(b)})" for b in members]
    return "\n".join(lines) + "\n"


def top_page(categories: list[dict], books: list[dict]) -> str:
    # 「作品一覧」の見出しと h4 は reading-progress.js が進捗の表示に使う。
    lines = ["## 作品一覧", ""]
    for category, members in grouped(categories, books):
        lines += [f"### {category['title']}", ""]
        for b in members:
            lines += [f"#### [{label(b)}]({href(b)})（{b['minutes']}分）", "", b["description"], "", b["plot"], ""]
    source = (DOCS / "README.md").read_text("utf-8")
    if "<!-- CATALOG -->" not in source:
        raise ValueError("docs/README.md に <!-- CATALOG --> が無い")
    return source.replace("<!-- CATALOG -->", "\n".join(lines))


def page(title: str, description: str, content: str, url: str | None, kind: str = "website") -> str:
    if url:
        head = [f'<link rel="canonical" href="{url}">']
        for key, value in (("type", kind), ("site_name", SITE_TITLE), ("title", title),
                           ("description", description), ("url", url)):
            head.append(f'<meta property="og:{key}" content="{html.escape(value)}">')
        head.append('<meta name="twitter:card" content="summary">')
    else:
        head = ['<meta name="robots" content="noindex">']
    values = {
        "TITLE": html.escape(title), "DESCRIPTION": html.escape(description), "BASE": BASE,
        "SITE_TITLE": SITE_TITLE, "CONTENT": content,
        "EXTRA_HEAD": "".join(f"  {line}\n" for line in head),
    }
    template = (ROOT / "scripts" / "site_template.html").read_text("utf-8")
    return re.sub(r"@@([A-Z_]+)@@", lambda match: values[match.group(1)], template)


def generate(out: Path) -> None:
    categories, books = load()
    published = [book for book in books if not book.get("draft")]
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(DOCS, out, ignore=shutil.ignore_patterns("catalog.yml"))

    for suffix, subset in (("", published), (".draft", books)):
        (out / f"README{suffix}.md").write_text(top_page(categories, subset), "utf-8")
        (out / f"_sidebar{suffix}.md").write_text(sidebar(categories, subset), "utf-8")
    top = render_markdown(top_page(categories, published))
    root_url = f"{SITE_ORIGIN}{BASE}/"
    (out / "index.html").write_text(page(SITE_TITLE, SITE_DESCRIPTION, top, root_url), "utf-8")
    lost = f'<h1>ページが見つかりません</h1><p><a href="{BASE}/">作品一覧へ</a></p>'
    (out / "404.html").write_text(page(SITE_TITLE, SITE_DESCRIPTION, lost, None), "utf-8")

    for book in books:
        source = convert_ruby(book["source"])
        folder = out / "books" / book["id"]
        (folder / "README.md").write_text(source, "utf-8")
        url = None if book.get("draft") else SITE_ORIGIN + href(book)
        body = wrap_novel(render_markdown(source))
        (folder / "index.html").write_text(
            page(f"{book['title']} - {SITE_TITLE}", book["description"], body, url, "article"), "utf-8")

    urls = [root_url] + [SITE_ORIGIN + href(book) for book in published]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{url}</loc></url>\n" for url in urls) + "</urlset>\n", "utf-8")
    print(f"generated: {out} ({len(published)} published, {len(books) - len(published)} draft)")


if __name__ == "__main__":
    try:
        generate(ROOT / "build")
    except (OSError, ValueError, KeyError, yaml.YAMLError) as error:
        sys.exit(f"build error: {error}")
