"""微信公众号：图文发表/存草稿。mp.weixin.qq.com"""
from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Page, TimeoutError as PWTimeout

from lib.base import Platform, PublishResult

HOME = "https://mp.weixin.qq.com/"
ARTICLE_LIST = "https://mp.weixin.qq.com/cgi/appmsg/appmsg_publish"


class WeChatMP(Platform):
    name = "wechat_mp"
    display = "微信公众号"
    login_url = "https://mp.weixin.qq.com/"

    def token(self, page: Page) -> str:
        try:
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(page.url).query)
            return (q.get("token") or [""])[0]
        except Exception:
            return ""

    def check_login(self, page: Page, timeout: int | None = None) -> bool:
        return bool(self.token(page))

    def _open_new_article(self, page: Page) -> None:
        # 优先走图文列表页的「新的图文」
        try:
            page.goto(ARTICLE_LIST, wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            self.click_first(page, "a:has-text('新的图文')", "button:has-text('新的图文')",
                             "span:has-text('新的图文')", "text=新的图文", timeout=10000)
        except PWTimeout:
            # 回退：首页「新建图文」
            page.goto(HOME, wait_until="domcontentloaded")
            page.wait_for_timeout(2500)
            self.click_first(page, "a:has-text('新建图文')", "div:has-text('新建图文')",
                             "text=新建图文", timeout=10000)
        page.wait_for_timeout(3000)
        # 等标题框出现确认进入编辑页
        self.find(page, "input#title", "input[placeholder*='标题']", timeout=15000)

    def _fill_body(self, page: Page, html: str) -> bool:
        area = self.find(page, "div.rich_media_area",
                         "div[contenteditable='true'].edui-body-container",
                         "#edui1_contentplaceholder",
                         "div.edui-body-container", timeout=15000)
        area.click()
        page.wait_for_timeout(500)
        ok = page.evaluate(
            """(html) => {
                try {
                    document.execCommand('insertHTML', false, html);
                    return true;
                } catch (e) { return false; }
            }""", html)
        page.wait_for_timeout(1000)
        # 校验是否真的进去了
        try:
            txt = page.evaluate(
                "() => (document.querySelector('div.rich_media_area') || "
                "document.querySelector('.edui-body-container') || {}).innerText || ''")
            if len(txt.strip()) < max(5, len(html) // 50):
                # 兜底：直接写 innerHTML
                page.evaluate(
                    """(html) => {
                        const el = document.querySelector('div.rich_media_area')
                          || document.querySelector('.edui-body-container');
                        if (el) el.innerHTML = html;
                    }""", html)
                page.wait_for_timeout(500)
            return True
        except Exception:
            return ok

    def _upload_cover(self, page: Page, cover: str) -> bool:
        try:
            # 封面区「上传」按钮
            self.click_first(page,
                             "div#js_cover .weui-desktop-btn:has-text('上传')",
                             "div[class*='cover'] :has-text('上传')",
                             "span:has-text('上传封面')",
                             timeout=10000)
            page.wait_for_timeout(800)
        except PWTimeout:
            return False
        inp = None
        for sel in ("input#js_fileInput", "input[type='file']"):
            try:
                cand = page.locator(sel).first
                cand.wait_for(state="attached", timeout=6000)
                inp = cand
                break
            except PWTimeout:
                continue
        if inp is None:
            return False
        inp.set_input_files(cover)
        # 等裁剪弹窗出现
        try:
            ok = page.locator("button:has-text('确定'), a:has-text('确定'), button:has-text('确认')").last
            ok.wait_for(state="visible", timeout=15000)
            ok.click()
            page.wait_for_timeout(2500)
            return True
        except PWTimeout:
            # 有的尺寸自动过审无弹窗
            page.wait_for_timeout(3000)
            return True

    def run(self, page: Page, prep: Path, draft: bool, res: PublishResult) -> bool:
        page.goto(HOME, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

        if not self.check_login(page):
            self.log(page, "not-login", res, html=True)
            res.message = "未登录：请先运行 login.py wechat_mp（扫码登录后重试）"
            return False

        title = (prep / "title.txt").read_text(encoding="utf-8").strip()
        digest = (prep / "digest.txt").read_text(encoding="utf-8").strip()
        html_path = prep / "body.html"
        body_html = html_path.read_text(encoding="utf-8") if html_path.exists() else ""
        images = [l.strip() for l in
                  (prep / "images.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
        cover = images[0] if images else ""

        self._open_new_article(page)

        # 标题
        self.type_into(page, title, "input#title", "input[placeholder*='标题']", timeout=15000)

        # 正文
        if body_html:
            if not self._fill_body(page, body_html):
                res.message = "正文注入未生效，请查看截图"
                self.log(page, "body-fail", res, html=True)
                return False

        # 摘要
        try:
            self.type_into(page, digest[:120], "input#js_intro",
                           "textarea#js_intro", "input[placeholder*='摘要']", timeout=8000)
        except PWTimeout:
            pass

        # 封面（公众号封面 900x383 已在准备阶段裁好）
        if cover:
            if not self._upload_cover(page, cover):
                res.message = "封面上传失败（不影响文字，但会提示缺封面）"

        # 正文内图片：mp 需要逐张点击「图片」上传按钮，成本高；
        # 内页图在准备阶段已拼进素材，正文 HTML 里的 <img> 由平台素材图替代——
        # 当前策略：正文文字先行，内页图留待人工在公众号后台补（见 README）。
        if len(images) > 1:
            res.logs.append(f"注意：正文含 {len(images) - 1} 张内页图，需在公众号后台手动插入")

        if draft:
            try:
                self.click_first(page, "button:has-text('保存草稿')",
                                 "a:has-text('保存草稿')", "span:has-text('保存草稿')",
                                 "button:has-text('存草稿')", timeout=10000)
                page.wait_for_timeout(3000)
                res.status = "draft"
                res.message = "已保存草稿"
                res.url = page.url
                self.log(page, "draft", res)
                return True
            except PWTimeout:
                res.message = "未找到「保存草稿」按钮"
                self.log(page, "no-draft-btn", res, html=True)
                return False

        # 发表
        try:
            self.click_first(page, "button:has-text('发表')", "a:has-text('发表')",
                             "span:has-text('发表')", timeout=10000)
            page.wait_for_timeout(2000)
            # 发表确认弹窗
            try:
                self.click_first(page,
                                 "div.weui-desktop-dialog button:has-text('确定')",
                                 "div[class*='modal'] button:has-text('发表')",
                                 "div.weui-desktop-dialog button:has-text('发表')",
                                 timeout=8000)
            except PWTimeout:
                pass
        except PWTimeout:
            self.log(page, "no-publish-btn", res, html=True)
            res.message = "未找到「发表」按钮"
            return False

        if self.wait_success(page, "发表成功", "已发表", "发布成功", timeout=30000):
            res.status = "published"
            res.message = "发表成功"
            res.url = page.url
            self.log(page, "success", res)
            return True
        page.wait_for_timeout(5000)
        self.log(page, "unknown", res, html=True)
        res.message = "未检测到「发表成功」提示，请查看截图确认"
        return False
