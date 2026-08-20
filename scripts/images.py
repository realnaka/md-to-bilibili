"""生成配图（标题卡片 / AI 贴题图）与字幕透明 PNG。"""
import base64
import io
import os
import sys
import time

from PIL import Image, ImageDraw, ImageFont


def _load_font(font_path, size):
    try:
        return ImageFont.truetype(font_path, size=size, index=0)
    except OSError:
        return ImageFont.truetype(font_path, size=size)


def _gradient(size, top, bottom):
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(height - 1, 1)
        color = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)
    return image


def make_title_card(text, out, size=(1920, 1080), font_path=None):
    """生成一张深色渐变背景、居中大字的章节标题卡片。"""
    width, height = size
    image = _gradient(size, (26, 35, 66), (10, 12, 28))
    draw = ImageDraw.Draw(image)

    accent = (94, 140, 255)
    draw.rectangle([0, height - 18, width, height], fill=accent)

    title = text.strip() or "未命名章节"
    font = _load_font(font_path, 100)
    sub_font = _load_font(font_path, 46)

    wrapped = _wrap(draw, title, font, int(width * 0.86))
    line_height = 130
    block_height = len(wrapped) * line_height
    y = (height - block_height) // 2
    for line in wrapped:
        line_width = draw.textlength(line, font=font)
        x = (width - line_width) // 2
        draw.text((x, y), line, font=font, fill=(240, 244, 255))
        y += line_height

    watermark = "由 md-to-bilibili 自动生成"
    ww = draw.textlength(watermark, font=sub_font)
    draw.text(((width - ww) // 2, height - 120), watermark, font=sub_font, fill=(150, 160, 190))
    image.save(out)


def _wrap(draw, text, font, max_width):
    """按显示宽度折行，英文单词尽量不拆开。"""
    lines = []
    current = ""
    tokens = _tokenize(text)
    for token in tokens:
        candidate = current + token
        if draw.textlength(candidate, font=font) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = token
    if current:
        lines.append(current)
    return lines


def _tokenize(text):
    """把文本拆成“英文单词 / 单个字符”的折行单位。"""
    import re

    return re.findall(r"[A-Za-z0-9]+|.", text)


def make_subtitle_png(
    text,
    out,
    size=(1920, 1080),
    font_path=None,
    font_size=52,
    color=(255, 255, 255),
):
    """生成带半透明底框的中文字幕 PNG（透明背景），叠到视频上。"""
    width, height = size
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _load_font(font_path, font_size)

    max_width = int(width * 0.9)
    lines = _wrap(draw, text, font, max_width)
    lines = lines[:3]  # 最多三行
    line_height = int(font_size * 1.45)
    block_height = len(lines) * line_height

    padding_x, padding_y = 34, 22
    box_w = max(draw.textlength(line, font=font) for line in lines) + padding_x * 2
    box_h = block_height + padding_y * 2
    box_x = (width - box_w) // 2
    box_y = height - box_h - 130

    draw.rounded_rectangle(
        [box_x, box_y, box_x + box_w, box_y + box_h],
        radius=20,
        fill=(0, 0, 0, 150),
    )

    y = box_y + padding_y
    for line in lines:
        line_width = draw.textlength(line, font=font)
        x = (width - line_width) // 2
        draw.text((x, y), line, font=font, fill=color)
        y += line_height

    image.save(out)


def cover_fit(src, out, size):
    """把图片等比放大后居中裁剪到目标尺寸，填满画面。"""
    target_w, target_h = size
    image = Image.open(src).convert("RGB")
    src_w, src_h = image.size
    scale = max(target_w / src_w, target_h / src_h)
    new_w, new_h = int(src_w * scale), int(src_h * scale)
    image = image.resize((new_w, new_h), Image.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    image = image.crop((left, top, left + target_w, top + target_h))
    image.save(out)


def _build_prompt(title, text):
    topic = (title or "").strip() or (text or "").strip()[:40]
    context = (text or "").strip()[:120]
    return (
        f"一张适合做知识视频背景的高质量插画，主题：{topic}。"
        f"画面简洁、有留白、色调和谐、质感高级。参考内容：{context}。"
        "不要出现任何文字、字幕、水印。"
    )


def generate_ai_image(prompt, out, size=(1536, 1024)):
    """用 OpenAI 图片模型按 prompt 生成一张图。需要 OPENAI_API_KEY。"""
    from openai import OpenAI

    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    response = client.images.generate(
        model="gpt-image-2",
        prompt=prompt,
        size=f"{size[0]}x{size[1]}",
        n=1,
    )
    data = response.data[0].b64_json
    if not data:
        raise RuntimeError("AI 图片生成返回为空")
    Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB").save(out)


def generate_pollinations_image(prompt, out, size=(1536, 1024), retries=2):
    """用免费的 Pollinations 服务按 prompt 生成一张图，无需任何 key。"""
    import urllib.parse
    import urllib.request

    url = (
        "https://image.pollinations.ai/prompt/"
        + urllib.parse.quote(prompt)
        + f"?width={size[0]}&height={size[1]}&nologo=true"
    )
    last_error = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "md-to-bilibili/1.0"})
            with urllib.request.urlopen(request, timeout=45) as response:
                data = response.read()
            Image.open(io.BytesIO(data)).convert("RGB").save(out)
            return
        except Exception as exc:
            last_error = exc
            time.sleep(1 * (attempt + 1))
    raise last_error


def make_section_image(title, text, out, size, font_path, source="pollinations"):
    """按来源生成章节配图：pollinations/ai 贴题图 / card 标题卡片（失败自动退回卡片）。"""
    if source in ("ai", "pollinations"):
        try:
            prompt = _build_prompt(title, text)
            if source == "ai":
                generate_ai_image(prompt, out)
            else:
                generate_pollinations_image(prompt, out)
            cover_fit(out, out, size)
            return
        except Exception as exc:
            # 无 key、断网或接口异常时，退回本地标题卡片，保证流程可继续
            print(f"[警告] 配图生成失败，已退回标题卡片：{exc}", file=sys.stderr)
    make_title_card(title or text, out, size=size, font_path=font_path)
