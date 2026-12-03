"""小红书创作平台：图文笔记发布。creator.xiaohongshu.com"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, TimeoutError as PWTimeout

from lib.base import Platform, PublishResult

PUBLISH_URL = "https://creator.xiaohongshu.com/publish/publish?source=official"


class XiaoHongShu(Platform):
    name = "xiaohongshu"
    display = "小红书"
    login_url = "https://creator.xiaohongshu.com/"

    def check_login(self, page: Page, timeout: int | None = None) -> bool:
        url = page.url
        if "login" in url or "passport" in url:
            return False
        # 登录后可见「发布笔记」入口
        try:
            page.wait_for_selector("text=发布笔记", timeout=timeout or 8000)
            return True
        except PWTimeout:
            return "login" not in page.url

    def _upload(self, page: Page, images: list[str]) -> None:
        # 优先 filechooser 方式（兼容隐藏 input）
        try:
            with page.expect_file_chooser(timeout=self.timeout) as fc:
                self.click_first(page,
                                 "div.upload-window",
                                 "div.d-upload",
                                 "div[class*='upload']",
                                 "input[type='file']",
                                 timeout=self.timeout)
            fc.value.set_files(images)
            return
        except PWTimeout:
            pass
        # 直接找文件 input
        inp = page.locator("input[type='file']").first
        inp.wait_for(state="attached", timeout=self.timeout)
        inp.set_input_files(images)

    def _add_topic(self, page: Page, topic: str, box) -> None:
        """尝试 # 话题下拉选择；失败则纯文本追加。"""
        try:
            box.click()
            page.keyboard.type("#" + topic, delay=30)
            item = page.locator(
                "div[class*='mention'] li, div[class*='suggest'] li, div[class*='dropdown'] li"
            ).filter(has_text=topic).first
            item.click(timeout=2500)
            return
        except Exception:
            try:
                page.keyboard.press("Escape")
            except Exception:
                pass
            box.click()
            page.keyboard.type(f"#{topic} ", delay=20)

    def run(self, page: Page, prep: Path, draft: bool, res: PublishResult) -> bool:
        page.goto(PUBLISH_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        if not self.check_login(page):
            self.log(page, "not-login", res, html=True)
            res.message = "未登录：请先运行 login.py xiaohongshu（扫码登录后重试）"
            return False

        images = [l.strip() for l in
                  (prep / "images.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        title = (prep / "title.txt").read_text(encoding="utf-8").strip()
        body = (prep / "body.txt").read_text(encoding="utf-8").strip()
        tags = [l.strip() for l in
                (prep / "tags.txt").read_text(encoding="utf-8").splitlines() if l.strip()]

        self._upload(page, images)
        # 等图片缩略图出现
        page.wait_for_selector("img[class*='upload'] , div[class*='media'] img",
                               timeout=30000)
        page.wait_for_timeout(2000)

        # 标题
        try:
            self.type_into(page, title,
                           "#title-textarea",
                           "textarea[placeholder*='标题']",
                           "div.mention-input input",
                           "input[placeholder*='标题']",
                           timeout=15000)
        except PWTimeout:
            self.log(page, "no-title", res, html=True)
            res.message = "未找到标题输入框（页面可能改版）"
            return False

        # 正文
        try:
            box = self.find(page, "#post-textarea",
                            "textarea[placeholder*='正文']",
                            "div[class*='content-input'] textarea",
                            timeout=15000)
            box.click()
            page.keyboard.type(body, delay=5)
            for t in tags[:5]:
                self._add_topic(page, t, box)
        except PWTimeout:
            res.message = "未找到正文输入框，仅标题已填写（发布前请人工检查）"

        if draft:
            self.click_first(page, "button:has-text('暂存离开')", "button:has-text('暂存')",
                             timeout=10000)
            res.status = "draft"
            res.message = "已存草稿"
            self.log(page, "draft", res)
            return True

        # 发布
        btn = page.locator("button.publish-btn")
        if btn.count() == 0 or not btn.first.is_visible():
            btn = page.locator("button:has-text('发 布'), button:has-text('发布')").last
        btn.click(timeout=10000)

        if self.wait_success(page, "发布成功", "已发布", "笔记已发布", timeout=25000):
            res.status = "published"
            res.message = "发布成功"
            res.url = page.url
            self.log(page, "success", res)
            return True
        # 有的版本发布成功后跳回首页
        page.wait_for_timeout(5000)
        if "publish" not in page.url:
            res.status = "published"
            res.message = "已离开发布页（推定成功，请人工确认）"
            res.url = page.url
            self.log(page, "success", res)
            return True
        self.log(page, "failed", res, html=True)
        res.message = "未检测到发布成功标记，请查看截图确认"
        return False
