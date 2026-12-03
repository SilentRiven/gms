from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .loader import ContentValidationError, load_content


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and index God of Magic Simulator content.")
    parser.add_argument("path", nargs="?", default="content", help="content directory or manifest path")
    args = parser.parse_args(argv)

    try:
        bundle = load_content(Path(args.path))
    except ContentValidationError as exc:
        for error in exc.errors:
            print(error, file=sys.stderr)
        return 1

    print(
        f"OK: {len(bundle.documents)} documents, "
        f"{len(bundle.manifest.files)} files, content_version={bundle.manifest.content_version}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
