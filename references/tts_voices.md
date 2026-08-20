# 语音（TTS）声音说明

默认使用免费的微软 edge 神经网络语音，无需 key。想换声音时改 `--voice` 即可。

## 一、edge 免费语音（默认引擎）

常用中文声音：

- `zh-CN-XiaoxiaoNeural` 晓晓，女声，温暖自然（默认）
- `zh-CN-XiaoyiNeural` 晓伊，女声
- `zh-CN-YunxiNeural` 云希，男声
- `zh-CN-YunjianNeural` 云健，男声，适合讲述/新闻
- `zh-CN-YunyangNeural` 云扬，男声，新闻播报
- `zh-CN-liaoning-XiaobeiNeural` 晓北，东北口音女声
- `zh-CN-shaanxi-XiaoniNeural` 晓妮，陕西口音女声
- `zh-HK-HiuMaanNeural` 粤语女声
- `zh-TW-HsiaoChenNeural` 台湾女声
- `zh-TW-HsiaoYuNeural` 台湾女声

查看全部可用声音：

```bash
edge-tts --list-voices | grep zh-
```

## 二、OpenAI 语音（付费，效果更自然）

引擎切换到 openai：`--engine openai`。需要先设置环境变量 `OPENAI_API_KEY`。

模型为 `gpt-4o-mini-tts`，内置多个声音，常用的有：

- 女声：`shimmer`、`nova`、`coral`、`sage`、`ballad`
- 男声：`onyx`、`ash`

openai 引擎支持用自然语言控制语气、情绪、语速。可用 `--instructions` 覆盖默认值，例如：

```bash
--instructions "温柔亲切，语速适中，像深夜电台主播，说标准普通话"
```

注意：用 openai 读中文时，务必在 instructions 里写清“说中文/普通话”，否则可能带英语腔。
