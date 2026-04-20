"""
Image generation tool — generates illustrative images via Kie.ai Nano Banana 2 API.

Usage:
    python tools/generate_images.py

Reads:
    .tmp/content.json  (uses image_prompt from each section)

Output:
    .tmp/images/section_0.png
    .tmp/images/section_1.png
    ...
"""

import sys
import json
import os
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

TMP_DIR = Path(".tmp")
INPUT_FILE = TMP_DIR / "content.json"
IMAGES_DIR = TMP_DIR / "images"

KIE_API_BASE = "https://api.kie.ai/api/v1"
KIE_MODEL = "nano-banana-2"
POLL_INTERVAL_SECONDS = 5
POLL_TIMEOUT_SECONDS = 300


def get_headers() -> dict:
    api_key = os.getenv("KIE_AI_API_KEY")
    if not api_key:
        print("ERROR: KIE_AI_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }


def create_image_task(prompt: str) -> str:
    """Submit an image generation task and return the task_id."""
    payload = {
        "model": KIE_MODEL,
        "input": {
            "prompt": prompt,
            "aspect_ratio": "16:9",
            "resolution": "1K",
            "output_format": "png",
        },
    }
    response = requests.post(
        f"{KIE_API_BASE}/jobs/createTask",
        headers=get_headers(),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    # Extract task_id from response
    task_id = (
        data.get("data", {}).get("taskId")
        or data.get("data", {}).get("task_id")
        or data.get("taskId")
    )
    if not task_id:
        print(f"ERROR: No task_id in response: {data}", file=sys.stderr)
        sys.exit(1)
    return task_id


def poll_task(task_id: str) -> str:
    """Poll until task is complete; return the image URL."""
    deadline = time.time() + POLL_TIMEOUT_SECONDS
    while time.time() < deadline:
        response = requests.get(
            f"{KIE_API_BASE}/jobs/recordInfo",
            headers=get_headers(),
            params={"taskId": task_id},
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        record = data.get("data", {})
        # Kie.ai uses "state" field with values: "waiting", "running", "success", "failed"
        state = record.get("state", "").lower()

        if state == "success":
            # resultJson is a JSON string: {"resultUrls": ["https://..."]}
            result_json_str = record.get("resultJson", "")
            if result_json_str:
                try:
                    result = json.loads(result_json_str)
                    urls = result.get("resultUrls", [])
                    if urls:
                        return urls[0]
                except json.JSONDecodeError:
                    pass
            print(f"ERROR: Task complete but no image URL found. Response: {data}", file=sys.stderr)
            sys.exit(1)

        elif state == "failed":
            print(f"ERROR: Image generation failed. failMsg: {record.get('failMsg')} Response: {data}", file=sys.stderr)
            sys.exit(1)

        time.sleep(POLL_INTERVAL_SECONDS)

    print(f"ERROR: Timed out waiting for task {task_id}", file=sys.stderr)
    sys.exit(1)


def download_image(url: str, dest: Path) -> None:
    """Download an image from a URL to a local file."""
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    dest.write_bytes(response.content)


def main():
    if not INPUT_FILE.exists():
        print(f"ERROR: {INPUT_FILE} not found. Run tools/generate_content.py first.", file=sys.stderr)
        sys.exit(1)

    content = json.loads(INPUT_FILE.read_text())
    sections = content.get("sections", [])

    if not sections:
        print("ERROR: No sections found in content.json", file=sys.stderr)
        sys.exit(1)

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    print(f"\nGenerating {len(sections)} image(s) via Kie.ai Nano Banana 2...")

    for i, section in enumerate(sections):
        prompt = section.get("image_prompt", "")
        if not prompt:
            print(f"  [{i+1}/{len(sections)}] Skipping section '{section['title']}' — no image prompt")
            section["image_cid"] = None
            continue

        dest = IMAGES_DIR / f"section_{i}.png"
        cid = f"section_{i}"

        print(f"\n  [{i+1}/{len(sections)}] {section['title']}")
        print(f"  Prompt: {prompt[:80]}...")

        # Submit task
        print(f"  Submitting to Kie.ai...")
        task_id = create_image_task(prompt)
        print(f"  Task ID: {task_id}")

        # Poll for result
        print(f"  Waiting for generation (polling every {POLL_INTERVAL_SECONDS}s)...")
        image_url = poll_task(task_id)
        print(f"  Done. Downloading...")

        # Download and save
        download_image(image_url, dest)
        section["image_cid"] = cid
        print(f"  Saved to {dest}")

    # Update content.json with image CIDs
    OUTPUT_FILE = TMP_DIR / "content.json"
    OUTPUT_FILE.write_text(json.dumps(content, indent=2, ensure_ascii=False))

    print(f"\nAll images generated. content.json updated with CID references.")


if __name__ == "__main__":
    main()
