"""微博：图文微博发布。weibo.com"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, TimeoutError as PWTimeout

from lib.base import Platform, PublishResult

HOME = "https://weibo.com/"


class Weibo(Platform):
    name = "weibo"
    display = "微博"
    login_url = "https://weibo.com/"

    def check_login(self, page: Page, timeout: int | None = None) -> bool:
        if "passport" in page.url or "login" in page.url:
            return False
        try:
            page.wait_for_selector("text=发微博, a:has-text('发布'), div:has-text('发布')",
                                   timeout=timeout or 8000)
            return True
        except PWTimeout:
            return "passport" not in page.url

    def _open_compose(self, page: Page) -> None:
        try:
            self.click_first(page,
                             "a.weibo-entry",
                             "a:has-text('发布')",
                             "div:has-text('发布') .icon",
                             "span:has-text('发布')",
                             timeout=10000)
            page.wait_for_timeout(2500)
        except PWTimeout:
            pass

    def _editor(self, page: Page):
        sels = ("div[contenteditable='true'].m-editor-content",
                "div[contenteditable='true'].m-editor__content",
                "div.m-editor-content[contenteditable='true']",
                "#weibo-1",
                "div[contenteditable='true']")
        return self.find(page, *sels, timeout=15000)

    def run(self, page: Page, prep: Path, draft: bool, res: PublishResult) -> bool:
        page.goto(HOME, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        if not self.check_login(page):
            self.log(page, "not-login", res, html=True)
            res.message = "未登录：请先运行 login.py weibo（扫码登录后重试）"
            return False

        body = (prep / "body.txt").read_text(encoding="utf-8").strip()
        title = (prep / "title.txt").read_text(encoding="utf-8").strip()
        images = [l.strip() for l in
                  (prep / "images.txt").read_text(encoding="utf-8").splitlines() if l.strip()]

        # 平台配置可把标题并入正文首行
        include_title = self.cfg.get("platforms", {}).get("weibo", {}).get("include_title", False)
        if include_title and title:
            body = f"{title}\n\n{body}" if body else title

        self._open_compose(page)
        editor = self._editor(page)
        editor.click()
        page.wait_for_timeout(500)
        # 用 execCommand 整段插入，避免逐字输入
        page.evaluate(
            "(t) => { document.execCommand('insertText', false, t); }", body)
        page.wait_for_timeout(800)

        if images:
            # 隐藏文件 input（编辑器内）
            inp = None
            for sel in ("input[type='file'][accept*='image']", "input[type='file']"):
                try:
                    cand = page.locator(sel).first
                    cand.wait_for(state="attached", timeout=6000)
                    inp = cand
                    break
                except PWTimeout:
                    continue
            if inp is None:
                # 点「上传图片」图标触发 filechooser
                try:
                    with page.expect_file_chooser(timeout=8000) as fc:
                        self.click_first(page,
                                         "span:has-text('上传图片')",
                                         "div[class*='upload'] [class*='icon']",
                                         timeout=8000)
                    fc.value.set_files(images)
                except PWTimeout:
                    self.log(page, "no-image-uploader", res, html=True)
                    res.message = "未找到图片上传入口，仅发送了文字"
            else:
                inp.set_input_files(images)
                page.wait_for_timeout(3000)

        if draft:
            res.status = "skipped"
            res.message = "微博无草稿流程，已跳过（--draft 对微博无效）"
            return True

        # 发送按钮
        btn = None
        for sel in ("button.send", "div.send", "button:has-text('发 送')", "button:has-text('发送')"):
            try:
                cand = page.locator(sel).last
                cand.wait_for(state="visible", timeout=8000)
                btn = cand
                break
            except PWTimeout:
                continue
        if btn is None:
            self.log(page, "no-send-btn", res, html=True)
            res.message = "未找到「发送」按钮（页面可能改版）"
            return False
        btn.click()

        if self.wait_success(page, "微博发送成功", "发送成功", "已发送", timeout=20000):
            res.status = "published"
            res.message = "发送成功"
            res.url = page.url
            self.log(page, "success", res)
            return True
        page.wait_for_timeout(4000)
        self.log(page, "unknown", res, html=True)
        res.message = "未检测到成功提示，请查看截图确认"
        return False
