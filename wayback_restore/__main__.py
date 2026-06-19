"""Command-line entrypoint: python -m wayback_restore [options]."""
import argparse
from datetime import date
from pathlib import Path

import requests

from .runner import Config, run


def parse_anchor(value):
    year, month, day = (int(part) for part in value.split("-"))
    return date(year, month, day)


def build_config(argv):
    parser = argparse.ArgumentParser(prog="wayback_restore")
    parser.add_argument("--domain", default="przepisnachleb.pl")
    parser.add_argument("--anchor", type=parse_anchor, default=date(2020, 8, 1))
    parser.add_argument("--out", type=Path, default=Path("site"))
    parser.add_argument("--delay", type=float, default=0.75)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--external", dest="external", action="store_true", default=True)
    parser.add_argument("--no-external", dest="external", action="store_false")
    args = parser.parse_args(argv)
    return Config(
        domain=args.domain, anchor=args.anchor, out=args.out,
        delay=args.delay, limit=args.limit, external=args.external,
    )


def main(argv=None):
    config = build_config(argv)
    manifest = run(config, requests.Session())
    ok = sum(1 for v in manifest.values() if v.get("status") == "ok")
    errors = sum(1 for v in manifest.values() if v.get("status") == "error")
    print(f"Done: {ok} saved, {errors} errors. Output in {config.out}/")


if __name__ == "__main__":
    main()
