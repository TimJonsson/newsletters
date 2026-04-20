# NewsLetters

An AI-powered newsletter generation and delivery system built on the **WAT framework** (Workflows, Agents, Tools). It curates blog content, synthesizes it with Claude AI, generates editorial illustrations, renders a branded HTML email, and sends it via Gmail.

---

## How It Works

The system is split into three layers:

- **Workflows** (`workflows/`) — Markdown SOPs that define the process step by step
- **Agents** — Claude AI orchestrates the pipeline, reads workflows, and calls tools in sequence
- **Tools** (`tools/`) — Python scripts that do the deterministic execution (API calls, file ops)

The main pipeline:

1. Agent fetches blog posts from the source URL
2. Agent synthesizes content into a structured `content.json`
3. `generate_images.py` — creates AI illustrations via Kie.ai
4. `build_html.py` — renders the Jinja2 template and inlines CSS for email
5. `send_gmail.py` — delivers the final HTML email via Gmail API

---

## Prerequisites

- Python 3.10+
- A Gmail account
- Accounts on: [Anthropic](https://console.anthropic.com), [Kie.ai](https://kie.ai), [Tavily](https://tavily.com), [Google Cloud](https://console.cloud.google.com)

---

## Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd NewsLetters
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Create your `.env` file

Copy the template and fill in your keys:

```bash
cp .env.example .env
```

```env
ANTHROPIC_API_KEY=sk-ant-...
KIE_AI_API_KEY=...
TAVILY_API_KEY=tvly-...
GMAIL_SENDER=your-email@gmail.com
GMAIL_RECIPIENT=recipient@example.com
```

Where to get each key:

| Key | Service | Sign up |
|-----|---------|---------|
| `ANTHROPIC_API_KEY` | Claude AI (content synthesis) | https://console.anthropic.com |
| `KIE_AI_API_KEY` | Kie.ai (image generation) | https://kie.ai |
| `TAVILY_API_KEY` | Tavily (web research) | https://tavily.com |
| `GMAIL_SENDER` | Your Gmail address | Must match the OAuth account below |

### 3. Set up Gmail API

Gmail sending requires a one-time OAuth setup via Google Cloud Console.

**a. Create a Google Cloud project**
1. Go to https://console.cloud.google.com
2. Create a new project (name it anything, e.g. "newsletters")

**b. Enable the Gmail API**
1. Navigate to **APIs & Services → Library**
2. Search for "Gmail API" and click **Enable**

**c. Configure the OAuth consent screen**
1. Go to **APIs & Services → OAuth consent screen**
2. Select **External** user type
3. Fill in the app name and your email as the support address
4. Under **Test users**, add your Gmail address
5. Save and continue through the remaining steps

**d. Create OAuth credentials**
1. Go to **APIs & Services → Credentials**
2. Click **Create Credentials → OAuth 2.0 Client ID**
3. Application type: **Desktop app** (not Web application)
4. Download the JSON file and save it as `credentials.json` in the project root

**e. Run the auth setup script**
```bash
python tools/setup_gmail_auth.py
```

A browser window will open — sign in with your Gmail account and grant access. A `token.json` file is saved automatically for all future runs.

> If your token ever expires, delete `token.json` and re-run `setup_gmail_auth.py`.

---

## Running the Pipeline

With Claude Code as your agent, open the project and ask it to run the newsletter workflow. It will read `workflows/newsletter.md` and coordinate the tools for you.

To run tools manually:

```bash
# Generate images (reads .tmp/content.json, writes .tmp/images/)
python tools/generate_images.py

# Build the HTML email (reads .tmp/content.json + template, writes .tmp/newsletter.html)
python tools/build_html.py

# Preview in browser
open .tmp/newsletter.html

# Send the email
python tools/send_gmail.py --subject "Newsletter Issue #1" --yes
```

---

## Project Structure

```
NewsLetters/
├── .env                        # Your API keys (never commit this)
├── credentials.json            # Google OAuth app credentials (never commit)
├── token.json                  # Auto-generated Google auth token (never commit)
├── requirements.txt            # Python dependencies
├── CLAUDE.md                   # Agent instructions for WAT framework
│
├── tools/                      # Execution scripts
│   ├── research.py             # Web research via Tavily
│   ├── generate_content.py     # Content synthesis via Claude API
│   ├── generate_images.py      # Image generation via Kie.ai
│   ├── build_html.py           # Email HTML rendering
│   ├── send_gmail.py           # Gmail delivery
│   └── setup_gmail_auth.py     # One-time Gmail OAuth setup
│
├── workflows/                  # Process documentation (SOPs)
│   └── newsletter.md           # Main newsletter workflow
│
├── templates/                  # Email template
│   └── newsletter.html.j2      # Jinja2 template
│
└── .tmp/                       # Temporary files (auto-generated, gitignored)
    ├── research.json
    ├── content.json
    ├── newsletter.html
    └── images/
```

---

## Notes

- **Never commit** `.env`, `credentials.json`, or `token.json` — these contain secrets
- `.tmp/` is gitignored; all intermediate files are regenerated each run
- The Gmail OAuth credentials must use **Desktop app** type — Web app credentials will not work
- Kie.ai image generation is credit-based and uses async polling; generation takes ~30–60 seconds per image
- Vary your email subjects each issue — Gmail threads emails with identical subjects
