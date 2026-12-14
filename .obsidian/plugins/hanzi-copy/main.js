"use strict";

const { Plugin, Notice } = require("obsidian");

// Иероглифы, китайская пунктуация и полноширинные знаки
const C = "\\u3400-\\u4dbf\\u4e00-\\u9fff\\uf900-\\ufaff\\u3000-\\u303f\\uff01-\\uff60";
// Кусок начинается и кончается иероглифом; внутри можно цифры, латиницу, дефис, точку, пробел:
// 上海市静安区北京西路1124-2号 · 南京东路353号悦荟广场5楼 L5-501B、501C、502号
const RUN = new RegExp("[" + C + "](?:[" + C + "0-9A-Za-z\\-. ]*[" + C + "])?", "g");
const HAS_CJK = new RegExp("[" + C + "]");

// Где иероглифы не трогать: ссылки, блоки кода, уже обработанное
const SKIP = "a, pre, .hanzi-copy, .frontmatter, .internal-embed .markdown-embed-title";

function splitRuns(text) {
  const parts = [];
  let last = 0;
  RUN.lastIndex = 0;
  let m;
  while ((m = RUN.exec(text)) !== null) {
    if (m.index > last) parts.push({ t: text.slice(last, m.index) });
    parts.push({ t: m[0], cjk: true });
    last = m.index + m[0].length;
  }
  if (last < text.length) parts.push({ t: text.slice(last) });
  return parts;
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {
    // запасной способ для старых WebView на телефоне
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (e2) { ok = false; }
    ta.remove();
    return ok;
  }
}

class HanziCopyPlugin extends Plugin {
  onload() {
    this.registerMarkdownPostProcessor((el) => this.wrap(el));

    this.registerDomEvent(document, "click", async (evt) => {
      const target = evt.target;
      if (!(target instanceof HTMLElement)) return;
      const span = target.closest(".hanzi-copy");
      if (!span) return;
      // не мешать выделению текста мышью
      const sel = window.getSelection();
      if (sel && sel.toString().length > 0) return;
      evt.preventDefault();
      evt.stopPropagation();
      const text = span.textContent || "";
      const ok = await copyText(text);
      new Notice(ok ? "Скопировано: " + text : "Не удалось скопировать", 1500);
      if (ok) {
        span.addClass("is-copied");
        window.setTimeout(() => span.removeClass("is-copied"), 800);
      }
    }, true);
  }

  wrap(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !HAS_CJK.test(node.nodeValue)) return NodeFilter.FILTER_REJECT;
        const parent = node.parentElement;
        if (!parent || parent.closest(SKIP)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);

    for (const node of nodes) {
      const parts = splitRuns(node.nodeValue);
      if (!parts.some((p) => p.cjk)) continue;
      const frag = document.createDocumentFragment();
      for (const p of parts) {
        if (p.cjk) {
          const span = document.createElement("span");
          span.className = "hanzi-copy";
          span.textContent = p.t;
          frag.appendChild(span);
        } else {
          frag.appendChild(document.createTextNode(p.t));
        }
      }
      node.parentNode.replaceChild(frag, node);
    }
  }
}

module.exports = HanziCopyPlugin;
module.exports.splitRuns = splitRuns;
