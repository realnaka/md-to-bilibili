# md-to-bilibili

把一篇 Markdown 文章，一键变成**带 AI 配音、AI 配图、中文字幕的视频**，并自动投稿到 B 站。

不用剪辑，不用找图，不用自己配音——一条命令，从文字到成片。

## 它能做什么

- 🎙️ **文字变配音**：免费中文声音，可放慢、可换声（晓晓、云扬、云希……）
- 🖼️ **AI 自动配图**：按章节主题生成贴合内容的插画，**不需要任何 key**
- 💬 **中文字幕**：自动切句、和语音对齐、直接烧进画面，播放器里永远看得到
- 🎬 **1080p 成片 + 封面**：H.264 + AAC，开箱即用
- 📤 **扫码登录一次，之后批量自动投稿** B 站

AI 配图示例（由本工具按文章主题自动生成）：

![配图示例](examples/配图示例.png)

## 快速开始

### 1. 安装依赖

```bash
pip install edge-tts Pillow qrcode
# 投稿还需要：
pip install biliup
# 视频合成需要 ffmpeg：
#   macOS:  brew install ffmpeg
#   Linux:  sudo apt install ffmpeg
```

### 2. 一条命令生成视频

```bash
python3 scripts/pipeline.py --input 我的文章.md
```

生成结果在 `我的文章_video/` 目录里：

- `video.mp4` —— 最终成片
- `cover.jpg` —— 投稿封面
- `subtitles.srt` —— 字幕（视频里已烧录）

### 3. 扫码登录并投稿

```bash
python3 scripts/bilibili.py login --qr qrcode.png --cookie cookies.json
```

运行后会生成一张二维码，用手机 B 站 App 扫码确认。登录成功后投稿：

```bash
python3 scripts/bilibili.py upload 我的文章_video/video.mp4 \
  --title "视频标题" \
  --desc "视频简介" \
  --tag "标签1,标签2" \
  --cover 我的文章_video/cover.jpg \
  --tid 201 \
  --cookie cookies.json
```

## 常用参数

| 参数 | 作用 |
| --- | --- |
| `--engine` | `edge`（免费）或 `openai` |
| `--voice` | 配音声音 |
| `--rate` | 语速，如 `-15%` 放慢 15% |
| `--image-source` | `pollinations`（免费 AI 配图）/ `ai` / `card` |
| `--gap` | 句子之间的停顿秒数 |

完整说明见 [SKILL.md](SKILL.md) 和 `references/` 目录。

## 这也是一个 AI Skill

本仓库同时是一个 Codex / Agent 技能：其他 AI agent 拿到 `SKILL.md` 和 `scripts/`，
就能自动执行“文字 → 视频 → 投稿”的完整流程，不需要人一步一步教。

## 许可证

MIT
