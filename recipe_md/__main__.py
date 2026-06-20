"""Command-line entrypoint: python -m recipe_md --domain <domain> [options]."""
import argparse
from pathlib import Path

from .runner import Config, run


def build_config(argv):
    parser = argparse.ArgumentParser(prog="recipe_md")
    parser.add_argument("--site", type=Path, default=Path("wayback_site"))
    parser.add_argument("--out", type=Path, default=Path("recipes"))
    parser.add_argument("--domain", required=True)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)
    return Config(site=args.site, out=args.out, domain=args.domain, limit=args.limit)


def main(argv=None):
    config = build_config(argv)
    summary = run(config)
    print(
        f"Converted {summary['converted']} recipes, skipped {summary['skipped']}. "
        f"{len(summary['warnings'])} image warnings. Output in {config.out}/"
    )
    for warning in summary["warnings"]:
        print(f"  ! {warning}")


if __name__ == "__main__":
    main()
