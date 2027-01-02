#!/usr/bin/env python3
"""Prepare the Android WebView asset from the root index.html without modifying it.

- Normalizes encoding (cp1252 fallback -> UTF-8) so symbols like '×' render cleanly.
- Removes the placeholder Google AdSense script tag, the 3 empty ad containers,
  and the AdSense initialization snippet from the APK copy only.
"""

from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC = REPO_ROOT / "index.html"
DEST = REPO_ROOT / "android" / "app" / "src" / "main" / "assets" / "index.html"


def read_html(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def strip_ads(html: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}

    # 1. Remove AdSense script comment + tag
    html, counts["script_comment"] = re.subn(
        r"\s*<!--\s*Google AdSense Script[^>]*-->\s*",
        "\n",
        html,
        flags=re.IGNORECASE,
    )
    html, counts["script_tag"] = re.subn(
        r'\s*<script[^>]*pagead2\.googlesyndication\.com[^>]*>\s*</script>\s*',
        "\n",
        html,
        flags=re.IGNORECASE,
    )

    # 2. Remove the 3 empty ad-container blocks (and their preceding HTML comments)
    html, counts["ad_boxes"] = re.subn(
        r'\s*(?:<!--\s*(?:Top Banner|Middle|Bottom Banner)\s*Ad\s*-->\s*)?'
        r'<div\s+class="ad-container"\s*>.*?</ins>\s*</div>\s*',
        "\n\n",
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )

    # 3. Remove the AdSense window load initializer (including inner push({}) braces)
    html, counts["ad_init"] = re.subn(
        r"\s*//\s*Initialize AdSense ads after page loads\s*"
        r"window\.addEventListener\(\s*'load'\s*,\s*function\s*\(\s*\)\s*\{\s*"
        r"if\s*\(\s*typeof\s+adsbygoogle\s*!==\s*'undefined'\s*\)\s*\{[^}]*\}\s*\}\s*\)\s*;\s*",
        "\n\n",
        html,
        flags=re.DOTALL,
    )

    # Handle case where push({}) contains `{}` inside the if block
    if "adsbygoogle" in html:
        html, extra_init = re.subn(
            r"\s*//\s*Initialize AdSense ads after page loads\s*"
            r"window\.addEventListener\([^\n]*\n"
            r"(?:[^\n]*\n){0,8}?\s*\}\s*\)\s*;\s*",
            "\n\n",
            html,
        )
        counts["ad_init_extra"] = extra_init

    return html, counts


def main() -> int:
    if not SRC.exists():
        print(f"ERROR: Source file not found: {SRC}", file=sys.stderr)
        return 1

    original = read_html(SRC)
    cleaned, counts = strip_ads(original)

    # Verify all ad references were cleanly stripped
    leftovers = []
    for needle in ("adsbygoogle", "googlesyndication", 'class="ad-container"'):
        if needle in cleaned:
            leftovers.append(needle)
    if leftovers:
        print(f"ERROR: Ad leftovers still found in asset output: {leftovers}", file=sys.stderr)
        return 1

    # Verify formula multiplication symbol survived cleanly as UTF-8 '×'
    if "\ufffd" in cleaned:
        print("ERROR: Replacement character U+FFFD found in asset output!", file=sys.stderr)
        return 1

    DEST.parent.mkdir(parents=True, exist_ok=True)
    # Normalize line endings to LF for clean cross-platform builds
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    DEST.write_text(cleaned, encoding="utf-8")

    print(f"Prepared {DEST} ({len(cleaned.encode('utf-8'))} bytes)")
    print(f"Stripped counts: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
