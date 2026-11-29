"""Render the static storefront from a store config."""

from __future__ import annotations

import html
import json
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


def build(store: Store, out_dir: str | Path, images_from: str | Path | None = None) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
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
