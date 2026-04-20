"""
Content generation tool — prints research for the Claude Code agent to synthesize.

In the WAT framework, content generation is handled directly by the Claude Code agent
(not via API call). This script reads and formats the research, then the agent writes
content.json directly.

Usage:
    python tools/generate_content.py        # prints formatted research for agent review
    python tools/generate_content.py --sections 3

Reads:
    .tmp/research.json

Output:
    .tmp/content.json
"""

import sys
import json
import argparse
import os
from pathlib import Path
from datetime import date
from dotenv import load_dotenv
import anthropic

load_dotenv()

TMP_DIR = Path(".tmp")
INPUT_FILE = TMP_DIR / "research.json"
OUTPUT_FILE = TMP_DIR / "content.json"

SYSTEM_PROMPT = """You are an expert newsletter writer and editor. Your job is to synthesize research into a compelling, well-structured newsletter that is informative, engaging, and easy to read.

You write with clarity and authority. You lead with what matters. You avoid filler and jargon. Your headlines are crisp and specific.

Always respond with valid JSON only — no markdown fences, no extra text."""

CONTENT_SCHEMA = """{
  "subject_lines": ["subject option 1", "subject option 2", "subject option 3"],
  "headline": "The main headline of the newsletter (specific and compelling)",
  "intro": "2-3 sentence intro paragraph that hooks the reader and previews what they'll learn",
  "sections": [
    {
      "title": "Section title",
      "body": "3-5 paragraph body text. Use plain text — no markdown. Write in a direct, informative style.",
      "image_prompt": "A detailed DALL-E-style image generation prompt that would make a great visual for this section. Describe style, subject, mood, colors. Aim for illustrative or editorial style, not photorealistic."
    }
  ],
  "key_takeaways": [
    "Takeaway 1 — a single, punchy sentence",
    "Takeaway 2",
    "Takeaway 3"
  ],
  "sources": [
    {"title": "Source title", "url": "https://..."}
  ]
}"""


def load_research() -> dict:
    if not INPUT_FILE.exists():
        print(f"ERROR: {INPUT_FILE} not found. Run tools/research.py first.", file=sys.stderr)
        sys.exit(1)
    return json.loads(INPUT_FILE.read_text())


def format_research_for_prompt(research: dict, max_chars: int = 60000) -> str:
    """Format research results into a compact string for the prompt."""
    lines = [f"Topic: {research['topic']}\n"]
    if research.get("angles"):
        lines.append(f"Focus angles: {', '.join(research['angles'])}\n")
    lines.append(f"Sources ({research['result_count']} total):\n")

    total = 0
    for i, result in enumerate(research["results"]):
        entry = (
            f"\n[{i+1}] {result['title']}\n"
            f"URL: {result['url']}\n"
            f"Content: {result['content']}\n"
        )
        if total + len(entry) > max_chars:
            lines.append(f"\n... (truncated {research['result_count'] - i} remaining sources)")
            break
        lines.append(entry)
        total += len(entry)

    return "".join(lines)


def generate_content(research: dict, num_sections: int) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: ANTHROPIC_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    research_text = format_research_for_prompt(research)

    user_prompt = f"""Here is the research for a newsletter on: "{research['topic']}"

{research_text}

Write a newsletter with exactly {num_sections} main sections.

Return JSON matching this exact schema:
{CONTENT_SCHEMA}

Important guidelines:
- Subject lines should be specific and curiosity-driven (not generic)
- The headline should be bold and specific — state the main insight
- Section body text should be substantive (3-5 paragraphs), written in plain text (no markdown asterisks or bullet points in the body)
- Image prompts should describe vivid, editorial-style illustrations with specific visual details
- Key takeaways should each be one punchy sentence starting with a strong verb or fact
- Include 3-5 of the best sources with their actual URLs"""

    print("  Calling Claude API...")
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8192,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw = message.content[0].text.strip()

    # Strip markdown fences if model added them despite instructions
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.rsplit("```", 1)[0].strip()

    try:
        content = json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse JSON from Claude response: {e}", file=sys.stderr)
        print("Raw response:", raw[:500], file=sys.stderr)
        sys.exit(1)

    # Inject metadata
    content["topic"] = research["topic"]
    content["date"] = date.today().strftime("%B %d, %Y")
    content["num_sections"] = num_sections

    return content


def main():
    parser = argparse.ArgumentParser(description="Generate newsletter content from research")
    parser.add_argument("--sections", type=int, default=3, help="Number of main sections (default: 3)")
    args = parser.parse_args()

    print(f"\nGenerating newsletter content ({args.sections} sections)...")

    research = load_research()
    print(f"  Topic: {research['topic']}")
    print(f"  Research sources: {research['result_count']}")

    content = generate_content(research, args.sections)

    TMP_DIR.mkdir(exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(content, indent=2, ensure_ascii=False))

    print(f"\nDone.")
    print(f"  Headline: {content.get('headline', '')}")
    print(f"  Subject options:")
    for s in content.get("subject_lines", []):
        print(f"    - {s}")
    print(f"  Sections: {len(content.get('sections', []))}")
    print(f"  Saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
