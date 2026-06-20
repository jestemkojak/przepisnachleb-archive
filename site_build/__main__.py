"""CLI entrypoint: python -m site_build [--recipes DIR] [--out DIR]."""
import argparse
from pathlib import Path

from .build import Config, build


def build_config(argv):
    parser = argparse.ArgumentParser(prog="site_build")
    parser.add_argument("--recipes", type=Path, default=Path("recipes"))
    parser.add_argument("--out", type=Path, default=Path("site_src"))
    args = parser.parse_args(argv)
    return Config(recipes=args.recipes, out=args.out)


def main(argv=None):
    config = build_config(argv)
    summary = build(config)
    print(
        f"Built {summary['recipes']} recipes across {summary['categories']} "
        f"categories into {config.out}/"
    )


if __name__ == "__main__":
    main()
