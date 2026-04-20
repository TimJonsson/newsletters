# Newsletter Automation Workflow

## Objective
Pull the latest blog posts from **thedailycurated.com/blog/**, turn them into a polished newsletter that matches the site's design, and send it via Gmail.

## Source
Always use **https://thedailycurated.com/blog/** as the content source. Do not use Tavily or external research. The newsletter summarises and curates what's already been published on that blog.

## Required Inputs
- **Number of posts** (optional): How many latest posts to include. Default: 3
- **Recipient** (optional): Email address to send to. Falls back to `GMAIL_RECIPIENT` in `.env`

## Required API Keys (set in `.env`)
```
KIE_AI_API_KEY=         # kie.ai — for Nano Banana 2 image generation
GMAIL_SENDER=           # Your Gmail address (e.g. you@gmail.com)
GMAIL_RECIPIENT=        # Default recipient email
```

## One-Time Gmail Setup (first run only)
1. Go to https://console.cloud.google.com
2. Create a project → enable **Gmail API**
3. Go to **APIs & Services → Credentials**
4. Create **OAuth 2.0 Client ID** (Application type: **Desktop app** — not Web application)
5. Download the JSON → save as `credentials.json` in project root
6. Go to **APIs & Services → OAuth consent screen → Audience** → add your Gmail as a test user
7. Run `python tools/setup_gmail_auth.py` → authorize in browser
8. `token.json` is saved automatically — subsequent runs skip this step entirely

## Pipeline Steps

### Step 1 — Fetch Blog Posts
As the agent, fetch the blog index and then each post:
```
WebFetch https://thedailycurated.com/blog/
  → identify the latest N post titles and URLs
WebFetch each post URL
  → extract full article content, key points, any product mentions
```
No tool to run — the agent does this directly using WebFetch.

### Step 2 — Write content.json
As the agent, write `.tmp/content.json` directly based on the fetched content. The file must follow this exact structure:

```json
{
  "topic": "short topic description",
  "date": "Month DD, YYYY",
  "num_sections": 3,
  "subject_lines": ["option 1", "option 2", "option 3"],
  "headline": "Full newsletter headline",
  "intro": "2–3 sentence intro paragraph",
  "sections": [
    {
      "title": "Section title",
      "body": "Full section body. Use \\n\\n to separate paragraphs. Aim for 3–4 paragraphs, ~200–300 words. Write in the voice of thedailycurated.com: warm, editorial, aspirational but practical.",
      "image_prompt": "Detailed visual description for image generation. Specify: subject matter, style (editorial lifestyle photography), lighting, color palette, mood. Be specific enough that an AI image model produces something beautiful and on-brand.",
      "image_cid": "section_0"
    }
  ],
  "key_takeaways": ["takeaway 1", "takeaway 2", "takeaway 3", "takeaway 4", "takeaway 5"],
  "sources": [
    {"title": "Post title — The Daily Curated", "url": "https://thedailycurated.com/post-slug/"}
  ]
}
```

**Writing guidelines:**
- Voice: warm, editorial, aspirational but practical. Match the tone of thedailycurated.com.
- Section bodies: summarise and expand on the blog post — don't just copy it. Add context, pull out the most useful advice, make it feel like a curated highlight rather than a copy-paste.
- Subject lines: 3 options. Conversational, specific, not clickbait. Should feel like something a lifestyle newsletter would actually send.
- Image prompts: lifestyle editorial photography style. Warm, natural light. Cream, neutral, and warm tones. Match the brand aesthetic.
- Set `image_cid` to `"section_0"`, `"section_1"`, etc. for sections that should have images. Use `null` for the last section if you want to skip it.

### Step 3 — Generate Images
```bash
.venv/bin/python tools/generate_images.py
```
- Reads image prompts from `.tmp/content.json`
- Submits one generation job per section to Kie.ai (Nano Banana 2 model)
- Polls for completion (up to 5 min per image)
- Downloads PNG files to `.tmp/images/`
- Updates `.tmp/content.json` with CID references

### Step 4 — Build HTML
```bash
.venv/bin/python tools/build_html.py
```
- Renders `templates/newsletter.html.j2` with content data
- Runs `premailer` to inline all CSS (required for Gmail)
- Output: `.tmp/newsletter.html`
- **Open `.tmp/newsletter.html` in a browser to preview before sending**

### Step 5 — Send
```bash
.venv/bin/python tools/send_gmail.py --subject "chosen subject line" --yes
```
- Pass the chosen subject line with `--subject`
- `--yes` skips the confirmation prompt
- Use `--dry-run` to save as `.eml` without sending

## Full Run (copy-paste after agent writes content.json)
```bash
.venv/bin/python tools/generate_images.py
.venv/bin/python tools/build_html.py
open .tmp/newsletter.html          # Preview in browser
.venv/bin/python tools/send_gmail.py --subject "..." --yes
```

## Edge Cases & Known Constraints

### thedailycurated.com
- Always fetch the blog index first to get the latest post URLs, then fetch each post individually
- The site may load some content via JavaScript — if a fetch returns thin content, try fetching the individual post URL directly
- Source attribution: always link back to the original post in the `sources` array

### Kie.ai / Nano Banana 2
- Async API: task is submitted, then polled every 5 seconds (300s timeout)
- If a task times out, re-run `tools/generate_images.py` — already-downloaded images are overwritten
- Model: `nano-banana-2`. For higher quality, switch to `nano-banana-pro` in `generate_images.py`
- Credit-based pricing — check your balance at kie.ai before large runs
- Prompt style: warm editorial lifestyle photography produces the best results for this brand

### Gmail API
- Only sends from the authorized Gmail account (GMAIL_SENDER must match)
- Gmail may thread newsletters together if the subject line is the same — vary subjects each issue
- CID images display correctly in Gmail. Some clients (Outlook) may block inline images
- If token expires or errors, delete `token.json` and re-run `tools/setup_gmail_auth.py`
- Credential type must be **Desktop app** — Web application type causes redirect_uri_mismatch

### Email HTML
- CSS is inlined by premailer — `<style>` blocks in the template are safe to edit
- Max safe email width: 600px (already set in template)
- Avoid CSS grid/flexbox — use the table-based layout already in the template
- `mso-table-lspace` warnings from premailer are harmless — Outlook compatibility properties

## Outputs
| File | Description |
|---|---|
| `.tmp/content.json` | Structured newsletter content written by agent |
| `.tmp/images/section_N.png` | AI-generated images for each section |
| `.tmp/newsletter.html` | Final rendered email HTML (preview this) |
| `.tmp/newsletter.eml` | Saved email file (dry run only) |

All `.tmp/` files are disposable and gitignored.
