"""把 Markdown 文本解析成“章节 + 句子段”，供后续配音、配图、字幕使用。"""
import re


def strip_inline(text):
    """去掉行内的 Markdown 标记，只留可朗读的纯文本。"""
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)  # 图片 -> alt 文字
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)   # 链接 -> 文字
    text = re.sub(r"`+([^`]+)`+", r"\1", text)             # 行内代码
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)          # 加粗
    text = re.sub(r"__([^_]+)__", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)              # 斜体
    text = re.sub(r"~~([^~]+)~~", r"\1", text)              # 删除线
    text = re.sub(r"^\s*>\s?", "", text)                    # 引用标记
    text = re.sub(r"^\s*[-*+]\s+", "", text)                # 无序列表
    text = re.sub(r"^\s*\d+[.)]\s+", "", text)              # 有序列表
    text = re.sub(r"\s+", " ", text).strip()
    return text


def split_sentences(text):
    """按中英文句末标点切句，返回去空后的句子列表。"""
    parts = re.split(r"(?<=[。！？!?；;])", text)
    result = []
    for part in parts:
        part = part.strip()
        if part:
            result.append(part)
    return result


def parse_markdown(text):
    """返回章节列表，每项形如 {'title': str, 'segments': [str, ...]}。"""
    # 去掉 YAML frontmatter
    text = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n?", "", text, flags=re.S)

    sections = []
    current = None
    in_code = False

    for raw in text.splitlines():
        line = raw.rstrip()
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue

        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            title = re.sub(r"^#+\s*", "", stripped).strip()
            if title:
                current = {"title": title, "segments": []}
                sections.append(current)
            continue
        if stripped.startswith("---") or re.fullmatch(r"[=\-*]{3,}", stripped):
            continue

        clean = strip_inline(stripped)
        if not clean:
            continue
        if current is None:
            current = {"title": "", "segments": []}
            sections.append(current)
        current["segments"].extend(split_sentences(clean))

    # 去掉没有任何句子段落的空章节
    return [s for s in sections if s["segments"]]
