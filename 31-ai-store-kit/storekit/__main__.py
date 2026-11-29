"""storekit command line.

  python -m storekit score products.csv            rank product ideas, do the profit math
  python -m storekit copy brief.json -o store.json write store copy with Claude
  python -m storekit scripts brief.json -n 10      write short-video scripts with Claude
  python -m storekit check store.json              catch launch-blocking mistakes
  python -m storekit build store.json -o dist      render the storefront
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
    page = build(store, a.out, images_from=Path(a.store).parent)
    print(f"built {page}")
    return 0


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
    s.set_defaults(fn=cmd_build)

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
