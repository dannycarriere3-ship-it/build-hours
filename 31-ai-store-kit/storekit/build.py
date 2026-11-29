"""Render the static storefront from a store config."""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import shutil
from pathlib import Path

from .models import Store

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "store"
ASSETS = ["styles.css", "app.js"]


def render(store: Store) -> str:
    template = (TEMPLATE_DIR / "index.html").read_text(encoding="utf-8")
    data = json.dumps(store.model_dump(), ensure_ascii=False)
    # Keep the JSON from closing the <script> tag early.
    data = data.replace("</", "<\\/").replace("<!--", "<\\!--")
    return (
        template.replace("__TITLE__", html.escape(store.seo_title))
        .replace("__DESCRIPTION__", html.escape(store.seo_description, quote=True))
        .replace("__ACCENT__", store.accent_color)
        .replace("__STORE_JSON__", data)
    )


def render_inline(store: Store, images_from: str | Path | None = None) -> str:
    """One self-contained HTML file: CSS, JS and local images embedded."""
    store = store.model_copy(deep=True)
    if images_from:
        for img in store.images:
            f = Path(images_from) / img.src
            if "://" not in img.src and f.is_file():
                mime = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                img.src = f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode()
    page = render(store)
    css = (TEMPLATE_DIR / "styles.css").read_text(encoding="utf-8")
    js = (TEMPLATE_DIR / "app.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    page = page.replace('<link rel="stylesheet" href="styles.css">', f"<style>\n{css}</style>")
    return page.replace('<script src="app.js"></script>', f"<script>\n{js}</script>")


def build(
    store: Store,
    out_dir: str | Path,
    images_from: str | Path | None = None,
    inline: bool = False,
) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if inline:
        page = out / "index.html"
        page.write_text(render_inline(store, images_from), encoding="utf-8")
        return page
    (out / "index.html").write_text(render(store), encoding="utf-8")
    for name in ASSETS:
        shutil.copyfile(TEMPLATE_DIR / name, out / name)
    if images_from:
        src = Path(images_from)
        for img in store.images:
            if "://" in img.src:
                continue
            f = src / img.src
            if f.is_file():
                (out / img.src).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, out / img.src)
    return out / "index.html"
