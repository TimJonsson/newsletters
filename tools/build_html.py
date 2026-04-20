"""
HTML build tool — renders the newsletter template and inlines all CSS for email.

Usage:
    python tools/build_html.py

Reads:
    .tmp/content.json
    templates/newsletter.html.j2

Output:
    .tmp/newsletter.html  (ready-to-send, CSS inlined)
"""

import sys
import json
from pathlib import Path
from jinja2 import Environment, FileSystemLoader, select_autoescape
from premailer import transform

TMP_DIR = Path(".tmp")
INPUT_FILE = TMP_DIR / "content.json"
OUTPUT_FILE = TMP_DIR / "newsletter.html"
TEMPLATES_DIR = Path("templates")


def load_content() -> dict:
    if not INPUT_FILE.exists():
        print(f"ERROR: {INPUT_FILE} not found. Run tools/generate_content.py first.", file=sys.stderr)
        sys.exit(1)
    return json.loads(INPUT_FILE.read_text())


def render_template(content: dict) -> str:
    """Render the Jinja2 template with content data."""
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("newsletter.html.j2")
    return template.render(**content)


def inline_css(html: str) -> str:
    """Use premailer to inline all CSS — required for Gmail compatibility."""
    return transform(
        html,
        remove_classes=False,
        strip_important=False,
        allow_network=False,
    )


def main():
    print("\nBuilding newsletter HTML...")

    content = load_content()
    print(f"  Topic: {content.get('topic', 'unknown')}")
    print(f"  Sections: {len(content.get('sections', []))}")

    # Check which sections have images
    for i, section in enumerate(content.get("sections", [])):
        cid = section.get("image_cid")
        if cid:
            img_path = TMP_DIR / "images" / f"{cid}.png"
            if not img_path.exists():
                print(f"  WARNING: Image file missing for section {i}: {img_path}")
        else:
            print(f"  NOTE: Section {i} has no image (image_cid is null)")

    print("  Rendering Jinja2 template...")
    html = render_template(content)

    print("  Inlining CSS with premailer...")
    html_inlined = inline_css(html)

    TMP_DIR.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(html_inlined, encoding="utf-8")

    size_kb = OUTPUT_FILE.stat().st_size / 1024
    print(f"\nDone. Newsletter HTML saved to {OUTPUT_FILE} ({size_kb:.1f} KB)")
    print(f"\nPreview it in your browser:")
    print(f"  open {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
