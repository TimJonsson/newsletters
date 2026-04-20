"""
One-time Gmail OAuth setup — run this once to authorize Gmail access.

Usage:
    python tools/setup_gmail_auth.py

This will:
1. Print an authorization URL
2. Wait for you to open it in your browser and approve access
3. Save token.json for all future sends (no re-auth needed)
"""

import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]
CREDENTIALS_FILE = Path("credentials.json")
TOKEN_FILE = Path("token.json")


def main():
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("ERROR: Run: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)

    if not CREDENTIALS_FILE.exists():
        print(
            "ERROR: credentials.json not found.\n"
            "  1. Go to https://console.cloud.google.com\n"
            "  2. Create a project → enable Gmail API\n"
            "  3. Create OAuth 2.0 credentials (Desktop app)\n"
            "  4. Download and save as credentials.json here.",
            file=sys.stderr,
        )
        sys.exit(1)

    print("\nStarting Gmail OAuth flow...\n")

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)

    # Generate the auth URL and print it explicitly, then start local server
    flow.redirect_uri = "http://localhost:8080"
    auth_url, _ = flow.authorization_url(prompt="consent")
    print("=" * 60)
    print("Open this URL in your browser to authorize Gmail access:")
    print()
    print(auth_url)
    print()
    print("=" * 60)
    print("\nWaiting for authorization (a browser tab may open automatically)...\n")
    creds = flow.run_local_server(
        port=8080,
        open_browser=True,
        success_message="Authorization complete! You can close this tab and return to the terminal.",
    )

    TOKEN_FILE.write_text(creds.to_json())
    print(f"\nAuthorization complete. Token saved to {TOKEN_FILE}")
    print("You can now run: python tools/send_gmail.py")


if __name__ == "__main__":
    main()
