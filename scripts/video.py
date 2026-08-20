"""把配图 + 语音 + 字幕合成视频，再拼接成最终 mp4。"""
import os
import subprocess


def segment_clip(ffmpeg, image, audio, subtitle, out, duration, size, fps, gap):
    """生成单个句子片段：配图 + 语音 + 字幕，时长 = 语音 + 间隔。"""
    width, height = size
    total = duration + gap
    cmd = [
        ffmpeg, "-y",
        "-loop", "1", "-i", image,
        "-i", audio,
        "-i", subtitle,
        "-filter_complex",
        (
            f"[0:v]scale={width}:{height},setsar=1,fps={fps}[bg];"
            f"[bg][2:v]overlay=0:0[v];"
            f"[1:a]apad=pad_dur={gap}[a]"
        ),
        "-map", "[v]",
        "-map", "[a]",
        "-t", f"{total:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "128k",
        "-ar", "44100",
        "-movflags", "+faststart",
        out,
    ]
    run(cmd)


def concat_clips(ffmpeg, clips, out):
    """按顺序拼接所有片段。"""
    list_file = out + ".concat.txt"
    with open(list_file, "w", encoding="utf-8") as handle:
        for clip in clips:
            handle.write(f"file '{os.path.abspath(clip)}'\n")
    cmd = [
        ffmpeg, "-y",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        out,
    ]
    run(cmd)


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            "ffmpeg 执行失败：\n" + "\n".join(cmd) + "\n\n" + proc.stderr[-3000:]
        )
