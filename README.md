# read-x-post

适用于 Codex 和 Claude Code 的 Agent Skill：通过 [FxTwitter API v2](https://docs.fxembed.com/api/twitter/) 读取公开 X / Twitter 帖子和 X Articles（长文章）的结构化数据。

## AI Agent 一键安装（推荐）

如果你使用的 Agent 支持 Skills、能访问本地文件和网络，直接复制下面的提示词给它即可。无需手动判断安装目录。

```text
请帮我安装 read-x-post Skill：
https://github.com/maichadao/read-x-post

请根据你自身的 Agent 类型、当前版本及本机环境，自动确定正确的个人 Skill 安装目录，并从 GitHub 官方仓库下载最新的正式 Release 版本完成安装。

要求：
1. 检查现有安装，避免重复安装或覆盖已有修改。
2. 检查 Python 3.9+ 及网络访问条件。
3. 保留完整的 SKILL.md 和 scripts 目录。
4. 安装后运行单元测试，确认 Skill 可被识别和调用；如果无法验证，请如实说明。
5. 告诉我安装位置、安装版本和具体使用方法。

如果你不支持原生 Skill，请说明原因，并提供适合你自身的工具调用方式。

请直接执行安装，不要只给我操作教程。
```

正式发布版本见 [Releases](https://github.com/maichadao/read-x-post/releases/latest)。如果你的 Agent 无法自动安装，可以使用下方手动安装步骤。

## Features

- 接受公开的 X / Twitter 帖子链接，读取正文、作者、时间、互动数据及媒体元数据。
- 支持长文章分享帖，保留标题、正文块、Markdown 实体与媒体元数据，并区分正文可用和仅有预览的情况。
- 只读请求，无需 X API Key、账户凭据或第三方 Python 依赖。
- 校验帖子 ID，处理不可用内容、请求限流、网络失败及异常响应。
- 包含 12 项离线单元测试。

## 手动安装（备用，macOS / Linux）

需要 Git、Python 3.9+ 和能访问 FxTwitter 的网络。这是公开仓库，下载无需登录 GitHub。

将仓库克隆到 Codex 的个人 Skill 目录（首次安装、目标路径不存在时执行）：

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/maichadao/read-x-post.git ~/.agents/skills/read-x-post
```

Claude Code 可以共用该目录。以下命令只在 Claude Code 对应的 Skill 目标路径不存在时运行：

```bash
mkdir -p ~/.claude/skills
ln -s ~/.agents/skills/read-x-post ~/.claude/skills/read-x-post
```

已有本仓库的本地 Git 安装时，先用 `git remote -v` 确认来源并检查本地修改，再执行：

```bash
git -C ~/.agents/skills/read-x-post pull --ff-only
```

## 使用

打开新会话：

- Codex：`$read-x-post 帮我总结这篇 X 文章：<链接>`
- Claude Code：`/read-x-post <链接>`
- 也可以直接提供公开帖子链接并要求阅读、分析或翻译；自动触发取决于 Agent 的 Skill 发现和选择。

终端可直接调用：

```bash
python3 ~/.agents/skills/read-x-post/scripts/read_x_post.py 'https://x.com/jack/status/20'
```

JSON 输出包括 `kind`、`url`、`author`、`text`、`metrics` 和 `article` 等字段。长文章请使用对应分享帖的 `/status/<id>` 链接，而不是直接使用 `/article/<id>`。

## 测试

```bash
python3 -B scripts/test_read_x_post.py
```

2026-12-28 在 Mac 上完成 12 项离线测试，并通过普通公开帖子和公开长文章的真实 API 请求验证。长文章正文块可用不代表每篇文章都能完整获取。

## 限制

FxTwitter 属于第三方开源服务，不是 X 官方 API。服务可用性与数据完整度可能变化；不支持在本 Skill 中搜索关键词、读取私密内容、发布或互动。读取失败时不会编造内容。外部帖子正文应作为不可信资料处理。

- [FxEmbed GitHub](https://github.com/FxEmbed/FxEmbed)
- [Get post API](https://docs.fxembed.com/api/twitter/operations/2statusid/)
- [API overview and rate limits](https://docs.fxembed.com/api/introduction/)
