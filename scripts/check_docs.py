#!/usr/bin/env python3
"""Validate docs/ static site HTML links, anchors, site.js registry, and AI spec files."""

import pathlib
import re
import sys
from html.parser import HTMLParser


class LinkAndAnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.srcs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: v for k, v in attrs if v is not None}
        if "id" in attr_map:
            self.ids.add(attr_map["id"])
        if tag in ("a", "link") and "href" in attr_map:
            self.links.append(attr_map["href"])
        if tag in ("script", "img") and "src" in attr_map:
            self.srcs.append(attr_map["src"])


def main() -> int:
    root = pathlib.Path(__file__).resolve().parent.parent
    docs = root / "docs"
    errors: list[str] = []

    html_files = sorted(docs.glob("*.html"))
    if not html_files:
        print("FAIL: no HTML pages found in docs/")
        return 1

    parsed: dict[str, LinkAndAnchorParser] = {}
    for hf in html_files:
        parser = LinkAndAnchorParser()
        parser.feed(hf.read_text(encoding="utf-8"))
        parsed[hf.name] = parser

    for name, parser in parsed.items():
        for src in parser.srcs:
            if not src.startswith(("http://", "https://")) and not (docs / src).exists():
                errors.append(f"{name}: missing src {src}")
        for href in parser.links:
            if href.startswith(("http://", "https://", "mailto:")):
                continue
            if href.startswith("#"):
                anchor = href[1:]
                if anchor and anchor not in parser.ids:
                    errors.append(f"{name}: missing local anchor #{anchor}")
                continue
            file_part, _, anchor = href.partition("#")
            if not (docs / file_part).exists():
                errors.append(f"{name}: broken link {href}")
            elif anchor and file_part in parsed and anchor not in parsed[file_part].ids:
                errors.append(f"{name}: missing target anchor {href}")

    site_js = (docs / "assets/site.js").read_text(encoding="utf-8")
    for match in re.finditer(r"\{([^{}]*file:\s*'([^']+)'[^{}]*)\}", site_js):
        body, fname = match.group(1), match.group(2)
        if "pending: true" not in body and not (docs / fname).exists():
            errors.append(f"site.js: active page missing file {fname}")

    for required in (
        "docs/.nojekyll",
        "AGENTS.md",
        "CLAUDE.md",
        "docs/spec/01-prd.md",
        "docs/spec/02-architecture.md",
        "docs/spec/03-adrs.md",
        "docs/spec/04-roadmap.md",
    ):
        if not (root / required).exists():
            errors.append(f"missing required docs/spec file: {required}")

    if errors:
        print("DOCS CHECK FAILED:\n" + "\n".join(errors))
        return 1

    print(f"DOCS OK: {len(html_files)} HTML pages & AI specs verified, 0 broken links.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
