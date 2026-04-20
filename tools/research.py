"""
Research tool — searches for content on a given topic using Tavily.

Usage:
    python tools/research.py "your topic here"
    python tools/research.py "AI in healthcare" --angles "recent breakthroughs,ethics,costs"

Output:
    .tmp/research.json
"""

import sys
import json
import argparse
import os
from pathlib import Path
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()

TMP_DIR = Path(".tmp")
OUTPUT_FILE = TMP_DIR / "research.json"


def build_queries(topic: str, angles: list[str]) -> list[str]:
    """Generate a set of targeted search queries for the topic."""
    base_queries = [
        topic,
        f"latest news {topic} 2025 2026",
        f"key statistics data {topic}",
        f"expert analysis {topic}",
        f"future trends {topic}",
    ]
    angle_queries = [f"{topic} {angle}" for angle in angles if angle.strip()]
    return base_queries + angle_queries


def search_topic(topic: str, angles: list[str]) -> list[dict]:
    """Run multiple Tavily searches and deduplicate results by URL."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("ERROR: TAVILY_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    client = TavilyClient(api_key=api_key)
    queries = build_queries(topic, angles)
    seen_urls = set()
    all_results = []

    for i, query in enumerate(queries):
        print(f"  [{i+1}/{len(queries)}] Searching: {query}")
        try:
            response = client.search(
                query=query,
                search_depth="advanced",
                max_results=5,
                include_raw_content=False,
            )
            for result in response.get("results", []):
                url = result.get("url", "")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    all_results.append({
                        "title": result.get("title", ""),
                        "url": url,
                        "content": result.get("content", ""),
                        "score": result.get("score", 0),
                        "query": query,
                    })
        except Exception as e:
            print(f"  WARNING: Search failed for '{query}': {e}", file=sys.stderr)

    # Sort by relevance score descending
    all_results.sort(key=lambda r: r["score"], reverse=True)
    return all_results


def main():
    parser = argparse.ArgumentParser(description="Research a topic using Tavily")
    parser.add_argument("topic", help="The topic to research")
    parser.add_argument(
        "--angles",
        default="",
        help="Comma-separated specific angles to cover (e.g. 'ethics,costs,adoption')",
    )
    args = parser.parse_args()

    angles = [a.strip() for a in args.angles.split(",") if a.strip()]

    print(f"\nResearching: {args.topic}")
    if angles:
        print(f"Angles: {', '.join(angles)}")
    print("")

    results = search_topic(args.topic, angles)

    TMP_DIR.mkdir(exist_ok=True)
    output = {
        "topic": args.topic,
        "angles": angles,
        "result_count": len(results),
        "results": results,
    }
    OUTPUT_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False))

    print(f"\nDone. Found {len(results)} unique sources.")
    print(f"Saved to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
