# Self-media one-click publisher (selfmedia-publish)

A DeepSeek Harness bundle that adds the `selfmedia-publish` skill to every session in the profile.
The skill turns a **copywriting template + images** into platform-ready posts and publishes them
one-click or on a schedule to **Xiaohongshu, Douyin, Weibo, and WeChat Official Accounts** using
Playwright browser automation on the system Chrome.

## What it does

- **Bootstrap**: one command copies the publisher (Python) into the current workspace, creates a
  venv, installs `playwright`/`markdown`/`pillow`, and writes the workspace conventions (`AGENTS.md`,
  `outbox/_template/`).
- **Create**: the session reads your template and images (vision models directly; otherwise OCR),
  writes new copy, and saves the finished piece to `outbox/<date-slug>/` (title + Markdown body +
  cover + images + optional `meta.json` for tags and per-platform overrides).
- **Adapt**: per-platform rules are applied automatically — title truncation (Xiaohongshu 20 chars),
  image resizing/cropping (Xiaohongshu/Douyin 3:4, WeChat cover 900×383), Markdown → WeChat
  inline-style HTML.
- **Publish**: `publish.py --latest` (or `--dir`, `--platforms`, `--draft`, `--headed`, `--force`)
  drives each platform's creator site in a persistent, logged-in browser profile.
- **Scheduled posts**: DSH scheduled tasks run the same script at a fixed time.

## First run (per machine, per account)

1. Let the session bootstrap the workspace (or run `assets/setup.sh <workspace>` yourself).
2. `publisher/.venv/bin/python publisher/login.py` — a browser window opens per platform; scan the
   QR code once. Login state is saved under `publisher/.sessions/`.
3. Create content (feed the agent a template + images) and say "publish".

## Limitations

- Relies on each platform's web UI; a site redesign may require selector updates (failures are
  captured as screenshots + page dumps in `publisher/.logs/` for fast fixes).
- WeChat Official Accounts: only verified accounts can publish directly (1 post/day); unverified
  accounts use `--draft` (save as draft).
- Scheduled publishing needs the machine on and DSH running at that time.
- Login state is sensitive; keep `publisher/.sessions/` private.
