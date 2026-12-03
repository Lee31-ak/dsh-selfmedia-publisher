"""平台注册表。"""
from .xiaohongshu import XiaoHongShu
from .douyin import Douyin
from .weibo import Weibo
from .wechat_mp import WeChatMP

ALL = {
    "xiaohongshu": XiaoHongShu,
    "douyin": Douyin,
    "weibo": Weibo,
    "wechat_mp": WeChatMP,
}

ALIASES = {
    "xhs": "xiaohongshu", "小红书": "xiaohongshu",
    "dy": "douyin", "抖音": "douyin",
    "wb": "weibo", "微博": "weibo",
    "wechat": "wechat_mp", "mp": "wechat_mp", "公众号": "wechat_mp", "wechat_mp": "wechat_mp",
}


def resolve(names: list[str]) -> list[str]:
    out = []
    for n in names:
        n = n.strip().lower()
        key = ALIASES.get(n, ALIASES.get(n, n))
        if key not in ALL:
            raise KeyError(f"未知平台: {n}（可选: {', '.join(ALL)}）")
        if key not in out:
            out.append(key)
    return out
