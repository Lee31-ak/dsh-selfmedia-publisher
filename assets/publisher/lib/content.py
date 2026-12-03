"""内容装载与平台适配：标题/正文截断、Markdown 转纯文本与微信 HTML、图片规格处理。"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import markdown
from PIL import Image

WORKSPACE = Path(__file__).resolve().parents[2]
OUTBOX = WORKSPACE / "outbox"
PREP = Path(__file__).resolve().parents[1] / ".prep"


@dataclass
class PlatformSpec:
    """各平台对内容形态的约束。"""
    title_max: int = 100
    body_max: int = 5000
    max_images: int = 18
    # 封面/内页目标尺寸 (w, h)；None 表示只压缩不裁剪
    cover_size: tuple[int, int] | None = None
    page_size: tuple[int, int] | None = None
    use_html_body: bool = False
    aspect: float | None = None  # w/h，用于无显式尺寸时


# 平台规格（经验值，可随平台改版调整）
SPECS: dict[str, PlatformSpec] = {
    "xiaohongshu": PlatformSpec(title_max=20, body_max=1000, max_images=18,
                                cover_size=(1242, 1656), page_size=(1242, 1656)),
    "douyin": PlatformSpec(title_max=30, body_max=2000, max_images=20,
                           cover_size=(1080, 1440), page_size=(1080, 1440)),
    "weibo": PlatformSpec(title_max=0, body_max=2000, max_images=18,
                          cover_size=None, page_size=(1080, 1080)),
    "wechat_mp": PlatformSpec(title_max=64, body_max=20000, max_images=30,
                              cover_size=(900, 383), page_size=(1080, None),
                              use_html_body=True),
}


@dataclass
class Item:
    """一条创作成品（outbox 下的一个文件夹）。"""
    root: Path
    title: str = ""
    text: str = ""            # 纯文本正文
    html: str = ""            # 微信 HTML 正文
    cover: Path | None = None
    images: list[Path] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    digest: str = ""
    meta: dict = field(default_factory=dict)
    platform_overrides: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.root.name


def _read_text(p: Path, default: str = "") -> str:
    return p.read_text(encoding="utf-8").strip() if p.exists() else default


def load_item(root: Path) -> Item:
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"内容目录不存在: {root}")
    item = Item(root=root)

    meta_path = root / "meta.json"
    if meta_path.exists():
        try:
            item.meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ValueError(f"{meta_path} 不是合法 JSON: {e}")

    item.title = _read_text(root / "title.txt") or str(item.meta.get("title", "")).strip()
    md = _read_text(root / "content.md") or _read_text(root / "content.txt")
    if not md and not item.title:
        raise ValueError(f"{root} 里既没有 title.txt 也没有 content.md")
    item.text = _md_to_text(md)
    item.html = _md_to_html(md) if any(SPECS[p].use_html_body for p in SPECS) else ""

    item.tags = list(item.meta.get("tags", []))
    item.digest = str(item.meta.get("digest", "")) or (item.text[:100] + "…" if len(item.text) > 100 else item.text)

    # 图片：cover 优先，images/ 目录其余文件按文件名排序
    cover_cand = root / str(item.meta.get("cover", "cover.jpg"))
    if cover_cand.exists():
        item.cover = cover_cand
    img_dir = root / "images"
    files: list[Path] = []
    if img_dir.is_dir():
        files = sorted(p for p in img_dir.iterdir()
                       if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and p.is_file())
    item.images = [p for p in files if p != item.cover]
    if item.cover is None and files:
        item.cover = files[0]
        item.images = [p for p in files if p != item.cover]
    return item


def _md_to_text(md: str) -> str:
    """Markdown -> 适合社交平台正文的纯文本（去掉标记符号，保留可读结构）。"""
    if not md.strip():
        return ""
    html = markdown.markdown(md, extensions=["tables", "fenced_code"])
    out: list[str] = []
    # 块级元素换成换行
    html = re.sub(r"</(p|h1|h2|h3|h4|li|blockquote|div|tr|pre)>", "\n", html)
    html = re.sub(r"<(h1|h2|h3|h4)[^>]*>", "\n", html)
    html = re.sub(r"<li[^>]*>", "• ", html)
    html = re.sub(r"<br\s*/?>", "\n", html)
    # 链接保留文字；图片丢弃
    html = re.sub(r"<img[^>]*>", "", html)
    html = re.sub(r"<a[^>]*>(.*?)</a>", r"\1", html)
    # 去掉其余标签
    html = re.sub(r"<[^>]+>", "", html)
    import html as _html
    text = _html.unescape(html)
    for line in text.splitlines():
        s = line.strip()
        if s:
            out.append(s)
    return "\n".join(out)


_STYLE_MAP = [
    (re.compile(r"<h1([^>]*)>"), "<h1 style='margin:18px 0 10px;font-size:22px;font-weight:700;'>"),
    (re.compile(r"<h2([^>]*)>"), "<h2 style='margin:18px 0 10px;font-size:20px;font-weight:700;'>"),
    (re.compile(r"<h3([^>]*)>"), "<h3 style='margin:14px 0 8px;font-size:17px;font-weight:700;'>"),
    (re.compile(r"<h4([^>]*)>"), "<h4 style='margin:12px 0 6px;font-size:16px;font-weight:700;'>"),
    (re.compile(r"<p([^>]*)>"), "<p style='margin:0 0 12px;font-size:15px;line-height:1.75;color:#333;'>"),
    (re.compile(r"<strong([^>]*)>"), "<strong style='font-weight:700;'>"),
    (re.compile(r"<blockquote([^>]*)>"), "<blockquote style='margin:0 0 12px;padding:8px 12px;border-left:4px solid #ddd;background:#f7f7f7;color:#666;'>"),
    (re.compile(r"<li([^>]*)>"), "<li style='margin:0 0 6px;font-size:15px;line-height:1.7;'>"),
    (re.compile(r"<ul([^>]*)>"), "<ul style='margin:0 0 12px;padding-left:22px;'>"),
    (re.compile(r"<ol([^>]*)>"), "<ol style='margin:0 0 12px;padding-left:22px;'>"),
    (re.compile(r"<code([^>]*)>"), "<code style='background:#f5f5f5;padding:1px 4px;border-radius:3px;font-size:14px;'>"),
    (re.compile(r"<pre([^>]*)>"), "<pre style='background:#f5f5f5;padding:10px;border-radius:6px;white-space:pre-wrap;font-size:13px;'>"),
]


def _md_to_html(md: str) -> str:
    """Markdown -> 微信兼容 HTML（微信会剥掉 class，所以全部用内联样式）。"""
    if not md.strip():
        return ""
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"【图：\1】", md)      # 图片占位（图片走上传接口）
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)          # 链接保留文字
    html = markdown.markdown(text, extensions=["tables", "fenced_code"])
    for pat, rep in _STYLE_MAP:
        html = pat.sub(rep, html)
    html = re.sub(r"<table([^>]*)>",
                  "<table style='border-collapse:collapse;width:100%;margin:0 0 12px;font-size:14px;'>", html)
    html = re.sub(r"<th([^>]*)>", "<th style='border:1px solid #e5e5e5;padding:6px 8px;background:#f7f7f7;'>", html)
    html = re.sub(r"<td([^>]*)>", "<td style='border:1px solid #e5e5e5;padding:6px 8px;'>", html)
    return html


# ---------------- 图片准备 ----------------

def _fit(img: Image.Image, size: tuple[int, int | None]) -> Image.Image:
    """按目标尺寸处理：高度 None 表示只限宽；否则居中裁剪到精确比例后缩放。"""
    tw, th = size
    if th is None:
        if img.width > tw:
            ratio = tw / img.width
            img = img.resize((tw, max(1, round(img.height * ratio))), Image.LANCZOS)
        return img
    # 中心裁剪到目标比例
    target_ratio = tw / th
    cur = img.width / img.height
    if abs(cur - target_ratio) < 1e-3:
        box = (0, 0, img.width, img.height)
    elif cur > target_ratio:  # 太宽
        w = round(img.height * target_ratio)
        box = ((img.width - w) // 2, 0, (img.width + w) // 2, img.height)
    else:                     # 太高
        h = round(img.width / target_ratio)
        box = (0, (img.height - h) // 2, img.width, (img.height + h) // 2)
    img = img.crop(box).resize((tw, th), Image.LANCZOS)
    return img


def _save(img: Image.Image, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    if dst.suffix.lower() == ".png" and img.mode == "L":
        img.save(dst)
    else:
        img.save(dst, "JPEG", quality=90)


def _load_image(p: Path) -> Image.Image:
    img = Image.open(p)
    img.load()
    return img


def prepare(platform: str, item: Item) -> Path:
    """为某平台生成一套准备好的素材，返回目录。"""
    spec = SPECS[platform]
    out = PREP / item.id / platform
    out.mkdir(parents=True, exist_ok=True)

    title = item.platform_overrides.get(platform, {}).get("title", item.title) or item.title
    if spec.title_max > 0 and len(title) > spec.title_max:
        title = title[: spec.title_max - 1] + "…"
    (out / "title.txt").write_text(title.strip(), encoding="utf-8")

    body = item.platform_overrides.get(platform, {}).get("body", item.text) or item.text
    if spec.body_max > 0 and len(body) > spec.body_max:
        body = body[: spec.body_max - 1] + "…"
    (out / "body.txt").write_text(body, encoding="utf-8")
    if spec.use_html_body:
        (out / "body.html").write_text(item.html, encoding="utf-8")
    (out / "tags.txt").write_text("\n".join(item.tags), encoding="utf-8")
    (out / "digest.txt").write_text(item.digest, encoding="utf-8")

    # 图片
    srcs: list[Path] = []
    if item.cover is not None:
        srcs.append(item.cover)
    srcs.extend(item.images)
    srcs = srcs[: spec.max_images]

    paths: list[Path] = []
    for i, src in enumerate(srcs):
        img = _load_image(src)
        size = spec.cover_size if i == 0 else spec.page_size
        if size:
            img = _fit(img, size)
        elif spec.aspect:  # 仅压缩，不改变比例：限最长边
            m = max(img.size)
            if m > 1600:
                r = 1600 / m
                img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
        ext = ".jpg"
        if src.suffix.lower() == ".png" and img.mode in ("RGBA", "P"):
            ext = ".png"
        dst = out / f"img_{i:02d}{ext}"
        _save(img, dst)
        paths.append(dst)
    (out / "images.txt").write_text("\n".join(str(p) for p in paths), encoding="utf-8")
    return out
