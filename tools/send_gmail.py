"""
Gmail send tool — sends the newsletter HTML via the Gmail API with CID-embedded images.

Usage:
    python tools/send_gmail.py
    python tools/send_gmail.py --to recipient@example.com
    python tools/send_gmail.py --subject "My custom subject"
    python tools/send_gmail.py --dry-run    # Build the email but don't send

One-time setup:
    1. Go to https://console.cloud.google.com
    2. Create a project → enable Gmail API
    3. Create OAuth 2.0 credentials (Desktop app type)
    4. Download credentials.json to this project root
    5. Run this script — a browser window will open to authorize
    6. token.json is saved automatically for future runs

Reads:
    .tmp/newsletter.html
    .tmp/content.json      (for subject line selection)
    .tmp/images/           (for CID image attachments)
    credentials.json       (Google OAuth credentials)
    token.json             (saved OAuth token — created on first run)

Env vars:
    GMAIL_SENDER      Your Gmail address (must match the authorized account)
    GMAIL_RECIPIENT   Default recipient address
"""

import sys
import json
import os
import base64
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from dotenv import load_dotenv

load_dotenv()

TMP_DIR = Path(".tmp")
HTML_FILE = TMP_DIR / "newsletter.html"
CONTENT_FILE = TMP_DIR / "content.json"
IMAGES_DIR = TMP_DIR / "images"

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
TOKEN_FILE = Path("token.json")
CREDENTIALS_FILE = Path("credentials.json")


def get_gmail_service():
    """Authenticate with Gmail API and return a service object."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        print("ERROR: Google API libraries not installed. Run: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)

    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("  Refreshing expired OAuth token...")
            creds.refresh(Request())
        else:
            if not CREDENTIALS_FILE.exists():
                print(
                    f"ERROR: {CREDENTIALS_FILE} not found.\n"
                    "  1. Go to https://console.cloud.google.com\n"
                    "  2. Create a project and enable Gmail API\n"
                    "  3. Create OAuth 2.0 credentials (Desktop app)\n"
                    "  4. Download and save as credentials.json in this project root",
                    file=sys.stderr,
                )
                sys.exit(1)
            print("  Opening browser for Gmail authorization...")
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(creds.to_json())
        print(f"  Token saved to {TOKEN_FILE}")

    return build("gmail", "v1", credentials=creds)


def build_email(html: str, subject: str, sender: str, recipient: str) -> MIMEMultipart:
    """Build a MIME multipart email with CID-embedded images."""
    # Outer container: multipart/related (allows CID image references)
    msg = MIMEMultipart("related")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient

    # Inner part: multipart/alternative (HTML preferred over plain text)
    alt = MIMEMultipart("alternative")
    msg.attach(alt)

    # Plain text fallback
    plain = MIMEText(
        "This newsletter is best viewed in an HTML-capable email client.",
        "plain",
        "utf-8",
    )
    alt.attach(plain)

    # HTML body
    html_part = MIMEText(html, "html", "utf-8")
    alt.attach(html_part)

    # Attach images as CID inline parts
    if IMAGES_DIR.exists():
        for img_path in sorted(IMAGES_DIR.glob("section_*.png")):
            cid = img_path.stem  # e.g. "section_0"
            img_data = img_path.read_bytes()
            img_part = MIMEImage(img_data, _subtype="png")
            img_part.add_header("Content-ID", f"<{cid}>")
            img_part.add_header("Content-Disposition", "inline", filename=img_path.name)
            msg.attach(img_part)
            print(f"  Attached image: {img_path.name} (cid:{cid})")

    return msg


def encode_message(msg: MIMEMultipart) -> str:
    """Encode message as base64url for Gmail API."""
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


def pick_subject(content: dict, override) -> str:
    """Let the user pick a subject line or use the override."""
    if override:
        return override

    subject_lines = content.get("subject_lines", [])
    if not subject_lines:
        return content.get("headline", "Your Newsletter")

    if len(subject_lines) == 1:
        return subject_lines[0]

    print("\nChoose a subject line:")
    for i, s in enumerate(subject_lines):
        print(f"  [{i+1}] {s}")
    print(f"  [{len(subject_lines)+1}] Enter custom subject")

    while True:
        choice = input(f"\nPick [1-{len(subject_lines)+1}]: ").strip()
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(subject_lines):
                return subject_lines[idx]
            elif idx == len(subject_lines):
                return input("Custom subject: ").strip()
        except ValueError:
            pass
        print("Invalid choice. Try again.")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Send the newsletter via Gmail")
    parser.add_argument("--to", help="Recipient email address (overrides GMAIL_RECIPIENT in .env)")
    parser.add_argument("--subject", help="Email subject line (skips interactive selection)")
    parser.add_argument("--dry-run", action="store_true", help="Build the email but don't send it")
    parser.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt and send immediately")
    args = parser.parse_args()

    # Validate inputs
    if not HTML_FILE.exists():
        print(f"ERROR: {HTML_FILE} not found. Run tools/build_html.py first.", file=sys.stderr)
        sys.exit(1)

    if not CONTENT_FILE.exists():
        print(f"ERROR: {CONTENT_FILE} not found. Run tools/generate_content.py first.", file=sys.stderr)
        sys.exit(1)

    sender = os.getenv("GMAIL_SENDER", "")
    if not sender:
        print("ERROR: GMAIL_SENDER not set in .env", file=sys.stderr)
        sys.exit(1)

    recipient = args.to or os.getenv("GMAIL_RECIPIENT", "")
    if not recipient:
        recipient = input("Recipient email address: ").strip()
    if not recipient:
        print("ERROR: No recipient specified.", file=sys.stderr)
        sys.exit(1)

    content = json.loads(CONTENT_FILE.read_text())
    html = HTML_FILE.read_text(encoding="utf-8")

    subject = pick_subject(content, args.subject)
    print(f"\n  Subject: {subject}")

    print(f"\nBuilding email...")
    print(f"  From: {sender}")
    print(f"  To: {recipient}")
    msg = build_email(html, subject, sender, recipient)

    if args.dry_run:
        dry_run_path = TMP_DIR / "newsletter.eml"
        dry_run_path.write_bytes(msg.as_bytes())
        print(f"\nDry run — email saved to {dry_run_path} (not sent)")
        return

    # Confirm before sending
    print(f"\nReady to send.")
    if not args.yes:
        confirm = input("Send now? [y/N]: ").strip().lower()
        if confirm != "y":
            print("Aborted.")
            sys.exit(0)

    print("\nAuthenticating with Gmail...")
    service = get_gmail_service()

    encoded = encode_message(msg)
    print("Sending...")
    result = service.users().messages().send(
        userId="me",
        body={"raw": encoded},
    ).execute()

    print(f"\nSent! Message ID: {result.get('id')}")
    print(f"  Subject: {subject}")
    print(f"  To: {recipient}")


if __name__ == "__main__":
    main()
