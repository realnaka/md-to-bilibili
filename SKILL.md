---
name: md-to-bilibili
description: 把 Markdown 或纯文字文档自动转成带配音、配图、中文字幕的视频，并投稿到哔哩哔哩。当用户给出 Markdown/纯文本并要求“文字转视频”“做成视频发 B 站”“配语音、配字幕、配图”，或需要把文章/脚本批量做成可投稿视频时使用。
---

# MD 转 B 站视频

把一份纯文字 Markdown 文档，变成一条可直接投稿 B 站的视频：自动拆分句子并配音、
按章节配图、生成并与语音对齐的中文字幕、烧录字幕合成 1080p mp4，最后上传到 B 站。

## 前置条件

- Python 3.9+
- ffmpeg（如未安装：macOS `brew install ffmpeg`，Linux `apt install ffmpeg`）
- 依赖：`pip install edge-tts Pillow qrcode`
- 可选：`pip install openai`（用 `--image-source ai` 或 `--engine openai` 时）、`pip install biliup`（投稿时）

若系统里没有 `ffmpeg`，用环境变量 `FFMPEG_BIN` 指向 ffmpeg 可执行文件。若没有中文字体，
用 `--font` 指定一个 `.ttf/.ttc` 中文字体。

## 快速开始

```bash
python3 scripts/pipeline.py --input 文章.md
```

会在文档同目录生成 `<文档名>_video/`，里面包含：

- `video.mp4` 最终成片（1920x1080、H.264、AAC，字幕已烧录）
- `cover.jpg` 投稿封面
- `subtitles.srt` 字幕文件（供检查，视频里已烧录）
- `audio/`、`images/`、`subtitles/`、`clips/` 中间产物

## 工作流

1. 解析 Markdown：去标题/加粗/列表/链接等符号，按“章节 → 句子”切分。
2. 配音：默认用免费 edge 引擎，每句生成一段语音并记录时长。
3. 配图：默认用免费的 Pollinations 服务按章节主题生成贴题插画（无需 key）；失败会自动退回本地
   标题卡片。也可用 `--image-source ai`（OpenAI，需 key）或 `--image-source card`（纯本地）。
   封面用第一章图片。
4. 字幕：每句生成带半透明底框的中文字幕 PNG，与语音时长对齐，再烧录进视频。
5. 合成：逐句合成片段后拼接成最终 mp4。
6. 投稿：见下方“上传到 B 站”。

## 常用参数

| 参数 | 说明 | 默认 |
| --- | --- | --- |
| `--input` | Markdown 文档路径（必填） | - |
| `--engine` | `edge`（免费）或 `openai`（付费更自然） | edge |
| `--voice` | 声音名，见 references/tts_voices.md | 晓晓女声 |
| `--instructions` | 仅 openai：语气/情绪/语速 | 温柔亲切中文 |
| `--image-source` | 配图来源：`pollinations` 免费贴题图 / `ai` OpenAI 贴题图 / `card` 标题卡片 | pollinations |
| `--font` | 中文字体路径 | 自动探测系统字体 |
| `--width/--height/--fps` | 分辨率与帧率 | 1920/1080/30 |
| `--gap` | 每句之间的静音秒数 | 0.35 |
| `--out-dir` / `--output` | 输出目录 / 成片路径 | 自动 |
| `--steps` | 只跑部分步骤：parse,tts,images,subtitles,video | 全部 |
| `--no-cache` | 忽略中间产物重新生成 | 否 |

声音选择与 OpenAI 用法详见 [references/tts_voices.md](references/tts_voices.md)。

`--image-source pollinations`（默认）走免费的 Pollinations 在线生图，无需任何 key，联网即可；
生成失败会自动退回标题卡片并打印警告。`--image-source ai` 走 OpenAI 的 `gpt-image-2`，效果通常
更好，但需要先设置 `OPENAI_API_KEY`。`--image-source card` 则完全离线生成标题卡片。

## 测试

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

测试覆盖 Markdown 解析、配图（含 AI 生成与自动回退）、字幕、时长解析、视频合成、上传命令
构造、以及端到端成片。其中视频合成和端到端用例需要 ffmpeg；端到端用例还需要联网（免费语音）。
没有 ffmpeg 时相关用例会自动跳过，可用 `FFMPEG_BIN` 指定 ffmpeg 路径。

## 上传到 B 站

投稿用 `biliup`。首次使用先扫码登录一次（本 skill 自己生成二维码，不依赖 biliup 的交互菜单）：

```bash
pip install biliup
python3 scripts/bilibili.py login --qr qrcode.png --cookie cookies.json
```

运行后会在当前目录生成一张 `qrcode.png`。把这张图给需要登录的人，用手机 B 站 App 扫码并在手机上
确认登录；脚本会一直等待，登录成功后自动把登录信息保存到 `cookies.json`。

然后投稿（`upload` 后面可接多个视频，一次登录批量上传）：

```bash
python3 scripts/bilibili.py upload 输出目录/video1.mp4 输出目录/video2.mp4 \
  --title "视频标题" \
  --desc "视频简介" \
  --tag "标签1,标签2" \
  --cover 输出目录/cover.jpg \
  --tid 201
```

`upload` 后面可以接多个视频文件，登录一次后即可一次性批量投稿。

登录凭证、分区 tid 速查表、常见问题详见 [references/bilibili_upload.md](references/bilibili_upload.md)。

## 排错

- “未找到 ffmpeg”：装 ffmpeg，或设置 `FFMPEG_BIN`。
- “未找到中文字体”：用 `--font` 指定字体。
- openai 引擎报错：先 `export OPENAI_API_KEY=...`。
- 想重跑某一步：用 `--steps tts` 或 `--steps video` 只跑该步（配合 `--no-cache`）。
