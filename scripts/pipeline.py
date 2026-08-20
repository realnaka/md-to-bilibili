#!/usr/bin/env python3
"""一条命令把 Markdown 变成带配音、配图、字幕的视频。"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import DEFAULTS, audio_duration, find_ffmpeg, find_font  # noqa: E402
from images import make_section_image, make_subtitle_png  # noqa: E402
from markdown_utils import parse_markdown  # noqa: E402
from tts import synth  # noqa: E402
from video import concat_clips, segment_clip  # noqa: E402
from PIL import Image  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="把 Markdown 转成带配音和字幕的视频。")
    parser.add_argument("--input", required=True, help="Markdown 文档路径")
    parser.add_argument("--out-dir", default=None, help="输出目录（默认同文档目录下的 <名字>_video）")
    parser.add_argument("--output", default=None, help="最终视频文件路径")
    parser.add_argument("--engine", choices=["edge", "openai"], default=DEFAULTS["engine"])
    parser.add_argument("--voice", default=None, help="语音名称")
    parser.add_argument("--openai-voice", default=DEFAULTS["openai_voice"])
    parser.add_argument("--instructions", default=None, help="仅 openai：语气/情绪/语速")
    parser.add_argument("--rate", default=None, help="仅 edge：语速，如 -15%（放慢 15%）")
    parser.add_argument("--image-source", choices=["pollinations", "ai", "card"], default="pollinations",
                        help="配图来源：pollinations=免费贴题图（默认，无需 key），ai=OpenAI 贴题图（需 key），card=本地标题卡片")
    parser.add_argument("--font", default=None, help="中文字体 .ttf/.ttc 路径")
    parser.add_argument("--width", type=int, default=DEFAULTS["width"])
    parser.add_argument("--height", type=int, default=DEFAULTS["height"])
    parser.add_argument("--fps", type=int, default=DEFAULTS["fps"])
    parser.add_argument("--gap", type=float, default=DEFAULTS["gap"])
    parser.add_argument("--steps", default="parse,tts,images,subtitles,video",
                        help="逗号分隔：parse,tts,images,subtitles,video")
    parser.add_argument("--no-cache", action="store_true", help="忽略已有中间产物，重新生成")
    args = parser.parse_args()

    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    size = (args.width, args.height)
    ffmpeg = find_ffmpeg()
    font = find_font(args.font)

    if args.out_dir is None:
        stem = os.path.splitext(os.path.basename(args.input))[0]
        args.out_dir = os.path.join(os.path.dirname(os.path.abspath(args.input)), stem + "_video")
    out_dir = args.out_dir
    audio_dir = os.path.join(out_dir, "audio")
    image_dir = os.path.join(out_dir, "images")
    sub_dir = os.path.join(out_dir, "subtitles")
    clip_dir = os.path.join(out_dir, "clips")
    for directory in (audio_dir, image_dir, sub_dir, clip_dir):
        os.makedirs(directory, exist_ok=True)

    # 1) 解析
    with open(args.input, encoding="utf-8") as handle:
        sections = parse_markdown(handle.read())
    if not sections:
        raise SystemExit("没有解析到任何可朗读内容，请检查 Markdown 文档。")

    segments = []
    for section_index, section in enumerate(sections):
        for text in section["segments"]:
            segments.append({"section_index": section_index, "text": text})

    section_images = {}
    for index, section in enumerate(sections):
        section_images[index] = os.path.join(image_dir, f"section_{index:03d}.png")

    for index, seg in enumerate(segments):
        seg["audio"] = os.path.join(audio_dir, f"seg_{index:04d}.mp3")
        seg["subtitle"] = os.path.join(sub_dir, f"seg_{index:04d}.png")
        seg["clip"] = os.path.join(clip_dir, f"seg_{index:04d}.mp4")

    def ensure_durations():
        for seg in segments:
            if "duration" not in seg:
                seg["duration"] = audio_duration(ffmpeg, seg["audio"])

    def ensure_subtitles():
        for seg in segments:
            if not os.path.exists(seg["subtitle"]) or args.no_cache:
                make_subtitle_png(
                    seg["text"],
                    seg["subtitle"],
                    size=size,
                    font_path=font,
                    font_size=DEFAULTS["font_size"],
                )

    def ensure_images():
        for index, section in enumerate(sections):
            image = section_images[index]
            if not os.path.exists(image) or args.no_cache:
                make_section_image(
                    section["title"],
                    section["segments"][0],
                    image,
                    size=size,
                    font_path=font,
                    source=args.image_source,
                )

    # 2) 配音
    if "tts" in steps:
        print(f"正在合成 {len(segments)} 段语音…")
        for seg in segments:
            if not os.path.exists(seg["audio"]) or os.path.getsize(seg["audio"]) == 0 or args.no_cache:
                synth(seg["text"], seg["audio"], engine=args.engine, voice=args.voice,
                      instructions=args.instructions, rate=args.rate)

    # 3) 配图
    if "images" in steps:
        print("正在生成配图…")
        ensure_images()
        cover_path = os.path.join(out_dir, "cover.jpg")
        Image.open(section_images[0]).convert("RGB").save(cover_path, quality=90)
        print(f"已生成封面：{cover_path}")

    # 4) 字幕
    if "subtitles" in steps:
        print("正在生成字幕并计算时长…")
        ensure_durations()
        ensure_subtitles()
        cursor = 0.0
        srt_lines = []
        for index, seg in enumerate(segments):
            start = cursor
            end = cursor + seg["duration"] + args.gap
            cursor = end
            srt_lines.append((index + 1, start, end, seg["text"]))
        write_srt(srt_lines, os.path.join(out_dir, "subtitles.srt"))

    # 5) 每个片段合成视频
    if "video" in steps:
        print("正在合成视频片段…")
        ensure_durations()
        ensure_images()
        ensure_subtitles()
        clips = []
        for seg in segments:
            if os.path.exists(seg["clip"]) and not args.no_cache:
                clips.append(seg["clip"])
                continue
            segment_clip(
                ffmpeg,
                section_images[seg["section_index"]],
                seg["audio"],
                seg["subtitle"],
                seg["clip"],
                seg["duration"],
                size,
                args.fps,
                args.gap,
            )
            clips.append(seg["clip"])

        output = args.output or os.path.join(out_dir, "video.mp4")
        concat_clips(ffmpeg, clips, output)
        print(f"完成：{output}")


def write_srt(lines, path):
    with open(path, "w", encoding="utf-8") as handle:
        for index, start, end, text in lines:
            handle.write(f"{index}\n{format_time(start)} --> {format_time(end)}\n{text}\n\n")


def format_time(seconds):
    millis = int(round(seconds * 1000))
    hours, millis = divmod(millis, 3600000)
    minutes, millis = divmod(millis, 60000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


if __name__ == "__main__":
    main()
