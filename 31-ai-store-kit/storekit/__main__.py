"""storekit command line.

  python -m storekit score products.csv            rank product ideas, do the profit math
  python -m storekit copy brief.json -o store.json write store copy with Claude
  python -m storekit scripts brief.json -n 10      write short-video scripts with Claude
  python -m storekit check store.json              catch launch-blocking mistakes
  python -m storekit build store.json -o dist      render the storefront (--inline: one file)
  python -m storekit new mystore                   start a project folder with templates
  python -m storekit launch mystore/brief.json     copy + scripts + check + build in one go
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError


def _load(model, path: str):
    try:
        return model.model_validate_json(Path(path).read_text(encoding="utf-8"))
    except ValidationError as exc:
        sys.exit(f"{path} is not valid:\n{exc}")


def cmd_score(a) -> int:
    from .score import load_products, rank, report

    print(report(rank(load_products(a.csv))))
    return 0


def cmd_copy(a) -> int:
    from .models import Brief
    from .writer import assemble, write_copy

    brief = _load(Brief, a.brief)
    store = assemble(brief, write_copy(brief))
    Path(a.out).write_text(json.dumps(store.model_dump(), indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
    print(f"wrote {a.out}. Read every line before you publish, then run: python -m storekit check {a.out}")
    return 0


def cmd_scripts(a) -> int:
    from .models import Brief
    from .writer import scripts_markdown, write_scripts

    brief = _load(Brief, a.brief)
    md = scripts_markdown(brief.product_name, write_scripts(brief, a.n))
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8")
        print(f"wrote {a.out}")
    else:
        print(md)
    return 0


def cmd_check(a) -> int:
    from .check import check
    from .models import Store

    errors, warnings = check(_load(Store, a.store))
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARNING {w}")
    if not errors and not warnings:
        print("All clear.")
    elif not errors:
        print(f"\n{len(warnings)} warning(s), no blockers.")
    else:
        print(f"\n{len(errors)} error(s) to fix before launch.")
    return 1 if errors else 0


def cmd_build(a) -> int:
    from .build import build
    from .models import Store

    store = _load(Store, a.store)
    page = build(store, a.out, images_from=Path(a.store).parent, inline=a.inline)
    print(f"built {page}")
    return 0


EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "example"


def cmd_new(a) -> int:
    import shutil

    dest = Path(a.folder)
    if dest.exists() and any(dest.iterdir()):
        print(f"error: {dest} already exists and is not empty", file=sys.stderr)
        return 2
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(EXAMPLE_DIR / "brief.json", dest / "brief.json")
    shutil.copyfile(EXAMPLE_DIR / "products.csv", dest / "products.csv")
    (dest / "images").mkdir(exist_ok=True)
    print(f"""created {dest}/
  products.csv  replace the sample rows with your ideas, then: python -m storekit score {dest}/products.csv
  brief.json    replace the sample product with your winner's TRUE facts
  images/       drop product photos here and list them in brief.json "images" as "images/1.jpg"
then: python -m storekit launch {dest}/brief.json""")
    return 0


def cmd_launch(a) -> int:
    from .build import build
    from .check import check
    from .models import Brief
    from .writer import assemble, scripts_markdown, write_copy, write_scripts

    brief_path = Path(a.brief)
    folder = brief_path.parent
    brief = _load(Brief, a.brief)

    print("1/4 writing store copy with Claude...")
    store = assemble(brief, write_copy(brief))
    store_path = folder / "store.json"
    store_path.write_text(json.dumps(store.model_dump(), indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8")

    if a.n > 0:
        print(f"2/4 writing {a.n} video scripts with Claude...")
        md = scripts_markdown(brief.product_name, write_scripts(brief, a.n))
        (folder / "scripts.md").write_text(md, encoding="utf-8")
    else:
        print("2/4 skipping scripts")

    print("3/4 checking...")
    errors, warnings = check(store)
    for e in errors:
        print(f"  ERROR   {e}")
    for w in warnings:
        print(f"  WARNING {w}")

    print("4/4 building...")
    page = build(store, folder / "dist", images_from=folder, inline=True)
    print(f"\ndone: {store_path}, {folder / 'scripts.md' if a.n else ''} {page}")
    print("Read the copy line by line before you publish." +
          (f" Fix {len(errors)} error(s) first." if errors else ""))
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="storekit", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("score", help="rank product ideas from a CSV")
    s.add_argument("csv")
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("copy", help="write store copy from a brief (uses Claude)")
    s.add_argument("brief")
    s.add_argument("-o", "--out", default="store.json")
    s.set_defaults(fn=cmd_copy)

    s = sub.add_parser("scripts", help="write short-video scripts (uses Claude)")
    s.add_argument("brief")
    s.add_argument("-n", type=int, default=10)
    s.add_argument("-o", "--out")
    s.set_defaults(fn=cmd_scripts)

    s = sub.add_parser("check", help="lint a store config before launch")
    s.add_argument("store")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("build", help="render the storefront")
    s.add_argument("store")
    s.add_argument("-o", "--out", default="dist")
    s.add_argument("--inline", action="store_true", help="write one self-contained index.html")
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser("new", help="start a project folder from the templates")
    s.add_argument("folder")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("launch", help="copy, scripts, check and build in one go (uses Claude)")
    s.add_argument("brief")
    s.add_argument("-n", type=int, default=10, help="number of video scripts (0 to skip)")
    s.set_defaults(fn=cmd_launch)

    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except Exception as exc:  # show a clean message instead of a traceback
        from .llm import ClaudeError

        if isinstance(exc, (ClaudeError, ValueError, FileNotFoundError)):
            print(f"error: {exc}", file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
