"""文字转语音：支持免费的微软 edge 与付费的 OpenAI。"""
import asyncio
import os
import time


async def edge_tts(text, voice, out, rate="+0%"):
    import edge_tts

    communicate = edge_tts.Communicate(text, voice=voice, rate=rate)
    await communicate.save(out)


def openai_tts(text, voice, instructions, out):
    from openai import OpenAI

    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    response = client.audio.speech.create(
        model="gpt-4o-mini-tts",
        voice=voice,
        input=text,
        instructions=instructions,
        response_format="mp3",
    )
    response.stream_to_file(out)


def synth(text, out, engine="edge", voice=None, instructions=None, rate=None):
    """生成一段语音到 out 文件。"""
    if engine == "openai":
        if not os.environ.get("OPENAI_API_KEY"):
            raise SystemExit("使用 openai 引擎需要先设置环境变量 OPENAI_API_KEY。")
        openai_tts(
            text,
            voice or "shimmer",
            instructions or "请用自然、温柔、亲切的语气说中文，语速适中，情绪温暖。",
            out,
        )
    else:
        last_error = None
        for attempt in range(3):
            try:
                asyncio.run(edge_tts(text, voice or "zh-CN-XiaoxiaoNeural", out, rate=rate or "+0%"))
                if os.path.getsize(out) > 0:
                    return
                raise RuntimeError("生成的音频为空")
            except Exception as exc:
                last_error = exc
                time.sleep(2 * (attempt + 1))
        raise last_error
