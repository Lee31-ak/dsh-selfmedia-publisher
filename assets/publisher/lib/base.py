"""平台发布通用基类：持久化浏览器上下文、登录态检查、失败留证。"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from playwright.sync_api import (BrowserContext, Page, Playwright, sync_playwright,
                                 TimeoutError as PWTimeout)

PUB = Path(__file__).resolve().parents[1]
SESSIONS = PUB / ".sessions"
LOGS = PUB / ".logs"
CONFIG = PUB / "config.json"

LOGS.mkdir(exist_ok=True)
SESSIONS.mkdir(exist_ok=True)


def load_config() -> dict:
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {"chrome_channel": "chrome", "headless": True, "timeout_ms": 20000,
            "platforms": {}}


@dataclass
class PublishResult:
    platform: str
    status: str = "failed"          # published | draft | skipped | failed
    url: str = ""
    message: str = ""
    logs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"status": self.status, "url": self.url,
                "message": self.message, "at": time.strftime("%Y-%m-%d %H:%M:%S")}


class Platform:
    name = "base"
    display = "基类"
    login_url = ""

    def __init__(self, cfg: dict | None = None):
        self.cfg = cfg or load_config()
        self.timeout = int(self.cfg.get("timeout_ms", 20000))
        self.headless = bool(self.cfg.get("headless", True))
        self.channel = self._pick_channel()

    def _pick_channel(self) -> str | None:
        ch = self.cfg.get("chrome_channel", "chrome")
        if ch in ("chrome", "stable"):
            return "chrome" if Path("/Applications/Google Chrome.app").exists() else None
        if ch == "msedge":
            return "msedge"
        return None  # 使用 playwright 自带 chromium

    # ---------- 浏览器 ----------

    def context(self, pw: Playwright, headed: bool | None = None) -> BrowserContext:
        headless = (not headed) if headed is not None else self.headless
        return pw.chromium.launch_persistent_context(
            user_data_dir=str(SESSIONS / self.name),
            channel=self.channel,
            headless=headless,
            viewport={"width": 1440, "height": 900},
            locale="zh-CN",
            args=["--disable-blink-features=AutomationControlled"],
        )

    def check_login(self, page: Page, timeout: int | None = None) -> bool:
        """纯检测（不跳转页面）；子类实现。返回是否已登录。"""
        raise NotImplementedError

    def ensure_login(self, page: Page, timeout: int | None = None) -> bool:
        page.goto(self.login_url, wait_until="domcontentloaded")
        page.wait_for_timeout(2500)
        return self.check_login(page, timeout)

    # ---------- 工具 ----------

    def find(self, page: Page, *selectors: str, timeout: int | None = None):
        """依次尝试多个选择器，返回第一个可见元素。"""
        t = timeout or self.timeout
        last = None
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                loc.wait_for(state="visible", timeout=t)
                return loc
            except PWTimeout as e:
                last = e
        raise PWTimeout(f"未找到元素: {selectors} ({last})")

    def click_first(self, page: Page, *selectors: str, timeout: int | None = None) -> None:
        self.find(page, *selectors, timeout).click()

    def type_into(self, page: Page, text: str, *selectors: str, timeout: int | None = None) -> None:
        el = self.find(page, *selectors, timeout)
        el.click()
        el.fill(text)

    def log(self, page: Page, tag: str, result: PublishResult, html: bool = False) -> None:
        """失败/异常时截图并（可选）保存页面 HTML，方便定位改版。"""
        ts = time.strftime("%H%M%S")
        shot = LOGS / f"{self.name}-{tag}-{ts}.png"
        try:
            page.screenshot(path=str(shot))
            result.logs.append(str(shot))
        except Exception:
            pass
        if html:
            dump = LOGS / f"{self.name}-{tag}-{ts}.html"
            try:
                dump.write_text(page.content(), encoding="utf-8")
                result.logs.append(str(dump))
            except Exception:
                pass

    def wait_success(self, page: Page, *markers: str, timeout: int = 20000) -> bool:
        """等待页面出现任一成功标记文本。"""
        try:
            page.wait_for_selector(
                ", ".join(f"text={m}" for m in markers), timeout=timeout)
            return True
        except PWTimeout:
            return False

    # ---------- 主流程 ----------

    def publish(self, prep: Path, headed: bool | None = None,
                draft: bool = False) -> PublishResult:
        res = PublishResult(platform=self.name)
        with sync_playwright() as pw:
            ctx = self.context(pw, headed=headed)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.set_default_timeout(self.timeout)
                if not self.run(page, prep, draft, res):
                    res.status = res.status if res.status != "failed" else "failed"
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass
        return res

    def run(self, page: Page, prep: Path, draft: bool, res: PublishResult) -> bool:
        raise NotImplementedError
