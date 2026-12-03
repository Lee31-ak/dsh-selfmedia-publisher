# dsh-selfmedia-publisher

把「文案模板 + 图片 → 新文案 → 一键/定时发布到小红书、抖音、微博、公众号」封装成一个
DeepSeek Harness 插件（bundle）。安装后，profile 里的任何会话都获得 `selfmedia-publish` 技能：
喂模板和图片即可创作，说「一键发布」即可发布。

## 安装

需要 DSH（DeepSeek Harness）已运行。

**方式 A — GUI**：DSH 网页 → **插件** → **添加插件** → 选择本目录（或 clone 下来的目录）。

**方式 B — 命令行**（有 `dsh` CLI 时）：

```bash
git clone <本仓库地址>
dsh --profile <你的profile> plugin add ./dsh-selfmedia-publisher
```

**方式 C — 会话内**：让 DSH 会话调用 `plugin_manager` 工具，`install_bundle`，
`target` 填本目录的绝对路径。

安装成功后，**新会话**中即可使用（已存在的会话需要新开会话）。

## 使用

在任意会话里（推荐专用一个「创作」会话）：

1. **首次**：让会话引导初始化工作区（自动运行 bootstrap），然后 `login.py` 扫码登录各平台。
2. **创作**：把文案模板（结构模板或参考范文）+ 要发的图片发给会话 → 得到新文案 → 自动落盘
   `outbox/<日期-slug>/`。
3. **发布**：说「一键发布」/「发布小红书抖音」/「每天 9 点定时发布」。

## 环境要求

- macOS（已按 Chrome 浏览器自动化验证；其他系统应可运行但未经测试）
- Python 3.10+（macOS: `xcode-select --install`）
- Google Chrome（自动化复用系统 Chrome，不需要额外下载浏览器）
- 各平台创作者账号的 Web 登录（扫码）

## 目录结构

```
├── index.js            Host 插件：注册 selfmedia-publish 技能
├── cordis.patch.yml    Cordis 补丁：插入插件行
├── skills/selfmedia-publish/SKILL.md   技能正文（含 {{PLUGIN_DIR}} 占位符）
├── assets/
│   ├── setup.sh        工作区 bootstrap（复制 publisher + venv + 依赖 + 约定文件）
│   ├── publisher/      Python 发布器（publish.py / login.py / 四个平台模块）
│   ├── template/       outbox 条目模板
│   └── AGENTS.md.tpl   工作区约定模板
├── locale/             插件管理器显示文案（en/zh）
└── docs/DETAIL.md      插件详情页
```

## 已知限制

- 依赖各平台网页 UI，改版后可能需要修选择器（失败自动截图+存页面到 `publisher/.logs/`）。
- 公众号：未认证账号只能存草稿；认证账号每天 1 篇。
- 定时发布需要当时电脑开机且 DSH 在运行。
- `publisher/.sessions/` 是登录态，敏感数据，勿外传。

## 许可证

MIT
