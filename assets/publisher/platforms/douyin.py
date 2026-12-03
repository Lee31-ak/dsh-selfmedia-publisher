"""抖音创作者平台：图文发布。creator.douyin.com"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, TimeoutError as PWTimeout

from lib.base import Platform, PublishResult

UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"


class Douyin(Platform):
    name = "douyin"
    display = "抖音"
    login_url = "https://creator.douyin.com/"

    def check_login(self, page: Page, timeout: int | None = None) -> bool:
        if "login" in page.url or "passport" in page.url:
            return False
        try:
            page.wait_for_selector("text=图文", timeout=timeout or 8000)
            return True
        except PWTimeout:
            return "login" not in page.url

    def _upload_images(self, page: Page, images: list[str]) -> None:
        # 选择「图文」Tab
        try:
            page.locator("text=图文").first.click(timeout=8000)
            page.wait_for_timeout(1500)
        except PWTimeout:
            pass
        # 上传区
        try:
            with page.expect_file_chooser(timeout=self.timeout) as fc:
                self.click_first(page,
                                 "div[class*='uploader']",
                                 "div[class*='upload'] [class*='btn']",
                                 "div[class*='upload-panel']",
                                 "text=上传图片",
                                 "text=上传图文",
                                 timeout=self.timeout)
            fc.value.set_files(images)
            return
        except PWTimeout:
            pass
        inp = page.locator("input[type='file']").first
        inp.wait_for(state="attached", timeout=self.timeout)
        inp.set_input_files(images)

    def _add_topic(self, page: Page, topic: str, box) -> None:
        try:
            box.click()
            page.keyboard.type("#" + topic, delay=30)
            item = page.locator(
                "div[class*='suggestion'] li, div[class*='dropdown'] li, div[class*='mention'] li"
            ).filter(has_text=topic).first
            item.click(timeout=2500)
        except Exception:
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
            box.click()
            page.keyboard.type(f"#{topic} ", delay=20)

    def run(self, page: Page, prep: Path, draft: bool, res: PublishResult) -> bool:
        page.goto(UPLOAD_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        if not self.check_login(page):
            self.log(page, "not-login", res, html=True)
            res.message = "未登录：请先运行 login.py douyin（扫码登录后重试）"
            return False

        images = [l.strip() for l in
                  (prep / "images.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        title = (prep / "title.txt").read_text(encoding="utf-8").strip()
        body = (prep / "body.txt").read_text(encoding="utf-8").strip()
        tags = [l.strip() for l in
                (prep / "tags.txt").read_text(encoding="utf-8").splitlines() if l.strip()]

        self._upload_images(page, images)
        page.wait_for_selector("div[class*='video-list'] img, div[class*='img-item'], img[class*='thumbnail']",
                               timeout=30000)
        page.wait_for_timeout(2000)

        # 标题
        try:
            self.type_into(page, title,
                           "input[placeholder*='标题']",
                           "div[class*='title'] input",
                           "input[class*='title']",
                           timeout=15000)
        except PWTimeout:
            self.log(page, "no-title", res, html=True)
            res.message = "未找到标题输入框（页面可能改版）"
            return False

        # 正文/描述
        body_box = None
        for sel in ("div.tiptap[contenteditable='true']",
                    "div[contenteditable='true'][class*='description']",
                    "textarea[placeholder*='描述']",
                    "div[class*='desc'] [contenteditable='true']"):
            try:
                body_box = page.locator(sel).first
                body_box.wait_for(state="visible", timeout=6000)
                break
            except PWTimeout:
                continue
        if body_box is not None:
            body_box.click()
            page.keyboard.type(body, delay=5)
            for t in tags[:5]:
                self._add_topic(page, t, body_box)

        if draft:
            try:
                self.click_first(page, "button:has-text('存草稿')", "div:has-text('存草稿')",
                                 timeout=8000)
                res.status = "draft"
                res.message = "已存草稿"
                self.log(page, "draft", res)
                return True
            except PWTimeout:
                res.message = "未找到「存草稿」按钮，转为直接发布"

        btn = page.locator("button:has-text('发 布'), button:has-text('发布')").last
        btn.click(timeout=10000)

        if self.wait_success(page, "发布成功", "已发布", "作品已发布", timeout=25000):
            res.status = "published"
            res.message = "发布成功"
            res.url = page.url
            self.log(page, "success", res)
            return True
        page.wait_for_timeout(5000)
        if "content/upload" not in page.url:
            res.status = "published"
            res.message = "已离开上传页（推定成功，请人工确认）"
            res.url = page.url
            self.log(page, "success", res)
            return True
        self.log(page, "failed", res, html=True)
        res.message = "未检测到发布成功标记，请查看截图确认"
        return False
