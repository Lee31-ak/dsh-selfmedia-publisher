#!/usr/bin/env python3
"""首次登录（或登录态过期后重新登录）。

为每个平台启动一个独立浏览器窗口，你扫码/输密码登录，
脚本检测到登录成功后自动保存登录态到 publisher/.sessions/<平台>/。

用法：
  python login.py                 # 依次登录所有平台
  python login.py xhs wechat_mp   # 只登录指定平台（支持别名）
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

PUB = Path(__file__).resolve().parent
sys.path.insert(0, str(PUB))

from lib.base import load_config                      # noqa: E402
from platforms import ALL, resolve                    # noqa: E402
from playwright.sync_api import sync_playwright       # noqa: E402

WAIT_SECONDS = 300


def wait_login(pf, page, timeout: int = WAIT_SECONDS) -> bool:
    """页面只加载一次，轮询纯检测，避免重置扫码二维码。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if pf.check_login(page, timeout=3000):
                return True
        except Exception:
            pass
        page.wait_for_timeout(3000)
    return False


def main() -> None:
    names = sys.argv[1:] or list(ALL)
    platforms = resolve(names)
    cfg = load_config()

    for name in platforms:
        cls = ALL[name]
        pf = cls(cfg)
        print(f"\n{'=' * 50}\n▶ 登录「{cls.display}」…\n{'=' * 50}")
        print("即将打开浏览器窗口，请在窗口里扫码 / 输入密码登录。")
        print(f"（{WAIT_SECONDS // 60} 分钟内完成即可，成功后自动保存）\n")
        ok = False
        with sync_playwright() as pw:
            ctx = pf.context(pw, headed=True)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(pf.login_url, wait_until="domcontentloaded")
                ok = wait_login(pf, page)
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass
        if ok:
            print(f"✔ {cls.display} 登录成功，登录态已保存到 .sessions/{name}/")
        else:
            print(f"✘ {cls.display} 未在超时时间内登录成功（可稍后重试）")

    print("\n全部完成。之后可用 publish.py 一键发布。")


if __name__ == "__main__":
    main()
