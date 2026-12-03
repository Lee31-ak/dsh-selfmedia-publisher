# Self-media one-click publishing pipeline (selfmedia-publish)

Pipeline: **copywriting template + images → new copy → save to `outbox/` → one-click/scheduled publish to Xiaohongshu / Douyin / Weibo / WeChat Official Accounts**.
The publisher is a Python + Playwright (system Chrome) automation. Bundled assets live at `{{PLUGIN_DIR}}/assets/`.

## 1. Bootstrap (once per workspace)

If `<workspace>/publisher/` does not exist, run in the workspace:

```bash
bash "{{PLUGIN_DIR}}/assets/setup.sh" <workspace absolute path>
```

What it does: copies `assets/publisher/` → `<workspace>/publisher/`, copies `assets/template/` → `<workspace>/outbox/_template/`, writes `<workspace>/AGENTS.md` (only if absent) from `assets/AGENTS.md.tpl`, creates `publisher/.venv`, and `pip install playwright markdown pillow`.
If Python or pip fails, tell the user the missing prerequisite (macOS: `xcode-select --install`; Windows: install Python 3.10+).
Verify with a dry run:

```bash
<workspace>/publisher/.venv/bin/python <workspace>/publisher/publish.py --latest --dry-run
```

## 2. Creation (the workbench part)

When the user provides a **copywriting template** (structure template or reference post) and/or **images** to post:

1. Understand the images:
   - If the current model can see images, look directly.
   - Otherwise OCR the text on macOS with the bundled script: `swift "{{PLUGIN_DIR}}/assets/ocr.swift" <image>` (Vision OCR, zh-Hans/en-US), and ask the user one line about the visual content.
2. Generate new copy following the template: hook opening, 2–4 short sections, interactive closing. Titles short (Xiaohongshu limit is 20 chars).
3. Save the finished piece to `<workspace>/outbox/<YYYY-MM-DD-<short-slug>>/`:
   - `title.txt` — title
   - `content.md` — Markdown body
   - `cover.jpg` — cover image (reuse the main image)
   - `images/` — other images
   - `meta.json` — optional: `tags`, per-platform `title`/`body` overrides, `skip: [platform]`
   - Copy the format from `<workspace>/outbox/_template/`.
4. Show the user the draft (title + body) and ask for confirmation before publishing.

## 3. Publishing

Commands (always use the workspace's venv python):

```bash
P=<workspace>/publisher/.venv/bin/python
D=<workspace>/publisher

$P $D/publish.py --latest                          # newest item → all enabled platforms
$P $D/publish.py --latest --platforms xiaohongshu,douyin   # aliases: xhs dy wb wechat
$P $D/publish.py --latest --draft                  # WeChat → save draft instead of publishing
$P $D/publish.py --latest --headed                 # visible browser (debugging)
$P $D/publish.py --latest --force                  # republish already-published items
$P $D/publish.py --dir <workspace>/outbox/<item>   # a specific item
$P $D/login.py [xhs dy wb wechat]                 # first-time / re-login (QR scan in the window)
```

Rules:
- Publishing is a real outbound action: confirm target platforms with the user unless they already specified them.
- First use (or `未登录` failure): run `login.py` for the needed platforms; a browser window opens, the user scans the QR, state saves to `publisher/.sessions/`.
- WeChat: verified accounts publish 1 post/day; unverified can only save drafts (`--draft`).
- After the run, report per-platform results (status, link if captured). State is in `publisher/state.json`.

## 4. Scheduled publishing

When the user wants scheduled posts (e.g. "every day at 9:00"), use the `schedule_create` tool: at the given time, deliver a prompt to a session that runs `$P $D/publish.py --latest` (plus any platform flags) and reports the result. The machine must be on and DSH running at that time.

## 5. Troubleshooting

- Platform page changes break selectors. On failure the pipeline screenshots + dumps the page to `<workspace>/publisher/.logs/`. Read the screenshot/HTML, fix the selectors in `publisher/platforms/<platform>.py` (each locator list is defensive with multiple candidates), re-run with `--headed` to verify.
- Never delete `publisher/.sessions/` (login state) or published `outbox/` items without user approval.
