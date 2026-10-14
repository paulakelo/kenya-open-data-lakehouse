#!/usr/bin/env python3
"""Exploration helper to probe text inside PDF files using pdfplumber."""

import argparse
import re
import sys
from pathlib import Path

import pdfplumber


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe text in PDF files")
    parser.add_argument("file", type=Path, help="Path to PDF file")
    parser.add_argument("pattern", type=str, help="Regex pattern to search for")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        help="Max matching pages to print text for (0 = list only, default: 1)",
    )
    parser.add_argument(
        "--layout",
        action="store_true",
        help="Preserve layout when extracting text",
    )
    args = parser.parse_args(argv)

    if not args.file.is_file():
        print(f"Error: file not found at {args.file}", file=sys.stderr)
        return 1

    pattern = re.compile(args.pattern, re.IGNORECASE | re.DOTALL)

    with pdfplumber.open(args.file) as pdf:
        total_pages = len(pdf.pages)
        print(f"Total pages: {total_pages}")

        matches: list[tuple[int, str]] = []
        for page in pdf.pages:
            text = page.extract_text(layout=args.layout) or ""
            if pattern.search(text):
                matches.append((page.page_number, text))

        matched_page_nums = [page_num for page_num, _ in matches]
        print(f"Matching pages ({len(matches)}): {matched_page_nums}")

        if args.max_pages > 0 and matches:
            for page_num, text in matches[: args.max_pages]:
                print(f"\n--- Page {page_num} ---")
                print(text)

    return 0


if __name__ == "__main__":
    sys.exit(main())
