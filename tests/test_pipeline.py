"""md-to-bilibili 的测试用例。

覆盖清单：
1.  Markdown：去 frontmatter、标题、行内标记、代码块、列表、句子切分、空章节过滤。
2.  配图：标题卡片非空白、AI prompt 构造、AI 无 key/异常自动回退、AI 成功调用并落盘。
3.  配图：cover_fit 等比裁剪到目标尺寸。
4.  字幕：透明 PNG、底部有文字与半透明底框。
5.  时长：解析 ffmpeg 的 Duration 输出。
6.  视频：单句片段合成、多片段拼接（需 ffmpeg）。
7.  上传：命令构造与 --dry-run（不真正投稿）。
8.  登录：二维码获取、二维码图片生成、扫码轮询（成功/重试/报错）。
9.  端到端：样例 MD -> video.mp4 + cover.jpg + subtitles.srt（需 ffmpeg + 网络）。
"""
import argparse
import base64
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, SCRIPTS)

from PIL import Image  # noqa: E402

import bilibili as bilibili_mod  # noqa: E402
import config  # noqa: E402
import images  # noqa: E402
import markdown_utils  # noqa: E402
import qrcode_login  # noqa: E402
import video as video_mod  # noqa: E402


def _ffmpeg():
    try:
        return config.find_ffmpeg()
    except SystemExit:
        return None


FFMPEG = _ffmpeg()


def _font():
    return config.find_font()


def _solid_image(path, size=(100, 100), color=(255, 0, 0)):
    Image.new("RGB", size, color).save(path)


def _has_content(path):
    im = Image.open(path).convert("RGBA" if path.endswith(".png") else "RGB")
    px = im.load()
    w, h = im.size
    colors = set()
    for y in range(0, h, max(1, h // 20)):
        for x in range(0, w, max(1, w // 20)):
            colors.add(px[x, y][:3])
    return len(colors) > 3


def _bottom_has_bright_pixels(path):
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    band = im.crop((0, h - 360, w, h))
    px = band.load()
    bw, bh = band.size
    bright = 0
    for y in range(0, bh, 2):
        for x in range(0, bw, 2):
            r, g, b, a = px[x, y]
            if a > 10 and (r + g + b) / 3 > 220:
                bright += 1
    return bright > 50


def _fake_openai(images_bytes=None, fail_generate=False):
    mod = types.ModuleType("openai")

    class FakeData:
        def __init__(self):
            self.b64_json = base64.b64encode(images_bytes or b"").decode() if images_bytes is not None else ""

    class FakeResp:
        def __init__(self):
            self.data = [FakeData()]

    class FakeImages:
        def generate(self, *args, **kwargs):
            if fail_generate:
                raise RuntimeError("模拟无 key / 接口异常")
            return FakeResp()

    class FakeClient:
        def __init__(self, api_key=None):
            self.images = FakeImages()

    mod.OpenAI = FakeClient
    return mod


class MarkdownTests(unittest.TestCase):
    def test_strip_frontmatter_and_headings(self):
        text = "---\ntitle: x\n---\n\n# 标题一\n正文。\n## 标题二\n更多内容。\n"
        sections = markdown_utils.parse_markdown(text)
        self.assertEqual([s["title"] for s in sections], ["标题一", "标题二"])

    def test_strip_inline_markdown(self):
        raw = "**加粗** 和 *斜体* 还有 [链接](https://a.b) 以及 `代码`。"
        self.assertEqual(markdown_utils.strip_inline(raw), "加粗 和 斜体 还有 链接 以及 代码。")

    def test_skip_code_block(self):
        text = "# 标题\n正常内容。\n```python\nprint('忽略我')\n```\n又一句。\n"
        sections = markdown_utils.parse_markdown(text)
        all_text = "".join(seg for s in sections for seg in s["segments"])
        self.assertNotIn("忽略我", all_text)
        self.assertIn("正常内容。", all_text)

    def test_list_items(self):
        text = "# 标题\n- 第一项\n- 第二项\n1. 第三项\n"
        sections = markdown_utils.parse_markdown(text)
        self.assertEqual(sections[0]["segments"], ["第一项", "第二项", "第三项"])

    def test_split_sentences(self):
        self.assertEqual(
            markdown_utils.split_sentences("你好。这是第二句！第三句吗？第四句；"),
            ["你好。", "这是第二句！", "第三句吗？", "第四句；"],
        )

    def test_empty_section_filtered(self):
        text = "# 空章节\n\n# 有内容\n一句话。\n"
        sections = markdown_utils.parse_markdown(text)
        self.assertEqual([s["title"] for s in sections], ["有内容"])


class ImageTests(unittest.TestCase):
    def test_title_card_not_blank(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "card.png")
            images.make_title_card("测试标题", out, size=(640, 360), font_path=_font())
            self.assertTrue(os.path.exists(out))
            self.assertTrue(_has_content(out))

    def test_cover_fit(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "src.png")
            out = os.path.join(d, "out.png")
            _solid_image(src, size=(100, 200), color=(255, 0, 0))
            images.cover_fit(src, out, (640, 360))
            im = Image.open(out)
            self.assertEqual(im.size, (640, 360))
            self.assertEqual(im.getpixel((320, 180)), (255, 0, 0))

    def test_ai_prompt_contains_topic_and_no_text(self):
        prompt = images._build_prompt("人工智能", "正在改变世界。")
        self.assertIn("人工智能", prompt)
        self.assertIn("不要出现任何文字", prompt)

    def test_ai_generates_and_saves(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "ai.png")
            raw = io.BytesIO()
            Image.new("RGB", (64, 64), (10, 200, 30)).save(raw, format="PNG")
            with mock.patch.dict(sys.modules, {"openai": _fake_openai(raw.getvalue())}):
                images.generate_ai_image("测试图", out, size=(64, 64))
            self.assertTrue(os.path.exists(out))
            self.assertEqual(Image.open(out).getpixel((32, 32)), (10, 200, 30))

    def test_ai_falls_back_to_card_on_error(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "fallback.png")
            with mock.patch.dict(sys.modules, {"openai": _fake_openai(fail_generate=True)}):
                images.make_section_image("标题", "内容。", out, size=(640, 360), font_path=_font(), source="ai")
            self.assertTrue(os.path.exists(out))
            self.assertTrue(_has_content(out))

    def test_pollinations_generates_and_saves(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "pollinations.png")
            raw = io.BytesIO()
            Image.new("RGB", (64, 64), (120, 60, 200)).save(raw, format="JPEG")
            fake_resp = mock.MagicMock()
            fake_resp.read.return_value = raw.getvalue()
            fake_ctx = mock.MagicMock()
            fake_ctx.__enter__.return_value = fake_resp
            with mock.patch("urllib.request.urlopen", return_value=fake_ctx):
                images.generate_pollinations_image("一张测试图", out, size=(64, 64))
            self.assertTrue(os.path.exists(out))
            r, g, b = Image.open(out).getpixel((32, 32))
            self.assertTrue(abs(r - 120) < 8 and abs(g - 60) < 8 and abs(b - 200) < 8)

    def test_pollinations_falls_back_to_card_on_error(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "fallback.png")
            with mock.patch("urllib.request.urlopen", side_effect=RuntimeError("断网")), \
                    mock.patch("time.sleep"):
                images.make_section_image("标题", "内容。", out, size=(640, 360), font_path=_font(), source="pollinations")
            self.assertTrue(os.path.exists(out))
            self.assertTrue(_has_content(out))


class SubtitleTests(unittest.TestCase):
    def test_subtitle_has_text_near_bottom(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "sub.png")
            images.make_subtitle_png("这是一段字幕", out, size=(640, 360), font_path=_font(), font_size=30)
            self.assertTrue(os.path.exists(out))
            self.assertTrue(_bottom_has_bright_pixels(out))


class DurationTests(unittest.TestCase):
    def test_parse_duration(self):
        proc = mock.Mock(stderr="  Duration: 00:01:06.24, start: 0.0 ")
        with mock.patch("subprocess.run", return_value=proc):
            self.assertAlmostEqual(config.audio_duration("/fake/ffmpeg", "x.mp3"), 66.24)


@unittest.skipIf(FFMPEG is None, "ffmpeg 不可用")
class VideoTests(unittest.TestCase):
    def test_segment_clip_and_concat(self):
        with tempfile.TemporaryDirectory() as d:
            img = os.path.join(d, "bg.png")
            sub = os.path.join(d, "sub.png")
            _solid_image(img, size=(320, 180), color=(20, 20, 60))
            images.make_subtitle_png("你好世界", sub, size=(320, 180), font_path=_font(), font_size=24)
            # 生成 1 秒静音音频
            silence = os.path.join(d, "silence.mp3")
            subprocess.run(
                [FFMPEG, "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "1", "-c:a", "libmp3lame", silence],
                capture_output=True, check=True,
            )
            clip = os.path.join(d, "clip.mp4")
            video_mod.segment_clip(FFMPEG, img, silence, sub, clip, 1.0, (320, 180), 30, 0.2)
            self.assertTrue(os.path.exists(clip))

            final = os.path.join(d, "final.mp4")
            video_mod.concat_clips(FFMPEG, [clip, clip], final)
            self.assertTrue(os.path.exists(final))

            proc = subprocess.run([FFMPEG, "-i", final], capture_output=True, text=True)
            self.assertIn("Duration: 00:00:02", proc.stderr)


class UploadTests(unittest.TestCase):
    def test_upload_command_dry_run(self):
        args = argparse.Namespace(
            video=["a.mp4", "b.mp4"],
            title="标题",
            desc="简介",
            tag="x,y",
            cover="c.jpg",
            tid=201,
            copyright=1,
            no_reprint=0,
            submit="web",
            line=None,
            cookie=None,
            dry_run=True,
        )
        printed = []
        with mock.patch.object(bilibili_mod, "find_biliup", return_value="/fake/biliup"), \
                mock.patch("builtins.print", side_effect=lambda *a: printed.append(" ".join(str(x) for x in a))):
            bilibili_mod.cmd_upload(args)
        cmd = printed[0]
        self.assertIn("/fake/biliup upload a.mp4 b.mp4", cmd)
        self.assertIn("--title 标题", cmd)
        self.assertIn("--tid 201", cmd)
        self.assertIn("--submit web", cmd)

    def test_upload_cookie_goes_before_subcommand(self):
        args = argparse.Namespace(
            video=["a.mp4"],
            title="T", desc="", tag="", cover="", tid=201,
            copyright=1, no_reprint=0, submit="web", line=None,
            cookie="cookies.json", dry_run=True,
        )
        printed = []
        with mock.patch.object(bilibili_mod, "find_biliup", return_value="/fake/biliup"), \
                mock.patch("builtins.print", side_effect=lambda *a: printed.append(" ".join(str(x) for x in a))):
            bilibili_mod.cmd_upload(args)
        cmd = printed[0]
        self.assertTrue(cmd.startswith("/fake/biliup -u cookies.json upload"))


class LoginTests(unittest.TestCase):
    def test_get_qrcode(self):
        with mock.patch.object(qrcode_login, "_post", return_value={"code": 0, "data": {"url": "u", "auth_code": "a"}}):
            self.assertEqual(qrcode_login.get_qrcode(), {"url": "u", "auth_code": "a"})

    def test_save_qr_png(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "qr.png")
            qrcode_login.save_qr_png("https://example.com", out)
            self.assertTrue(os.path.exists(out))
            self.assertGreater(os.path.getsize(out), 0)

    def test_poll_success(self):
        with mock.patch.object(qrcode_login, "_post", return_value={"code": 0, "data": {"token_info": {}}}), \
                mock.patch("qrcode_login.time.sleep"):
            self.assertEqual(qrcode_login.poll("auth"), {"token_info": {}})

    def test_poll_retries_while_unscanned(self):
        responses = [{"code": 86038}, {"code": 86090}, {"code": 0, "data": {"ok": True}}]
        with mock.patch.object(qrcode_login, "_post", side_effect=responses), \
                mock.patch("qrcode_login.time.sleep"):
            self.assertEqual(qrcode_login.poll("auth"), {"ok": True})

    def test_poll_raises_on_error(self):
        with mock.patch.object(qrcode_login, "_post", return_value={"code": -1, "message": "bad"}), \
                mock.patch("qrcode_login.time.sleep"):
            with self.assertRaises(RuntimeError):
                qrcode_login.poll("auth")


@unittest.skipIf(FFMPEG is None or os.environ.get("SKIP_NETWORK_TESTS") == "1", "需要 ffmpeg 与网络")
class EndToEndTests(unittest.TestCase):
    def test_full_pipeline(self):
        with tempfile.TemporaryDirectory() as d:
            md = os.path.join(d, "文章.md")
            with open(md, "w", encoding="utf-8") as fh:
                fh.write("# 人工智能\n人工智能正在改变生活。\n\n## 医疗\nAI 能辅助医生诊断。\n")
            out_dir = os.path.join(d, "out")
            env = dict(os.environ, FFMPEG_BIN=FFMPEG)
            proc = subprocess.run(
                [sys.executable, os.path.join(SCRIPTS, "pipeline.py"),
                 "--input", md, "--out-dir", out_dir,
                 "--font", _font(), "--steps", "parse,tts,images,subtitles,video"],
                capture_output=True, text=True, env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            for name in ("video.mp4", "cover.jpg", "subtitles.srt"):
                self.assertTrue(os.path.exists(os.path.join(out_dir, name)), name)


if __name__ == "__main__":
    unittest.main()
