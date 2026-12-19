"""Сборка REPORT.md в веб-страницу (docs/index.html) и PDF (docs/Shanghai_2026-27.pdf).

Запуск из корня папки: python3 _сборка/build.py
Нужно: pip install --user markdown pymdown-extensions; Google Chrome.
"""
import datetime
import html
import re
import shutil
import subprocess
from pathlib import Path

import markdown
from pymdownx.slugs import slugify

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "REPORT.md"
OUT = ROOT / "docs"
TEMPLATE = Path(__file__).resolve().parent / "template.html"
PDF_NAME = "Shanghai_2026-27.pdf"
SITE_URL = "https://volkov-da.github.io/shanghai-trip/"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

slug = slugify(case="lower")


def obsidian_to_markdown(text):
    """Перевести синтаксис Obsidian в обычный Markdown."""
    headings = re.findall(r"^#{1,6} (.+)$", text, re.M)
    ids = {h.strip(): slug(h.strip(), "-") for h in headings}

    def wikilink(m):
        target, alias = m.group(1), m.group(2)
        if target not in ids:
            raise SystemExit(f"Нет заголовка для ссылки [[#{target}]]")
        return f"[{alias or target}](#{ids[target]})"

    images = []

    def image(m):
        path, width = m.group(1), m.group(2)
        images.append(path)
        attr = f'{{: width="{width}" loading="lazy"}}' if width else '{: loading="lazy"}'
        return f"![](img/{Path(path).name}){attr}"

    text = re.sub(r"!\[\[([^\]|]+)(?:\|(\d+))?\]\]", image, text)
    text = re.sub(r"\[\[#([^\]|]+)(?:\|([^\]]+))?\]\]", wikilink, text)

    # Выноски >[!info] **Заголовок** → <div class="callout"> с Markdown внутри
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        m = re.match(r"^>\s*\[!(\w+)\][-+]?\s*(.*)$", lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        kind, title = m.group(1).lower(), m.group(2)
        body = []
        i += 1
        while i < len(lines) and lines[i].startswith(">"):
            body.append(re.sub(r"^> ?", "", lines[i]))
            i += 1
        out += ["", f'<div class="callout callout-{kind}" markdown="1">', ""]
        if title:
            out += [f'<p class="callout-title" markdown="span">{title}</p>', ""]
        out += body + ["", "</div>", ""]

    # Obsidian показывает список и без пустой строки перед ним, Python-Markdown — нет
    item = re.compile(r"^\s*([-*+]|\d+\.)\s")
    spaced = []
    for line in out:
        prev = spaced[-1] if spaced else ""
        if item.match(line) and prev.strip() and not item.match(prev) and not prev[:1].isspace():
            spaced.append("")
        spaced.append(line)
    return "\n".join(spaced), images


def link_code_spans(body):
    """Ссылки внутри комментариев `...` — кликабельные."""
    link = re.compile(r"\[([^\]]+)\]\(([^()\s]+(?:\([^()\s]*\)[^()\s]*)*)\)")

    def code(m):
        return link.sub(r'<a href="\2">\1</a>', m.group(0))

    return re.sub(r"<code>.*?</code>", code, body, flags=re.S)


def build_nav(tokens):
    """Боковое оглавление: разделы # и подразделы ##, без заголовка файла и «Оглавления»."""
    items = []
    # Первый # — название отчёта, внутри него «Оглавление»
    for sec in tokens[1:]:
        subs = "".join(
            f'<li><a href="#{c["id"]}">{c["name"]}</a></li>' for c in sec["children"]
        )
        items.append(
            f'<li class="nav-section"><a href="#{sec["id"]}">{sec["name"]}</a>'
            + (f"<ul>{subs}</ul>" if subs else "")
            + "</li>"
        )
    return "<ul>" + "".join(items) + "</ul>"


def main():
    text = SRC.read_text(encoding="utf-8")
    title_match = re.match(r"^# (.+)\n", text)
    title = title_match.group(1).strip() if title_match else "Шанхай"
    text, images = obsidian_to_markdown(text)

    md = markdown.Markdown(
        extensions=[
            "tables",
            "attr_list",
            "md_in_html",
            "nl2br",
            "sane_lists",
            "pymdownx.tasklist",
            "pymdownx.tilde",
            "toc",
        ],
        extension_configs={
            "toc": {"slugify": slug, "toc_depth": "1-2"},
            "pymdownx.tasklist": {"custom_checkbox": True},
        },
        tab_length=4,
    )
    body = link_code_spans(md.convert(text))
    nav = build_nav(md.toc_tokens)

    OUT.mkdir(exist_ok=True)
    (OUT / "img").mkdir(exist_ok=True)
    for path in images:
        shutil.copy2(ROOT / path, OUT / "img" / Path(path).name)
    (OUT / ".nojekyll").touch()

    page = TEMPLATE.read_text(encoding="utf-8")
    for key, value in {
        "{{title}}": html.escape(title),
        "{{nav}}": nav,
        "{{body}}": body,
        "{{pdf}}": PDF_NAME,
        "{{site}}": SITE_URL,
        "{{built}}": datetime.date.today().strftime("%d.%m.%Y"),
    }.items():
        page = page.replace(key, value)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    print(f"docs/index.html — {len(body) // 1024} КБ, картинок: {len(images)}")

    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--generate-pdf-document-outline",
            f"--print-to-pdf={OUT / PDF_NAME}",
            (OUT / "index.html").as_uri(),
        ],
        check=True,
        capture_output=True,
    )
    print(f"docs/{PDF_NAME} — {(OUT / PDF_NAME).stat().st_size // 1024} КБ")


if __name__ == "__main__":
    main()
