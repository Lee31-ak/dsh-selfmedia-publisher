#!/usr/bin/env python3
"""自媒体一键发布。

用法示例：
  python publish.py --latest                     # 发布 outbox 里最新一条，到所有启用平台
  python publish.py --latest --platforms xhs,wb  # 只发小红书和微博
  python publish.py --dir outbox/2026-12-03-xx   # 发布指定条目
  python publish.py --latest --draft             # 公众号存草稿（其它平台照常发）
  python publish.py --latest --headed            # 有头模式，看着浏览器操作
  python publish.py --latest --dry-run           # 只做素材准备，不开浏览器
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

PUB = Path(__file__).resolve().parent
sys.path.insert(0, str(PUB))

from lib.base import load_config                      # noqa: E402
from lib.content import OUTBOX, load_item, prepare    # noqa: E402
from platforms import ALL, resolve                    # noqa: E402

STATE = PUB / "state.json"


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(st: dict) -> None:
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def find_items(args) -> list[Path]:
    if args.dir:
        return [Path(args.dir).expanduser().resolve()]
    items = [p for p in OUTBOX.iterdir()
             if p.is_dir() and not p.name.startswith(("_", "."))]
    if not items:
        sys.exit("outbox/ 里还没有内容。请先在「自媒体工作台」会话里创作并落盘。")
    if args.all:
        return sorted(items)
    return [sorted(items)[-1]]


def main() -> None:
    ap = argparse.ArgumentParser(description="自媒体一键发布流水线")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--latest", action="store_true", help="发布最新一条（默认）")
    src.add_argument("--dir", help="指定 outbox 条目目录")
    src.add_argument("--all", action="store_true", help="发布 outbox 里所有未发条目")
    ap.add_argument("--platforms", default="",
                    help="平台列表，逗号分隔：xiaohongshu,douyin,weibo,wechat_mp（默认取 config 启用项）")
    ap.add_argument("--draft", action="store_true", help="公众号存草稿而非发表")
    ap.add_argument("--headed", action="store_true", help="有头模式运行浏览器")
    ap.add_argument("--dry-run", action="store_true", help="只准备素材，不真正发布")
    ap.add_argument("--force", action="store_true", help="忽略已发布状态，重发")
    args = ap.parse_args()

    cfg = load_config()
    if args.headed:
        cfg["headless"] = False

    state = load_state()
    items = find_items(args)

    if args.platforms:
        platforms = resolve(args.platforms.split(","))
    else:
        enabled = cfg.get("platforms", {})
        platforms = [k for k in ALL if enabled.get(k, {}).get("enabled", True)]

    summary: list[dict] = []
    for item_root in items:
        try:
            item = load_item(item_root)
        except Exception as e:
            print(f"[跳过] {item_root.name}: {e}")
            continue

        item.platform_overrides = item.meta.get("platforms", {})
        print(f"\n=== 条目: {item.title or item.id}  ({item.id}) ===")

        for pf in platforms:
            cls = ALL[pf]
            key = f"{item.id}/{pf}"
            if not args.force and state.get(key, {}).get("status") in ("published", "draft"):
                print(f"  [{cls.display}] 已发布过（{state[key]['status']}），跳过（--force 可重发）")
                continue
            # 条目级 skip
            if pf in item.meta.get("skip", []):
                print(f"  [{cls.display}] meta.json 标记 skip，跳过")
                continue

            print(f"  [{cls.display}] 准备素材…")
            prep = prepare(pf, item)
            imgs = len([l for l in (prep / 'images.txt').read_text(encoding='utf-8').splitlines() if l.strip()])
            print(f"    标题 {len((prep / 'title.txt').read_text(encoding='utf-8'))} 字，"
                  f"正文 {len((prep / 'body.txt').read_text(encoding='utf-8'))} 字，图片 {imgs} 张")

            if args.dry_run:
                print(f"    [dry-run] 跳过实际发布")
                state[key] = {"status": "dry-run", "at": time.strftime("%Y-%m-%d %H:%M:%S")}
                continue

            print(f"    发布中…")
            t0 = time.time()
            res = cls(cfg).publish(prep, headed=None, draft=args.draft)
            dt = time.time() - t0
            mark = {"published": "✔ 已发布", "draft": "✔ 已存草稿",
                    "skipped": "– 跳过", "failed": "✘ 失败"}.get(res.status, res.status)
            print(f"    {mark}（{dt:.0f}s）{res.message}")
            if res.url:
                print(f"    链接: {res.url}")
            for lg in res.logs:
                print(f"    留证: {lg}")
            state[key] = res.to_dict()

        save_state(state)

    if not args.dry_run:
        print("\n完成。状态已写入 publisher/state.json")


if __name__ == "__main__":
    main()
