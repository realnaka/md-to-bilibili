"""共享的默认配置与运行环境探测（ffmpeg、中文字体）。"""
import os
import re
import shutil


DEFAULTS = {
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "engine": "edge",                # edge | openai
    "voice": "zh-CN-XiaoxiaoNeural",  # edge 默认中文女声“晓晓”
    "openai_voice": "shimmer",
    "gap": 0.35,                      # 每句之间的静音秒数
    "font_size": 52,
    "subtitle_color": "white",
}


def find_ffmpeg():
    path = os.environ.get("FFMPEG_BIN")
    if path and os.path.exists(path):
        return path
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise SystemExit(
        "未找到 ffmpeg。请先安装 ffmpeg，或设置环境变量 FFMPEG_BIN 指向 ffmpeg 可执行文件。"
    )


def find_font(custom=None):
    if custom and os.path.exists(custom):
        return custom
    candidates = [
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/STHeiti Light.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    raise SystemExit("未找到中文字体，请用 --font 指定一个 .ttf/.ttc 中文字体路径。")


def audio_duration(ffmpeg, path):
    """用 ffmpeg -i 的输出解析音频时长（秒）。"""
    import subprocess

    proc = subprocess.run(
        [ffmpeg, "-i", path],
        capture_output=True,
        text=True,
    )
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not match:
        raise RuntimeError(f"无法读取音频时长: {path}")
    hours, minutes, seconds = int(match.group(1)), int(match.group(2)), float(match.group(3))
    return hours * 3600 + minutes * 60 + seconds
