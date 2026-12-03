# 自媒体创作工作区

本目录是「创作 → 一键发布」流水线的工作区。任何在本目录工作的会话都应遵守以下约定。

## 角色分工（建议）

- **创作会话**（如「自媒体工作台」）：用户喂「文案模板 + 要发布的图片」，产出新文案并落盘。
- **发布**：任何会话都可以执行；用户说「一键发布」时运行下方命令。

## 创作工作流

1. 用户提供素材：**文案模板**（结构模板或参考范文）+ **图片**（截图/产品图/海报等）。
2. 理解图片：
   - 当前模型能看图时直接看；
   - 不能看图时用 OCR 提取图中文字，并向用户补问一句画面内容。
3. 按模板生成新文案（标题 + 正文），口语化、有钩子、结尾带互动。
4. **落盘到 `outbox/<YYYY-MM-DD-短slug>/`**（格式见 `outbox/_template/`）：
   - `title.txt` —— 标题（建议 ≤20 字，小红书限制）
   - `content.md` —— 正文（Markdown）
   - `cover.jpg` —— 封面（可复用 images 里的主图）
   - `images/` —— 其余配图（jpg/png）
   - `meta.json` —— 可选：tags、各平台专属标题/正文、skip 列表
5. 向用户展示草稿并确认后再发布。

## 一键发布

```bash
# 发布 outbox 最新一条 → 所有启用平台（小红书/抖音/微博/公众号）
publisher/.venv/bin/python publisher/publish.py --latest

# 只发指定平台（别名：xhs dy wb wechat）
publisher/.venv/bin/python publisher/publish.py --latest --platforms xiaohongshu,douyin

# 公众号存草稿而不是直接发表
publisher/.venv/bin/python publisher/publish.py --latest --draft

# 有头模式（可见浏览器，排查问题时用）
publisher/.venv/bin/python publisher/publish.py --latest --headed

# 只准备素材不发布
publisher/.venv/bin/python publisher/publish.py --latest --dry-run
```

首次使用先登录（每个平台一次，扫码）：

```bash
publisher/.venv/bin/python publisher/login.py            # 全部平台
publisher/.venv/bin/python publisher/login.py xhs dy     # 指定平台
```

定时发布：用 DSH 定时任务到点执行 `publish.py`（需电脑开机、DSH 运行中）。

## 流水线状态

- 发布状态：`publisher/state.json`（条目/平台 → published|draft|failed）
- 失败留证：`publisher/.logs/`（截图 + 页面 HTML，平台改版时用于修选择器）
- 素材准备缓存：`publisher/.prep/`
- 平台开关/参数：`publisher/config.json`

## 注意事项

- 发布是真实外发动作：执行前向用户确认目标平台（除非用户已明确指定）。
- 公众号每天只能发表 1 篇；未认证账号无法直接发表，只能存草稿。
- 已发布的条目不要删除 outbox 文件夹。
- 登录态保存在 `publisher/.sessions/`，属敏感数据，勿外传。
